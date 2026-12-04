#
# Copyright 2018 Russell Smiley
#
# This file is part of registermap.
#
# registermap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registermap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#

import logging
import typing

import pydantic

from registermap.core.elements.base import (
    AddressObservableInterface,
    IdentityElement,
    SizeObservableInterface,
)
from registermap.core.elements.base._parameter import (
    ConstraintsParameter,
    Parameter,
)

from ....core._observable import Observable, notify_or_restore
from ....core.elements.register import RegisterInstance
from ....core.io_model import (
    ConstraintCollection,
    ModuleData,
    RegisterEncapsulation,
    StructuredName,
    validate_instances,
)
from ....core.memory import (
    AddressableMemoryElement,
    BitsMemoryElement,
    OptionalAddressIndex,
)
from ....core.observer import (
    AddressChangeObserver,
    ConstraintsChangeObserver,
    SizeChangeObserver,
)
from ....exceptions import ConfigurationError, ConstraintError
from ._interface import ModuleInterface
from ._parameters import RegistersParameter

log = logging.getLogger(__name__)

_T = typing.TypeVar("_T", bound="Module")

# specs/system/004-io-model-migration/ MN4: core parameters that READ from
# the pydantic ModuleData.__base (key -> base attribute). description/
# summary/name are mirror-strict after MN4 hardened both __setitem__ and
# the YAML decode to reject a non-str value, so the read is unconditional.
# `instances` is deliberately absent: it is read from __base in __getitem__,
# as __setitem__ and the YAML decode both reject anything but a non-bool
# int >= 1.
_BASE_READ_KEYS: typing.Dict[str, str] = {
    "description": "description",
    "summary": "summary",
    "name": "name",
}

# Bound on the page-register/constraint placement loop. Every non-settled step
# moves the address forward, so this only trips when no fixed point is reached
# (e.g. every offset of a page is a page register, so page impact keeps moving
# the address on).
_MAX_PLACEMENT_ITERATIONS = 1000


def _encode_register_entry(
    register_entry: typing.Dict[str, typing.Any], live_register: typing.Any
) -> None:
    """Post-process one `model_dump()`-produced `{"register": {...}}` entry
    in place: inject the computed `_address`/`_size_memory_units` keys from
    the live register (no pydantic field backs them), restore `"name"` if
    `exclude_none=True` dropped it (a `None` name only occurs for a register
    that was never given one -- legacy's `_BASE_READ_KEYS` group emits
    `name`/`description`/`summary` unconditionally, even as `null`, unlike
    `structuredName`/`parent` which are genuinely omitted when unset), and
    strip an empty `userDefined` mapping at the register level and on every
    nested field (`user_defined` defaults to `{}`, never `None`, so
    `exclude_none=True` alone never omits it).
    (specs/system/004-io-model-migration/ RM6.) Called by RegisterMap's
    to_yaml_data.
    """
    register_dict = register_entry["register"]
    if "name" not in register_dict:
        register_dict["name"] = live_register["name"]
    register_dict["_address"] = live_register.start_address
    register_dict["_size_memory_units"] = live_register.size_memory_units
    if register_dict.get("userDefined") == {}:
        del register_dict["userDefined"]
    for field_entry in register_dict.get("bitFields", []):
        field_dict = field_entry["field"]
        if field_dict.get("userDefined") == {}:
            del field_dict["userDefined"]


