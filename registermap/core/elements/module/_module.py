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

from ....core._observable import Observable
from ....core.elements.register import RegisterInstance
from ....core.io_model import (
    ConstraintCollection,
    ModuleData,
    RegisterEncapsulation,
    StructuredName,
)
from ....core.memory import AddressableMemoryElement, BitsMemoryElement
from ....core.observer import (
    AddressChangeObserver,
    ConstraintsChangeObserver,
    SizeChangeObserver,
)
from ....exceptions import ConfigurationError, ParseError
from ....export.io.yaml.parameters.encode import parameter
from ....export.io.yaml.parameters.parse import (
    complex_parameter,
    integer_parameter,
    string_parameter,
)
from ._interface import ModuleInterface
from ._parameters import RegistersParameter

log = logging.getLogger(__name__)

_T = typing.TypeVar("_T", bound="Module")

# specs/system/004-io-model-migration/ MN4: core parameters that READ from
# the pydantic ModuleData.__base (key -> base attribute). description/
# summary/name are mirror-strict after MN4 hardened both __setitem__ and
# the YAML decode to reject a non-str value, so the read is unconditional.
# `instances` is deliberately absent -- a non-int (e.g. bool) legacy value
# was never mirrored (MN3), so its read falls back to legacy storage; see
# __read_instances.
_BASE_READ_KEYS: typing.Dict[str, str] = {
    "description": "description",
    "summary": "summary",
    "name": "name",
}

# specs/system/004-io-model-migration/ MN6: keys whose YAML-encoded
# representation reads from ModuleData, but whose __getitem__ (live-object)
# access must stay on the legacy path because other code depends on the live
# collaborator object itself, not a snapshot -- code does
# module["constraints"]["fixedAddress"] = ... item-assignment, which only
# the live ConstraintTable supports. Unlike _BASE_READ_KEYS' scalar keys,
# "constraints" identifies a live collaborator object, so only the
# serialized representation can move to the pydantic snapshot -- not
# __getitem__ itself. Module has no core_parameters property (MN4
# retrospective note), so only __encode_core_parameters is in scope here.
_BASE_SERIALIZE_ONLY_KEYS: typing.Dict[str, str] = {
    "constraints": "constraints",
}

# On-disk (camelCase) YAML keys that __encode_core_parameters emit AND that
# an acquire_* helper does consume on decode -- but the parsed value is stored
# somewhere other than __core_data under this key name, so
# acquire_user_defined_parameters' "name not in __core_data" guard sees the
# key as unclaimed and phantom-captures it:
#   "structuredName" -> acquire_structured_name lands it on
#                       self.__structured_name
#   "nextRegisterIndex" -> acquire_next_register_index lands it on
#                          self.__next_register_index
# Without this exclusion the phantom user param is re-emitted as a stale
# load-time copy over the freshly-mirrored core value. Distinct from
# _BASE_*_KEYS above, whose keys are internal __core_data names. Reference
# specs/system/004-io-model-migration/ MN9 / B7.5-followup.
_PHANTOM_USER_PARAM_ON_DISK_KEYS: typing.FrozenSet[str] = frozenset(
    {"structuredName", "nextRegisterIndex"}
)