class Module(
    ModuleInterface,
    IdentityElement,
    AddressObservableInterface,
    SizeObservableInterface,
):
    __default_number_instances = 1
    __default_module_size_memory_units = 0

    def __init__(
        self: _T, memory_space: typing.Any, set_collection: typing.Any
    ) -> None:
        super().__init__()

        self.address_change_notifier = Observable()
        self.size_change_notifier = Observable()

        self.__address_observer = AddressChangeObserver(self)
        self.__size_observer = SizeChangeObserver(self)
        self.__set_collection = set_collection

        self.__memory = memory_space
        self.__previous_module: typing.Optional[typing.Any] = None
        # Footprint end address last reported to size observers, so an end
        # address move that is not a single-instance size change (address
        # shift, instance count, alignment spacing) is notified when it happens.
        self.__last_footprint_end_address: typing.Optional[int] = None

        # structured_name (specs/features/
        # 006-legacy-layer-structured-name-wiring/) is assigned once, by the
        # owning container, via __assign_structured_name -- never set here at
        # construction time. __next_register_index is this module's own
        # register-scoped counter, consumed by Module.add_register.
        self.__structured_name: typing.Optional[StructuredName] = None
        self.__next_register_index: int = 0

        # __element initialisation must be done before __core_data
        # initialisation because it is needed by RegistersParameter.
        self.__initialise_elements()
        self.__core_data: typing.Dict[str, typing.Any] = {
            "constraints": ConstraintsParameter(self.__memory),
            "description": Parameter("description", ""),
            "instances": Parameter(
                "instances", self.__default_number_instances
            ),
            "name": Parameter("name", None),
            "registers": RegistersParameter(self),
            "summary": Parameter("summary", ""),
        }
        self.__core_data["registers"].add_observer(self.__size_observer)
        self.__core_data["instances"].add_observer(self.__size_observer)

        self.__user_data: typing.Dict[str, Parameter] = dict()

        self.__register_constraint_notifiers()

        # specs/system/004-io-model-migration/ MN1-MN4: description/summary/
        # name are backed by __base -- both write-through (str-guarded, MN1/
        # MN2) and read (MN4, via _BASE_READ_KEYS: __getitem__, canonical_id,
        # YAML encode). MN4 also hardened __setitem__ and the YAML decode to
        # raise ConfigurationError on a non-str value (Field B3 precedent),
        # so the read never has to fall back for these keys. structured_name
        # stays None (the element's own __structured_name too) until the
        # owning RegisterMap calls _assign_structured_name, which also fills
        # __base. next_register_index takes its MN0b ModuleData default.
        # specs/system/004-io-model-migration/ MN3/MN4: instances is validated
        # (a non-bool int >= 1) before any write in __setitem__, then mirrored
        # onto __base, and __getitem__ reads it back from __base. It starts at
        # the MN0b default of 1. YAML load does not go through __setitem__:
        # from_data rebuilds the instances Parameter and sets __base.instances
        # directly (MN11), so a saved instances > 1 reloads with the same count.
        # specs/system/004-io-model-migration/ MN5: constraints has an
        # observer (ConstraintsChangeObserver, __register_constraint_
        # notifiers) and write-through (review_constraints_change mirrors
        # the live ConstraintTable onto __base). registers remains an inert
        # snapshot -- deferred to MN7.
        self.__base: ModuleData = ModuleData(
            name=None,
            structured_name=None,
            constraints=ConstraintCollection(),
            registers=[],
            description="",
            summary="",
        )

    def __initialise_elements(self: _T) -> None:
        self.__module_instance = BitsMemoryElement()
        self.__module_instance.size_bits = (
            self.__default_module_size_memory_units
            * self.__memory.memory_unit_bits
        )

        self.__element = {
            x: AddressableMemoryElement(
                self.__memory, size_object=self.__module_instance
            )
            for x in range(self.__default_number_instances)
        }

    def __register_constraint_notifiers(self: _T) -> None:
        self.__memory.address_change_notifier.add_observer(
            self.__address_observer
        )

        self.__core_data[
            "constraints"
        ].value.address_change_notifier.add_observer(self.__address_observer)
        self.__core_data["constraints"].value.size_change_notifier.add_observer(
            self.__size_observer
        )
        # specs/system/004-io-model-migration/ MN5: re-mirror the live
        # ConstraintTable onto ModuleData.__base whenever the set of
        # constraints changes (table mutations bypass Module.__setitem__).
        self.__core_data[
            "constraints"
        ].value.constraints_change_notifier.add_observer(
            ConstraintsChangeObserver(self)
        )

    def review_constraints_change(self: _T) -> None:
        # specs/system/004-io-model-migration/ MN5: notify the pydantic model
        # of the current constraint state (invoked via the table's
        # constraints_change_notifier).
        table = self.__core_data["constraints"].value
        try:
            self.__base.constraints = ConstraintCollection.model_validate(
                table.to_yaml_data()["constraints"]
            )
        except pydantic.ValidationError as e:
            raise ConfigurationError(str(e)) from e

    def __mirror_registers_to_base(self: _T) -> None:
        # specs/system/004-io-model-migration/ MN7: mirror this module's live
        # register set onto ModuleData.registers, built from each register's
        # public `data` (a RegisterData). Two staleness vectors exist here:
        #
        # 1. Outer RegisterData object identity (MN7's original point): since
        #    RegisterInstance.data returns the same live RegisterData object on
        #    every access (Register never reassigns its own private base, only
        #    mutates it in place), a scalar mutation on a live register is
        #    already visible through module.data.registers by reference. This
        #    re-run at encode time is defensive/belt-and-braces symmetry with
        #    the RN13 __mirror_next_field_index_to_base precedent, not a fix
        #    for a real staleness bug.
        #
        # 2. Per-register nested-field freshness (MN8): Accessing
        #    RegisterInstance.data now triggers the B7.5-pattern freshness
        #    re-run internally (via Register.data's own B7.5-pattern mirror
        #    re-run), so mutations to a register's fields after it was added
        #    are captured in the RegisterData snapshot before wrapping,
        #    matching the pattern that "mirror freshness is the mirror's
        #    responsibility."
        mirrored_registers: typing.List[RegisterEncapsulation] = []
        for register in self.__core_data["registers"].value.values():
            # RegisterInstance.data's getter now handles freshness internally.
            mirrored_registers.append(
                RegisterEncapsulation(register=register.data)
            )

        self.__base.registers = mirrored_registers

    def __mirror_next_register_index_to_base(self: _T) -> None:
        # specs/system/004-io-model-migration/ MN9: mirror the live
        # self.__next_register_index counter onto ModuleData.next_register_index
        # so `.data` readers see the current value. The legacy
        # `nextRegisterIndex` encode still reads the raw
        # self.__next_register_index counter this slice; the serialize-flip to
        # read ModuleData is deferred to RM6. Same posture as RN13's
        # __mirror_next_field_index_to_base.
        self.__base.next_register_index = self.__next_register_index

    def __mirror_user_params_to_base(self: _T) -> None:
        # specs/system/004-io-model-migration/ UD3: clear-and-rebuild
        # mirror of the live legacy __user_data dict onto ModuleData.
        # user_defined, keeping insertion order via dict comprehension.
        self.__base.user_defined = {
            k: p.value for k, p in self.__user_data.items()
        }

    @property
    def assigned_memory_units(self: _T) -> int:
        """
        :return: The number of memory units currently consumed by registers.
        """
        total_size = 0
        for register in self.__core_data["registers"].value.values():
            total_size += register.size_memory_units

        return total_size

    @property
    def base_address(self: _T) -> typing.Any:
        """
        Address of the first register of the module (the "base" address of the
        module), or the fixed address if a 'fixedAddress' constraint is applied.
        """
        return self.__element[0].start_address

    @property
    def instance_base_addresses(self: _T) -> typing.List[typing.Optional[int]]:
        """
        List of base addresses for each module instance, in ascending
        instance-index order.

        Each element is either an integer address or None if the instance's
        start address has not yet been resolved.

        :return: List of start addresses for each instance.
        """
        return [
            self.__element[index].start_address
            for index in sorted(self.__element.keys())
        ]

    @property
    def canonical_id(self: _T) -> str:
        # specs/system/004-io-model-migration/ MN4: name reads from __base.
        # name is guaranteed str once set (MN4 hardened __setitem__ and the
        # YAML decode); None only for a never-named module, preserved from
        # the legacy path.
        return self.__base.name  # type: ignore[return-value]

    @property
    def structured_name(self: _T) -> typing.Optional[StructuredName]:
        """
        This module's permanent, assign-once structured name, or None if it
        hasn't been assigned yet (e.g. legacy pre-006 module still being
        loaded). See _assign_structured_name.
        """
        return self.__structured_name

    def _assign_structured_name(self: _T, value: StructuredName) -> None:
        """
        Assign this module's structured_name. Should only be called by the
        owning RegisterMap, right after construction -- not double-underscore
        private because RegisterMap.add_module (a different class) needs to
        call it, matching the BitMap._remove_reciprocal_map precedent for a
        cross-class-but-restricted method. May only be called once per
        module -- structured_name is permanent for the module's lifetime
        (specs/features/completed/006-legacy-layer-structured-name-wiring/
        FR-5).
        """
        if self.__structured_name is not None:
            raise ConfigurationError(
                "structured_name is already assigned, {0}".format(
                    self.__structured_name
                )
            )

        self.__structured_name = value
        self.__base.structured_name = value

    @property
    def data(self: _T) -> ModuleData:
        """The pydantic io_model backing this module (specs/system/
        004-io-model-migration/ MN1). Read-only, for introspection/testing of
        the migration; mutating it would bypass the legacy Parameter storage.

        This property guarantees freshness via the B7.5 pattern: the mirror
        methods are re-run before each access to ensure the returned ModuleData
        reflects current state of registers and nested data structures, matching
        the pattern that mirror freshness is the mirror's responsibility (see
        design.md).
        """
        # specs/system/004-io-model-migration/ RM2: re-mirror registers to
        # capture any mutations deep in the register tree (MN8/B7.5 pattern --
        # mirror freshness is the mirror's responsibility). Defensive re-run on
        # every property access (not a fix for a real staleness bug), as
        # RegisterInstance.data returns the same live RegisterData object on
        # every access.
        self.__mirror_registers_to_base()
        # specs/system/004-io-model-migration/ MN9: defensive symmetry with the
        # register mirror re-run above, matching the RN13 precedent.
        self.__mirror_next_register_index_to_base()
        return self.__base

    def _next_register_structured_name(
        self: _T,
    ) -> typing.Optional[StructuredName]:
        """
        Mint and return this module's next register-scoped structured_name,
        consuming (and updating) this module's own __next_register_index in
        the process, or None if this module has no structured_name of its
        own yet to scope a register against (e.g. a bare Module() not
        created via RegisterMap.add_module). Should only be called by the
        owning Register, during its own YAML backfill (_register.py) --
        not double-underscore private because Register (a different class)
        needs to call it and has no access to this module's private
        counter otherwise, matching the _assign_structured_name precedent
        for a cross-class-but-restricted method.
        """
        if self.__structured_name is None:
            return None

        structured_name, next_index = StructuredName.next_register(
            self.__structured_name, self.__next_register_index
        )
        self.__next_register_index = next_index
        # specs/system/004-io-model-migration/ MN9
        self.__mirror_next_register_index_to_base()

        return structured_name

    @property
    def end_address(self: _T) -> typing.Any:
        """
        The last address of the last module instance.
        """
        max_index = max(self.__element.keys())
        return self.__element[max_index].end_address

    @property
    def memory(self: _T) -> typing.Any:
        """
        :return: Module local alias of for the memory space definitions of the
        register map.
        """
        return self.__memory

    @property
    def offset(self: _T) -> typing.Any:
        """
        :return: The offset of the module relative to the base address of the
        register map.
        """
        return self.base_address - self.__memory.base_address

    @property
    def previous_element(self: _T) -> typing.Optional[typing.Any]:
        """
        :return: The module preceding this module in memory.
        """
        return self.__previous_module

    @previous_element.setter
    def previous_element(self: _T, value: typing.Any) -> None:
        self.__previous_module = value
        # If the previous module changes address or size, then these events
        # could both impact the address of the current register.
        self.__previous_module.size_change_notifier.add_observer(
            self.__address_observer
        )
        self.__previous_module.address_change_notifier.add_observer(
            self.__address_observer
        )

        self.review_address_change()

    @property
    def span_memory_units(self: _T) -> int:
        """
        :return: The current number of memory units spanned by the registers in
        the module.
        """
        self.__realize_instance_addresses()
        return self.__total_span()

    def add_register(self: _T, name: str) -> RegisterInstance:
        """
        Create a new register of the specified name to be added to the module.

        :param name: Name of the register.
        :return: The added register.
        """
        register = RegisterInstance(
            self.__memory, parent=self, set_collection=self.__set_collection
        )
        previous_next_register_index = self.__next_register_index

        def discard_register() -> None:
            self.__discard_added_register(
                register, previous_next_register_index
            )

        try:
            register["name"] = name
            self.__validate_added_register(register)

            # Only registers of a module that itself has a structured_name
            # (i.e. the module was created via RegisterMap.add_module) get one
            # -- a bare Module() constructed directly (common in unit tests)
            # has no structured_name of its own, so there is nothing to scope
            # a register's structured_name against yet.
            if self.__structured_name is not None:
                structured_name, next_index = StructuredName.next_register(
                    self.__structured_name, self.__next_register_index
                )
                register._assign_structured_name(structured_name)
                self.__next_register_index = next_index
                # specs/system/004-io-model-migration/ MN9
                self.__mirror_next_register_index_to_base()

            # Don't add the register until all the checks have passed
            self.__set_collection.register_set.add(register)
            self.__core_data["registers"].value[register["name"]] = register
        except Exception:
            discard_register()
            raise

        log.debug("Notifying on register change in module")
        notify_or_restore(
            self.review_size_change, discard_register, register["name"]
        )

        # specs/system/004-io-model-migration/ MN7: mirror the added register
        # onto ModuleData.registers.
        self.__mirror_registers_to_base()

        return register

    def __discard_added_register(
        self: _T,
        register: RegisterInstance,
        previous_next_register_index: int,
    ) -> None:
        # A rejected add_register must leave no trace: the register, its name
        # and its structured-name index are removed and its observers
        # detached. ElementList.discard removes only the entry that is this
        # register (a duplicate-name rejection leaves the existing register
        # alone) and, since the rejected register is always the most recent
        # add, it is always the last entry, so discard does not raise here and
        # cannot replace the original exception. It does not notify: when the
        # ripple rejects the register, notify_or_restore re-notifies after
        # this; add_register's earlier failure path does not re-notify.
        register._detach_observers()
        if self.__next_register_index != previous_next_register_index:
            self.__next_register_index = previous_next_register_index
            self.__mirror_next_register_index_to_base()

        self.__set_collection.register_set.discard(register)
        self.__core_data["registers"].value.discard(register["name"], register)

    def __validate_added_register(self: _T, register: RegisterInstance) -> None:
        def check_span() -> None:
            current_span = self.__calculate_register_only_single_module_span()
            if current_span is not None:
                new_span = current_span + register.size_memory_units
                constrained_size = self.__core_data[
                    "constraints"
                ].value.apply_size_constraints(new_span)

                if constrained_size < new_span:
                    raise ConfigurationError(
                        "Adding new register breaks fixed size constraint, "
                        "{0}".format(register.canonical_id)
                    )

        def check_unique_name() -> None:
            found_registers = [
                x["name"]
                for x in self.__core_data["registers"].value.values()
                if x["name"] == register["name"]
            ]

            if len(found_registers) != 0:
                raise ConfigurationError(
                    "Created register names must be unique within a module, "
                    "{0}".format(register["name"])
                )

        check_unique_name()
        check_span()

    def review_size_change(self: _T) -> None:
        """
        Recalculate instance spans and addresses, then notify size observers
        when the single-instance span changes or the placed footprint end moves
        (instance count, alignment spacing, start shift).
        """
        number_instances = self.__core_data["instances"].value
        if len(self.__element) != number_instances:
            # Number of instances has changed: realize new instances when
            # growing, drop the surplus (highest-index) instances when
            # shrinking. The count is >= 1 by construction: __setitem__ and
            # ModuleData both reject anything less.
            for x in range(len(self.__element), number_instances):
                self.__element[x] = AddressableMemoryElement(
                    self.__memory, size_object=self.__module_instance
                )

            for x in sorted(self.__element.keys()):
                if x >= number_instances:
                    self.__element[x].remove_size_observer()
                    del self.__element[x]

        size_changed = False
        new_span_memory_units = self.__calculate_single_module_span()
        if (new_span_memory_units is not None) and (
            (new_span_memory_units * self.__memory.memory_unit_bits)
            != self.__module_instance.size_bits
        ):
            self.__module_instance.size_bits = (
                new_span_memory_units * self.__memory.memory_unit_bits
            )
            size_changed = True

        # specs/system/004-io-model-migration/ MN11: multi-instance address
        # realization (instances[1:]'s start addresses) is computed here on
        # every review, not only when the single-instance span changes, so a
        # change to the instance count or to an address constraint is always
        # realized. Realized before the size notification: observers
        # (RegisterMap, a following module) read end_address of the last
        # instance, which is None until realized.
        self.__realize_instance_addresses()

        # The footprint end moves whenever the module's start moves, whether or
        # not its size changes, and also when the instance count or the spacing
        # between instances changes. Observers (a following module, RegisterMap)
        # read this end address, so notify when a placed footprint's end moves.
        # The first placement (None -> placed) is not notified here: the owning
        # container (RegisterMap.add_module / RegisterMap.from_data) calls
        # review_size_change on the map after inserting the module, so the
        # insertion is picked up without this notification. Notify at most once
        # per review.
        end_address = self.__footprint_end_address()
        end_changed = (
            self.__last_footprint_end_address is not None
            and end_address != self.__last_footprint_end_address
        )
        self.__last_footprint_end_address = end_address
        if size_changed or end_changed:
            self.size_change_notifier.notify_observers()

    def review_address_change(self: _T) -> None:
        def update_first_register() -> None:
            nonlocal self

            if self.__core_data["registers"].first_element is not None:
                self.__core_data["registers"].first_element.end_address = (
                    new_start_address - 1
                )

        new_start_address = self.__calculate_start_address()
        address_changed = (new_start_address is not None) and (
            new_start_address != self.__element[0].start_address
        )
        if address_changed:
            self.__element[0].start_address = new_start_address
            update_first_register()

        # Always re-review the size, even when instance 0 did not move: a
        # constraint change such as alignment set last can move instances[1:]
        # and the end address of the module without moving instance 0.
        self.review_size_change()

        if address_changed:
            self.address_change_notifier.notify_observers()

    def __recalculate_instance_start_addresses(
        self: _T, single_instance_size: int
    ) -> None:
        assert len(self.__element) == self.__core_data["instances"].value, (
            "Number of instances defined and instances realized is not the same"
        )

        for index in range(0, (len(self.__element) - 1)):
            # FixedAddress constraint applies to instance 0 only; later
            # instances follow the previous instance, subject to the other
            # address constraints and page registers.
            next_instance_start_address = self.__place_address(
                self.__element[index].start_address  # type: ignore[operator]
                + single_instance_size,
                derived_address=True,
            )

            self.__element[
                index + 1
            ].start_address = next_instance_start_address

    def __calculate_start_address(self: _T) -> typing.Any:
        if (self.__previous_module is not None) and (
            self.__previous_module.end_address is not None
        ):
            proposed_address = self.__previous_module.end_address + 1
        else:
            proposed_address = None

        return self.__place_address(proposed_address, derived_address=False)

    def __place_address(
        self: _T,
        raw_address: typing.Optional[int],
        *,
        derived_address: bool,
    ) -> OptionalAddressIndex:
        """
        Place an address: apply page register impact, then the address
        constraints, repeating until the address is a fixed point of that
        pair. Alignment only ever moves an address forward, so a fixed point
        that is a page register can only be a FixedAddress pin, which is
        accepted as the placement. A `None` address is only moved by a
        FixedAddress constraint, so it stays `None` otherwise.

        Args:
            raw_address: The address derived from the preceding element, or
                None when there is none.
            derived_address: The address follows a preceding instance, so
                FixedAddress does not apply.

        Returns:
            The placed address, or None when there is no address to place.

        Raises:
            ConstraintError: when no fixed point is reached within
                _MAX_PLACEMENT_ITERATIONS.
        """
        address = raw_address
        for _ in range(_MAX_PLACEMENT_ITERATIONS):
            proposed = (
                None
                if address is None
                else self.__memory.calculate_page_register_impact(address)
            )
            placed = self.__core_data[
                "constraints"
            ].value.apply_address_constraints(
                proposed, derived_address=derived_address
            )
            if placed == address:
                return placed
            address = placed

        raise ConstraintError(
            "Module address placement did not settle off a page register "
            "within {0} iterations, starting from address {1}".format(
                _MAX_PLACEMENT_ITERATIONS, raw_address
            )
        )

    def __footprint_end_address(self: _T) -> typing.Optional[int]:
        """
        The end address of the last instance, or None while instance 0 has no
        start address (the footprint is not yet placed).
        """
        if self.__element[0].start_address is None:
            return None
        return self.end_address

    def __realize_instance_addresses(self: _T) -> None:
        """
        Realize the start addresses of instances[1:] from instance 0
        and the single-instance span. Does nothing while instance 0 has no
        address yet. Instance addresses are realized whenever the first
        instance has an address, including a zero-span module, so no instance
        is left with a None end_address for RegisterMap to read.
        """
        single_module_span = self.__calculate_single_module_span()
        if single_module_span is not None:
            self.__recalculate_instance_start_addresses(single_module_span)

    def __total_span(self: _T) -> int:
        """
        Footprint size from instance 0's start to the last instance's end, or
        the default size while instance 0 is unplaced. Reads the current
        addresses only; the caller must have realized instance addresses
        first (see span_memory_units).
        """
        if self.__calculate_single_module_span() is None:
            return self.__default_module_size_memory_units

        max_index = max(self.__element.keys())
        return (
            self.__element[max_index].end_address  # type: ignore[operator]
            - self.__element[0].start_address
            + 1
        )

    def __calculate_single_module_span(self: _T) -> typing.Any:
        """
        Calculate the span of a single module including size constraints.
        """
        single_instance_size = (
            self.__calculate_register_only_single_module_span()
        )
        single_module_span = self.__core_data[
            "constraints"
        ].value.apply_size_constraints(single_instance_size)

        return single_module_span

    def __calculate_register_only_single_module_span(self: _T) -> typing.Any:
        """
        Calculate the span of a single module for registers only (no size
        constraints).

        Assume all module are identical and do the calculation on the first
        module only.

        :return: number of memory units spanned.
        """

        def size_calculation_with_addresses() -> int:
            nonlocal self

            # Module size is the difference between the address of the first
            # memory unit and the last memory unit consumed by the last register
            start_address = self.__element[0].start_address
            end_address = start_address

            if len(self.__core_data["registers"].value) == 0:
                total_register_span = 0
            else:
                for register in self.__core_data["registers"].value.values():
                    if (register.end_address is not None) and (
                        register.end_address > end_address
                    ):
                        end_address = register.end_address
                    elif register.end_address is None:
                        log.debug(
                            "Register has None end address during span "
                            "calculation, " + repr(register["name"])
                        )

                total_register_span = (
                    end_address - start_address + 1  # type: ignore[operator]
                )

            return total_register_span

        if self.__element[0].start_address is not None:
            module_register_span = size_calculation_with_addresses()
        else:
            module_register_span = None

        return module_register_span

    def __getitem__(self: _T, item: str) -> typing.Any:
        if item in _BASE_READ_KEYS:
            # specs/system/004-io-model-migration/ MN4: read through the
            # pydantic model (mirrored on every str-valid write; decode and
            # __setitem__ reject non-str, so legacy and __base never diverge).
            value = getattr(self.__base, _BASE_READ_KEYS[item])
        elif item == "instances":
            # Validated int >= 1 on every write, so __base holds the live count.
            value = self.__base.instances
        elif item in self.__core_data:
            value = self.__core_data[item].value
        elif item in self.__user_data:
            value = self.__user_data[item].value
        else:
            raise KeyError(
                "Module parameter not in core or user data, {0} ({1})".format(
                    item, self.canonical_id
                )
            )
        return value

    def __setitem__(self: _T, key: str, value: typing.Any) -> None:
        # specs/system/004-io-model-migration/ MN4: description/summary/name
        # now read from __base unconditionally, so a non-str value can no
        # longer round-trip on the legacy path -- reject it before it touches
        # legacy storage (Field B3 precedent).
        if key in _BASE_READ_KEYS and not isinstance(value, str):
            raise ConfigurationError(
                "Module {0} must be a string, not {1}".format(key, type(value))
            )

        # `instances` must be a non-bool int >= 1, checked before any state is
        # written. The same predicate guards the YAML/model load path, so the
        # two cannot drift. A bool or a non-positive count used to shrink the
        # live elements without reaching __base, so a save and reload diverged.
        if key == "instances":
            validate_instances(value)

        if key in self.__core_data:
            if key == "instances":
                # specs/system/004-io-model-migration/ MN3/MN4: mirror-first is
                # required. The size observers fired by the Parameter write
                # below read module["instances"], which __getitem__ serves from
                # __base, so __base must already hold the new count. Known gap:
                # if that review raises after the mirror, __base.instances is
                # ahead of the live state. The except below restores the
                # previous count on both __base and the Parameter, then
                # re-raises.
                previous_instances = self.__base.instances
                self.__base.instances = value
            try:
                self.__core_data[key].value = value
            except Exception:
                if key == "instances":
                    self.__base.instances = previous_instances
                    self.__core_data[key].value = previous_instances
                raise
        else:
            assert not key.startswith("_")

            log.info(
                "Creating user defined module parameter, {0}={1} ({2})".format(
                    key, value, self.canonical_id
                )
            )
            self.__user_data[key] = Parameter(name=key, value=value)
            # specs/system/004-io-model-migration/ UD3: mirror user params onto
            # the pydantic model.
            self.__mirror_user_params_to_base()

        # Assume that any change events in registers or constraints will be
        # taken care of using registered observers of the relevant objects.

        # specs/system/004-io-model-migration/ MN1/MN2/MN4: mirror
        # description/summary/name onto the pydantic model. The non-str guard
        # above already rejected anything else, so this write is unconditional.
        if key in _BASE_READ_KEYS:
            setattr(self.__base, key, value)

    @classmethod
    def from_data(
        cls: typing.Type[_T],
        model: ModuleData,
        memory_space: typing.Any,
        set_collection: typing.Any,
    ) -> _T:
        """Build a Module directly from an already-validated ModuleData.

        Called by RegisterMap.from_data once io_model validation has already
        occurred; reads typed attributes only. Mirrors Field.from_data/
        Register.from_data's pattern (specs/system/004-io-model-migration/
        RM5.4).
        """
        module = cls(memory_space, set_collection)
        set_collection.module_set.add(module)

        constraints_parameter = ConstraintsParameter.from_data(
            model.constraints, memory_space
        )
        module.__core_data["constraints"] = constraints_parameter
        module.__register_constraint_notifiers()
        module.review_constraints_change()

        module["description"] = model.description
        module["summary"] = model.summary
        if model.name is not None:
            module["name"] = model.name

        if model.structured_name is not None:
            module._assign_structured_name(model.structured_name)

        # specs/system/004-io-model-migration/ RM5.4: consume the counter the
        # model already carries (backfilled upstream by
        # io_model.RegisterMap.load() for any document reaching this point via
        # the real production path) -- do NOT recompute/backfill it here,
        # matching RM5.3's identical treatment of Register.next_field_index.
        module.__next_register_index = model.next_register_index
        module.__mirror_next_register_index_to_base()

        for register_encapsulation in model.registers:
            register_instance = RegisterInstance.from_data(
                register_encapsulation.register,
                memory_space,
                set_collection,
                parent=module,
            )
            module.__core_data["registers"].value[register_instance["name"]] = (
                register_instance
            )
        module.__mirror_registers_to_base()

        # specs/system/004-io-model-migration/ MN11: instances MUST NOT be
        # applied via `module["instances"] = model.instances`.
        # Module.__setitem__ mutates the ALREADY-CONSTRUCTED, ALREADY-OBSERVED
        # `Parameter` object's `.value`, which unconditionally calls
        # notify_observers() -- and that Parameter already has this module's
        # own size-change observer wired to it from __init__. Firing that
        # HERE, before this module has been chained to a previous_element
        # (chaining happens later, when the caller inserts the built module
        # into an ElementList), reaches review_size_change() with
        # self.__element[0].start_address still None -- which crashes for a
        # module carrying a fixedSizeMemoryUnits constraint (its constraint
        # code asserts its input is an int). Replace with a fresh,
        # observer-less Parameter instead (mirroring the legacy
        # acquire_registers closure's own wholesale-replace pattern), THEN
        # re-attach the size observer, THEN mirror onto the pydantic model --
        # exactly the three-part fix MN11 established (see design.md's MN11
        # bullet), preserved here rather than "simplified" to a plain
        # attribute/item write.
        module.__core_data["instances"] = Parameter(
            "instances", model.instances
        )
        module.__core_data["instances"].add_observer(module.__size_observer)
        module.__base.instances = model.instances

        for name, value in model.user_defined.items():
            module.__user_data[name] = Parameter(name=name, value=value)
        module.__mirror_user_params_to_base()

        return module