class Module(
    ModuleInterface,
    IdentityElement,
    AddressObservableInterface,
    SizeObservableInterface,
):
    __default_number_instances = 1
    __default_module_size_memory_units = 0
    __yaml_name = "module"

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
        # specs/system/004-io-model-migration/ MN3/MN4: instances has
        # __setitem__ write-through onto __base (int-guarded, bool excluded --
        # isinstance(True, int) is True and ModuleData has no
        # validate_assignment) -- it starts at the MN0b default of 1. MN4
        # flips its read too, but guarded: a non-int (e.g. bool) legacy value
        # was never mirrored, so __read_instances returns it from legacy
        # storage. There is still no YAML-decode mirror for instances:
        # __decode_module has no instances handler at all (pre-existing -- a
        # saved instances > 1 is not read back), and adding one is deferred
        # because it exposes a multi-instance-module load-realization crash: a
        # decode handler that sets the count before element realization trips
        # the len(self.__element) == instances assertion in
        # __recalculate_instance_start_addresses. Needs its own fix.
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
        (specs/features/006-legacy-layer-structured-name-wiring/ FR-5).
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
        # mirror freshness is the mirror's responsibility). The encode-time
        # re-run in __encode_core_parameters is defensive/belt-and-braces
        # symmetry, not a fix for a real staleness bug, as RegisterInstance.data
        # returns the same live RegisterData object on every access.
        self.__mirror_registers_to_base()
        # specs/system/004-io-model-migration/ MN9: defensive symmetry with the
        # register encode-time re-run, matching the RN13 precedent.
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
        return self.__calculate_total_span()

    def add_register(self: _T, name: str) -> RegisterInstance:
        """
        Create a new register of the specified name to be added to the module.

        :param name: Name of the register.
        :return: The added register.
        """
        register = RegisterInstance(
            self.__memory, parent=self, set_collection=self.__set_collection
        )
        register["name"] = name
        self.__validate_added_register(register)

        # Only registers of a module that itself has a structured_name (i.e.
        # the module was created via RegisterMap.add_module) get one -- a
        # bare Module() constructed directly (common in unit tests) has no
        # structured_name of its own, so there is nothing to scope a
        # register's structured_name against yet.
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

        log.debug("Notifying on register change in module")
        self.review_size_change()

        # specs/system/004-io-model-migration/ MN7: mirror the added register
        # onto ModuleData.registers.
        self.__mirror_registers_to_base()

        return register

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
        number_instances = self.__core_data["instances"].value
        if len(self.__element) != number_instances:
            # Number of instances has changed.
            # Can only increase the size, for now.
            assert self.__core_data["instances"].value > len(self.__element)

            for x in range(len(self.__element), number_instances):
                self.__element[x] = AddressableMemoryElement(
                    self.__memory, size_object=self.__module_instance
                )

        new_span_memory_units = self.__calculate_single_module_span()
        if (new_span_memory_units is not None) and (
            (new_span_memory_units * self.__memory.memory_unit_bits)
            != self.__module_instance.size_bits
        ):
            self.__module_instance.size_bits = (
                new_span_memory_units * self.__memory.memory_unit_bits
            )
            self.size_change_notifier.notify_observers()

        if (
            len(self.__element) > 1
            and self.__element[0].start_address is not None
        ):
            # specs/system/004-io-model-migration/ MN11: multi-instance
            # address realization (instances[1:]'s start addresses) is
            # otherwise only computed lazily via span_memory_units ->
            # __calculate_total_span. Force it here once the first
            # instance's address is known, so a decode-time instances count
            # change (acquire_instances, above) is realized without relying
            # on an external span_memory_units read.
            self.__calculate_total_span()

    def review_address_change(self: _T) -> None:
        def update_first_register() -> None:
            nonlocal self

            if self.__core_data["registers"].first_element is not None:
                self.__core_data["registers"].first_element.end_address = (
                    new_start_address - 1
                )

        new_start_address = self.__calculate_start_address()
        if (new_start_address is not None) and (
            new_start_address != self.__element[0].start_address
        ):
            self.__element[0].start_address = new_start_address
            update_first_register()
            self.review_size_change()

            self.address_change_notifier.notify_observers()

    def __recalculate_instance_start_addresses(
        self: _T, single_instance_size: int
    ) -> None:
        assert len(self.__element) == self.__core_data["instances"].value, (
            "Number of instances defined and instances realized is not the same"
        )

        for index in range(0, (len(self.__element) - 1)):
            next_instance_start_address = self.__core_data[
                "constraints"
            ].value.apply_address_constraints(
                self.__element[index].start_address  # type: ignore[operator]
                + single_instance_size
            )

            self.__element[
                index + 1
            ].start_address = next_instance_start_address

    def __calculate_start_address(self: _T) -> typing.Any:
        if (self.__previous_module is not None) and (
            self.__previous_module.end_address is not None
        ):
            # Page register impact is calculate before application of
            # constraints. This means that constraints could still affect the
            # address. eg. if address alignment modified the affect of page
            # register on the address.
            proposed_address = self.__previous_module.end_address + 1
            initial_address = self.__memory.calculate_page_register_impact(
                proposed_address
            )
        else:
            initial_address = None

        new_address = self.__core_data[
            "constraints"
        ].value.apply_address_constraints(initial_address)
        return new_address

    def __calculate_total_span(self: _T) -> int:
        single_module_span = self.__calculate_single_module_span()

        if (single_module_span is not None) and (
            single_module_span > self.__default_module_size_memory_units
        ):
            self.__recalculate_instance_start_addresses(single_module_span)

            max_index = max(self.__element.keys())
            final_size = (
                self.__element[max_index].end_address  # type: ignore[operator]
                - self.__element[0].start_address
                + 1
            )
        else:
            final_size = self.__default_module_size_memory_units

        return final_size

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

    def __read_instances(self: _T) -> typing.Any:
        # specs/system/004-io-model-migration/ MN4: `instances` reads from
        # __base only when the legacy value is a non-bool int -- the exact
        # condition MN3's write-through mirrors on. A bool (or any other
        # non-int) was never mirrored, so it is returned from legacy storage.
        legacy_value = self.__core_data["instances"].value
        if isinstance(legacy_value, bool) or not isinstance(legacy_value, int):
            return legacy_value
        return self.__base.instances

    def __getitem__(self: _T, item: str) -> typing.Any:
        if item in _BASE_READ_KEYS:
            # specs/system/004-io-model-migration/ MN4: read through the
            # pydantic model (mirrored on every str-valid write; decode and
            # __setitem__ reject non-str, so legacy and __base never diverge).
            value = getattr(self.__base, _BASE_READ_KEYS[item])
        elif item == "instances":
            value = self.__read_instances()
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
        # legacy storage (Field B3 precedent). `instances` stays permissive
        # (MN3): a non-int is left on the legacy path and read back from it.
        if key in _BASE_READ_KEYS and not isinstance(value, str):
            raise ConfigurationError(
                "Module {0} must be a string, not {1}".format(key, type(value))
            )

        if key in self.__core_data:
            self.__core_data[key].value = value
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

        # specs/system/004-io-model-migration/ MN3: mirror instances onto the
        # pydantic model when the value is an int; permissive (no
        # ConfigurationError, unlike RN3's mode). bool is a subclass of int and
        # ModuleData has no validate_assignment, so a bool would be stored
        # verbatim -- guard it out explicitly.
        if (
            key == "instances"
            and isinstance(value, int)
            and not isinstance(value, bool)
        ):
            self.__base.instances = value

    @classmethod
    def from_yaml_data(
        cls: typing.Type[_T],
        yaml_data: dict,
        memory_space: typing.Any,
        set_collection: typing.Any,
        optional: bool = False,
    ) -> _T:
        module = cls(memory_space, set_collection)
        set_collection.module_set.add(module)

        good_result = module.__decode_module(yaml_data, optional)

        if (not optional) and (not good_result):
            raise ParseError("Error parsing Module YAML data")

        return module

    def __decode_module(self: _T, yaml_data: dict, optional: bool) -> bool:
        def acquire_constraints(this_data: dict) -> None:
            nonlocal self
            self.__core_data["constraints"] = (
                ConstraintsParameter.from_yaml_data(
                    this_data, self.__memory, optional=True
                )
            )
            self.__register_constraint_notifiers()
            # specs/system/004-io-model-migration/ MN5: the load path bypasses
            # __setitem__, so mirror the just-parsed table explicitly.
            self.review_constraints_change()

        def acquire_str_scalar(
            this_data: dict, key: str, optional: bool
        ) -> None:
            nonlocal self
            self.__core_data[key] = Parameter.from_yaml_data(
                this_data, key, optional=optional
            )
            value = self.__core_data[key].value
            # specs/system/004-io-model-migration/ MN4: description/summary/
            # name must be str (Field B3 precedent). None means the optional
            # key was omitted -- left for the read-flip to normalize to "".
            if value is None:
                return
            if not isinstance(value, str):
                raise ConfigurationError(
                    "Module {0} must be a string, not {1}".format(
                        key, type(value)
                    )
                )
            setattr(self.__base, key, value)

        def acquire_description(this_data: dict) -> None:
            acquire_str_scalar(this_data, "description", True)

        def acquire_name(this_data: dict) -> None:
            acquire_str_scalar(this_data, "name", False)

        def acquire_summary(this_data: dict) -> None:
            acquire_str_scalar(this_data, "summary", True)

        def acquire_registers(this_data: dict) -> None:
            nonlocal self
            self.__core_data["registers"] = RegistersParameter.from_yaml_data(
                this_data,
                self,
                self.__memory,
                self.__set_collection,
                optional=True,
                parent=self,
            )
            # specs/system/004-io-model-migration/ MN7: the load path bypasses
            # __setitem__, so mirror the just-parsed registers explicitly.
            self.__mirror_registers_to_base()

        def acquire_structured_name(this_data: dict) -> None:
            nonlocal self

            def record_value(value: str) -> None:
                nonlocal self
                self._assign_structured_name(StructuredName(value))

            string_parameter(
                this_data, "structuredName", record_value, optional=True
            )

            if self.__structured_name is None:
                # Pre-006 YAML file: no structuredName key was present.
                # Backfill using the same primitive RegisterMap.add_module
                # uses at creation time.
                structured_name, next_index = (
                    StructuredName.next_module_global_field(
                        self.__set_collection.next_module_global_field_index
                    )
                )
                self._assign_structured_name(structured_name)
                self.__set_collection.next_module_global_field_index = (
                    next_index
                )

        def acquire_next_register_index(this_data: dict) -> None:
            nonlocal self

            def record_value(value: int) -> None:
                nonlocal self
                self.__next_register_index = value
                # specs/system/004-io-model-migration/ MN9
                self.__mirror_next_register_index_to_base()

            integer_parameter(
                this_data, "nextRegisterIndex", record_value, optional=True
            )

        def acquire_instances(this_data: dict) -> None:
            nonlocal self

            def record_value(value: int) -> None:
                nonlocal self
                # A fresh, observer-less Parameter avoids re-triggering
                # review_size_change() before this module has been chained to
                # its previous_element (start_address still None) -- mirrors
                # acquire_registers' wholesale-replace pattern and
                # ConstraintTable.__apply_collection's documented rationale
                # ("loading shouldn't re-trigger ... notifications"). Element
                # growth and multi-instance address realization are deferred to
                # the review_size_change() that module chaining
                # (ElementList.__setitem__ -> Module.previous_element's setter
                # -> review_address_change) already triggers once start_address
                # is known -- see review_size_change's own extension below.
                self.__core_data["instances"] = Parameter("instances", value)
                self.__core_data["instances"].add_observer(self.__size_observer)
                # specs/system/004-io-model-migration/ MN11: mirror onto the
                # pydantic model too -- __read_instances() prefers
                # __base.instances for any mirrored int value (MN4), so without
                # this the legacy value is correct but reads back as the stale
                # ModuleData default.
                self.__base.instances = value

            integer_parameter(
                this_data, "instances", record_value, optional=True
            )

        def acquire_user_defined_parameters(this_data: dict) -> None:
            nonlocal self

            for name, value in this_data.items():
                # Only add user defined parameters if the YAML item is not in
                # core data and doesn't begin with '_' '_' are ready only data
                # that should always be ignored on import.
                if (
                    (name not in self.__core_data)
                    and (not name.startswith("_"))
                    and (name not in _PHANTOM_USER_PARAM_ON_DISK_KEYS)
                ):
                    self.__user_data[name] = Parameter(name=name, value=value)
            # specs/system/004-io-model-migration/ UD3: mirror user params onto
            # the pydantic model.
            self.__mirror_user_params_to_base()

        def get_parameters(this_data: dict) -> bool:
            acquire_constraints(this_data)
            acquire_description(this_data)
            acquire_name(this_data)
            acquire_structured_name(this_data)
            acquire_next_register_index(this_data)
            acquire_registers(this_data)
            acquire_instances(this_data)
            acquire_summary(this_data)

            acquire_user_defined_parameters(this_data)

            # Legacy artifact of not using exceptions to signal problems.
            return True

        return complex_parameter(
            yaml_data, Module.__yaml_name, get_parameters, optional=optional
        )

    def __encode_core_parameters(self: _T) -> typing.List[dict]:
        """
        Encode Module core parameters ready for use with yaml.dump.

        :return: List of encoded parameters.
        """
        # specs/system/004-io-model-migration/ MN7: re-mirror the live
        # registers onto ModuleData.registers before encoding, following the
        # defensive/belt-and-braces "mirror freshness is the mirror's job"
        # pattern from RN13's __mirror_next_field_index_to_base. Unlike the
        # original B7.5 case, this is NOT closing a known staleness bug -- it
        # exists for structural consistency and to keep this hook ready for MN8.
        self.__mirror_registers_to_base()
        # specs/system/004-io-model-migration/ MN9: defensive encode-time
        # symmetry, same as RN13 precedent (not a freshness fix).
        self.__mirror_next_register_index_to_base()
        # specs/system/004-io-model-migration/ UD3: re-run the recompute-fresh
        # user params mirror at encode time for the same reason.
        self.__mirror_user_params_to_base()

        encoded_parameters = list()
        encoded_parameters.append(parameter("_address", self.base_address))
        encoded_parameters.append(
            parameter("_spanMemoryUnits", self.span_memory_units)
        )

        for key, parameter_data in self.__core_data.items():
            if key in _BASE_READ_KEYS:
                # specs/system/004-io-model-migration/ MN4: serialize from
                # the pydantic model (same insertion order as before). An
                # omitted-on-decode description/summary was None on the legacy
                # path (serialized null); __base normalizes it to "".
                parameter_yaml_data = parameter(
                    key, getattr(self.__base, _BASE_READ_KEYS[key])
                )
            elif key == "instances":
                parameter_yaml_data = parameter(
                    "instances", self.__read_instances()
                )
            elif key == "registers":
                # specs/system/004-io-model-migration/ MN8: serialize the
                # pydantic RegisterEncapsulation snapshot (kept fresh by MN7's
                # write-through and __mirror_registers_to_base's freshness
                # re-run) the same way RegistersParameter.to_yaml_data() did, so
                # the encoded YAML stays byte-identical -- a dedicated branch
                # (not _BASE_SERIALIZE_ONLY_KEYS) because each encapsulation is
                # a RegisterEncapsulation-like list of objects needing per-item
                # model_dump(), and because we must merge in _address /
                # _size_memory_units from the live register (computed live
                # properties never stored on RegisterData). The encoding uses a
                # two-mode split (RN11/RN12 parallel): bit_fields in python mode
                # (default) to preserve HexInt via field_serializers, bit_map in
                # json mode to convert StructuredName/BitRangeData to strings.
                registers_list: typing.List[dict] = []
                for register_encapsulation, live_register in zip(
                    self.__base.registers,
                    self.__core_data["registers"].value.values(),
                ):
                    # Python mode dump excluding bit_map, to preserve HexInt
                    # subclass in bit_fields resetValue. Exclude user_defined
                    # from both register and fields (UD0 slice) to preserve
                    # byte-identical legacy encoding.
                    register_dict = register_encapsulation.model_dump(
                        by_alias=True,
                        exclude_none=True,
                        exclude={
                            "register": {
                                "bit_map": True,
                                "user_defined": True,
                                "bit_fields": {
                                    "__all__": {"field": {"user_defined": True}}
                                },
                            }
                        },
                    )
                    # Json mode dump of just bit_map entries, to convert
                    # StructuredName/BitRangeData to strings matching legacy
                    # BitMap.to_yaml_data() emission
                    register_dict["register"]["bitmap"] = [
                        entry.model_dump(
                            mode="json", by_alias=True, exclude_none=True
                        )
                        for entry in register_encapsulation.register.bit_map
                    ]
                    # Convert Modes enum to its string value (python-mode dump
                    # preserves the enum object; we need the string form to
                    # match legacy emission)
                    if "mode" in register_dict["register"]:
                        mode_value = register_dict["register"]["mode"]
                        if hasattr(mode_value, "value"):
                            register_dict["register"]["mode"] = mode_value.value
                    # Convert structured_name object to string if present
                    if "structuredName" in register_dict["register"]:
                        sn_value = register_dict["register"]["structuredName"]
                        if sn_value is not None:
                            register_dict["register"]["structuredName"] = str(
                                sn_value
                            )
                    # Merge _address and _size_memory_units from the live
                    # register object into the "register" dict
                    register_dict["register"].update(
                        parameter("_address", live_register.start_address)
                    )
                    register_dict["register"].update(
                        parameter(
                            "_size_memory_units",
                            live_register.size_memory_units,
                        )
                    )
                    registers_list.append(register_dict)
                parameter_yaml_data = {"registers": registers_list}
            elif key in _BASE_SERIALIZE_ONLY_KEYS:
                # specs/system/004-io-model-migration/ MN6: serialize the
                # pydantic ConstraintCollection snapshot the same way
                # ConstraintTable.to_yaml_data() does, so the encoded YAML
                # stays byte-identical.
                base_value = getattr(
                    self.__base, _BASE_SERIALIZE_ONLY_KEYS[key]
                )
                parameter_yaml_data = parameter(
                    key, base_value.model_dump(by_alias=True, exclude_none=True)
                )
            else:
                parameter_yaml_data = parameter_data.to_yaml_data()
            encoded_parameters.append(parameter_yaml_data)

        # structured_name is None until assigned (RegisterMap.add_module, or
        # task 15's backfill for pre-006 files); nextRegisterIndex is always
        # a plain int, so it always round-trips.
        if self.__structured_name is not None:
            encoded_parameters.append(
                parameter("structuredName", str(self.__structured_name))
            )
        encoded_parameters.append(
            parameter("nextRegisterIndex", self.__next_register_index)
        )

        return encoded_parameters

    def __encode_user_parameters(self: _T) -> typing.List[dict]:
        """
        Encode Module user parameters ready for use with yaml.dump.

        :return: List of encoded parameters.
        """
        encoded_parameters = list()
        for parameter_data in self.__user_data.values():
            parameter_yaml_data = parameter_data.to_yaml_data()
            encoded_parameters.append(parameter_yaml_data)

        return encoded_parameters

    def to_yaml_data(self: _T) -> dict:
        """
        Encode Module ready for use with yaml.dump.

        :return: Encoded YAML data structure
        """
        yaml_data: dict = {self.__yaml_name: {}}

        core_parameters = self.__encode_core_parameters()
        user_parameters = self.__encode_user_parameters()

        parameters = core_parameters + user_parameters

        for this_parameter in parameters:
            yaml_data[self.__yaml_name].update(this_parameter)

        return yaml_data
