#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import collections
import logging
import math
import typing

import pydantic

from registermap.core.elements.base import (
    IdentityElement,
    SizeObservableInterface,
)
from registermap.core.elements.base._parameter import (
    ConstraintsParameter,
    Parameter,
)

from ....core._observable import Observable
from ....core.bits import BitMap, BitRange, BitStoreInterface
from ....core.elements.field import Field
from ....core.io_model import ConstraintCollection, RegisterData, StructuredName
from ....core.io_model._bitmap import BitMapData
from ....core.io_model._field import FieldEncapsulation
from ....core.io_model._register import Modes
from ....core.memory import BitsMemoryElement, OptionalBitSize
from ....core.observer import ConstraintsChangeObserver, SizeChangeObserver
from ....exceptions import ConfigurationError, ParseError
from ._parameters import (
    BitFieldsParameter,
    GlobalParameter,
    ModeParameter,
    PublicParameter,
)

log = logging.getLogger(__name__)

_T = typing.TypeVar("_T", bound="Register")

# specs/system/004-io-model-migration/ RN4: core parameters that READ from
# the pydantic RegisterData.__base (key -> base attribute). RN9 made
# RegisterData.name Optional[str] = None, matching legacy's real default,
# closing the gap that previously kept name/canonical_id on the legacy
# storage -- name now joins the read-flip here too.
_BASE_READ_KEYS: typing.Dict[str, str] = {
    "description": "description",
    "summary": "summary",
    "mode": "mode",
    "public": "is_public",
    "name": "name",
}

# specs/system/004-io-model-migration/ RN8: keys whose core_parameters/
# YAML-encoded representation reads from RegisterData, but whose
# __getitem__ (live-object) access must stay on the legacy path because
# other code depends on the live collaborator object itself, not a
# snapshot -- RegisterInstance's constraint address-change-notifier wiring
# (core/elements/register/_instance.py) calls
# register["constraints"].address_change_notifier/.apply_address_constraints,
# and this project's test suite does
# register["constraints"]["fixedAddress"] = ... item-assignment, both of
# which only the live ConstraintTable supports. Unlike _BASE_READ_KEYS'
# scalar keys, "constraints" identifies a live collaborator object, so
# only the serialized/introspected representation can move to the
# pydantic snapshot this slice -- not __getitem__ itself.
#
# RN11: "fields" joins this dict for core_parameters (a plain getattr,
# same as "constraints") -- export/base/register.py's __getitem__("fields")
# usage (live Field objects, .values()/.items()) means __getitem__ itself
# must stay legacy here too. In core_parameters, the dict drives a generic
# loop over __core_data keys, mapping them to pydantic model attributes
# via getattr on self.__base.
#
# RN12: "bit_map"'s serialize-flip is deliberately NOT in this dict. This
# dict is only consulted as `if key in _BASE_SERIALIZE_ONLY_KEYS` while
# iterating self.__core_data, and "bit_map" is not a __core_data key, so a
# dict entry would be dead. Its flip is handled by dedicated explicit
# assignment in the core_parameters property getter instead -- the
# RN8/RN11 dict pattern does not extend to it.
_BASE_SERIALIZE_ONLY_KEYS: typing.Dict[str, str] = {
    "constraints": "constraints",
    "fields": "bit_fields",
}


class Register(
    IdentityElement,
    BitStoreInterface,
    SizeObservableInterface,
):
    """
    Representation of the size of a register, it's fields and "core" and user
    defined parameters. Fields and constraints define the registers size.
    """

    __default_size_memory_units = 1

    def __init__(
        self: _T,
        memory_space: typing.Any,
        set_collection: typing.Any,
        parent: typing.Optional[typing.Any] = None,
    ) -> None:
        super().__init__()

        self.size_change_notifier = Observable()

        self.__set_collection = set_collection
        self.__bit_map = BitMap(self)

        # self.__element is only used here for tracking the size.
        self.__element_size = BitsMemoryElement(memory_space)
        self.__element_size.size_bits = (
            self.__default_size_memory_units * memory_space.memory_unit_bits
        )

        self.__memory = memory_space
        self.__parent_module = parent
        self.__size_review_guard = False
        self.__size_observer = SizeChangeObserver(self)

        # structured_name (specs/features/
        # 006-legacy-layer-structured-name-wiring/) is assigned once, by the
        # owning Module, via _assign_structured_name -- never set here at
        # construction time. __next_field_index is this register's own
        # local-field-scoped counter, consumed by
        # Register.__build_new_field.
        self.__structured_name: typing.Optional[StructuredName] = None
        self.__next_field_index: int = 0

        self.__core_data: typing.Dict[str, typing.Any] = {
            "fields": BitFieldsParameter(),
            "constraints": ConstraintsParameter(self.__memory),
            "description": Parameter("description", ""),
            "global": GlobalParameter(self),
            "mode": ModeParameter("rw"),
            "name": Parameter("name", None),
            "public": PublicParameter(True),
            "summary": Parameter("summary", ""),
        }

        self.__user_data: typing.Dict[str, Parameter] = (
            collections.OrderedDict()
        )

        self.__register_constraint_notifiers()

        # specs/system/004-io-model-migration/ RN1: description/summary are
        # backed by __base; structured_name stays None (the element's own
        # __structured_name too) until the owning Module calls
        # _assign_structured_name, which also fills __base. RN9: name
        # now defaults to None on RegisterData, matching legacy Register's
        # own Parameter("name", None) default -- no more "unassigned"
        # placeholder split between the two.
        self.__base = RegisterData(
            name=None,
            structured_name=None,
            constraints=ConstraintCollection(),
            bit_fields=[],
            bit_map=[],
            description="",
            summary="",
        )

    def __register_constraint_notifiers(self: _T) -> None:
        """
        Subscribe to size change notificatioins from constraints.
        """
        self.__core_data["constraints"].value.size_change_notifier.add_observer(
            self.__size_observer
        )
        # specs/system/004-io-model-migration/ RN5: re-mirror the live
        # ConstraintTable onto RegisterData.__base whenever the set of
        # constraints changes (table mutations bypass Register.__setitem__).
        self.__core_data[
            "constraints"
        ].value.constraints_change_notifier.add_observer(
            ConstraintsChangeObserver(self)
        )

    def review_constraints_change(self: _T) -> None:
        # specs/system/004-io-model-migration/ RN5: notify the pydantic model
        # of the current constraint state (invoked via the table's
        # constraints_change_notifier).
        table = self.__core_data["constraints"].value
        try:
            self.__base.constraints = ConstraintCollection.model_validate(
                table.to_yaml_data()["constraints"]
            )
        except pydantic.ValidationError as e:
            raise ConfigurationError(str(e)) from e

    def __mirror_bit_fields_to_base(self: _T) -> None:
        # specs/system/004-io-model-migration/ RN6: mirror this register's
        # live field set onto RegisterData.bit_fields, built from each
        # field's public `data` (a FieldData). RN11: since B8 gave Field its
        # own recompute-fresh __mirror_parent_to_base (fired at every
        # __parent_register reassignment -- including the plain add_field path
        # via Field.__init__/_assign_structured_name -- and in the property
        # getter), field.data.parent is normally already correct here. This
        # method still recomputes it independently to stay correct for the
        # "register.to_yaml_data() after a parent canonical_id change without
        # the field itself being refreshed" path (structured_name if assigned,
        # else canonical_id). Consolidating the two recompute paths is
        # deferred.
        mirrored_bit_fields: typing.List[FieldEncapsulation] = []
        for field in self.__core_data["fields"].value.values():
            field_data = field.data
            if not field["global"]:
                parent_register = field.parent
                parent_value = (
                    str(parent_register.structured_name)
                    if parent_register.structured_name is not None
                    else parent_register.canonical_id
                )
                field_data = field_data.model_copy(
                    update={"parent": parent_value}
                )
            mirrored_bit_fields.append(FieldEncapsulation(field=field_data))

        self.__base.bit_fields = mirrored_bit_fields

    def __mirror_bit_map_to_base(self: _T) -> None:
        # specs/system/004-io-model-migration/ RN7: mirror this register's
        # live BitMap (register-bit-range <-> field-bit-range mappings)
        # onto RegisterData.bit_map. RN10: every destination is included --
        # one with a structured_name is targeted by it, one without falls
        # back to its canonical_id (BitMapData.destination_id accepts
        # either), closing RN7's partial-snapshot gap.
        mirrored_bit_map: typing.List[BitMapData] = []
        for (
            source_range,
            destination_data,
        ) in self.__bit_map.interval_map.items():
            destination = destination_data["destination"]
            target = (
                destination.structured_name
                if destination.structured_name is not None
                else destination.canonical_id
            )

            destination_interval = destination_data["interval"]
            mirrored_bit_map.append(
                BitMapData.create(
                    target=target,
                    destination=destination_interval.to_yaml_data()["range"],
                    source=source_range.to_yaml_data()["range"],
                )
            )

        self.__base.bit_map = mirrored_bit_map

    def __mirror_next_field_index_to_base(self: _T) -> None:
        # specs/system/004-io-model-migration/ RN13: mirror the live
        # self.__next_field_index counter onto RegisterData.next_field_index so
        # `.data` readers see the current value. The legacy `nextFieldIndex`
        # encode still reads the raw self.__next_field_index counter this slice;
        # the serialize-flip to read RegisterData is deferred to RM6.
        self.__base.next_field_index = self.__next_field_index

    def __mirror_user_params_to_base(self: _T) -> None:
        # specs/system/004-io-model-migration/ UD2: clear-and-rebuild
        # mirror of the live legacy __user_data OrderedDict onto
        # RegisterData.user_defined, keeping insertion order via dict
        # comprehension.
        self.__base.user_defined = {
            k: p.value for k, p in self.__user_data.items()
        }

    def review_size_change(self: _T) -> None:
        """
        Used by size change subscriptions to notify a Register object that it
        may need to reconsider it's size.

        The Register notifies its own subscribers if there is a change.
        """
        # add_field sizes the register itself while the guard is set; a review
        # from a field or constraint in that window would undo the growth. The
        # guard also makes add_field non-re-entrant (see add_field).
        if self.__size_review_guard:
            return

        new_size_memory_units = self.__calculate_extent_memory_units()
        if (new_size_memory_units is not None) and (
            (new_size_memory_units * self.__memory.memory_unit_bits)
            != self.__element_size.size_bits
        ):
            self.__element_size.size_bits = (
                new_size_memory_units * self.__memory.memory_unit_bits
            )
            self.size_change_notifier.notify_observers()

    def __calculate_extent_memory_units(self: _T) -> int:
        """
        The total number of memory units in the register after any constraints
        have been applied.

        Since the number of memory units is quantized to the memory unit size,
        then the result of this function implicitly includes both assigned and
        unassigned bits.
        """
        all_bits = self.size_allocated_fields

        size_memory_units = math.ceil(
            float(all_bits) / self.__memory.memory_unit_bits
        )

        final_size = self.__core_data[
            "constraints"
        ].value.apply_size_constraints(size_memory_units)
        if final_size != size_memory_units:
            log.info(
                "Constraint applied in calculating register size, {0}".format(
                    self["name"]
                )
            )

        return final_size

    @property
    def bit_map(self: _T) -> BitMap:
        return self.__bit_map

    @property
    def canonical_id(self: _T) -> str:
        if self.__parent_module is not None:
            canonical_name = "{0}.{1}".format(
                self.__parent_module["name"], self.__base.name
            )
        else:
            canonical_name = "{0}".format(self.__base.name)
        return canonical_name

    @property
    def structured_name(self: _T) -> typing.Optional[StructuredName]:
        """
        This register's permanent, assign-once structured name, or None if it
        hasn't been assigned yet (e.g. legacy pre-006 register still being
        loaded). See _assign_structured_name.
        """
        return self.__structured_name

    def _assign_structured_name(self: _T, value: StructuredName) -> None:
        """
        Assign this register's structured_name. Should only be called by the
        owning Module, right after construction -- not double-underscore
        private because Module.add_register (a different class) needs to
        call it, matching the BitMap._remove_reciprocal_map precedent for a
        cross-class-but-restricted method. May only be called once per
        register -- structured_name is permanent for the register's lifetime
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
    def data(self: _T) -> RegisterData:
        """The pydantic io_model backing this register (specs/system/
        004-io-model-migration/ RN1). Read-only, for introspection/testing.

        This property guarantees freshness via the B7.5 pattern: the three
        mirror methods are re-run before each access to ensure the returned
        RegisterData reflects current state of fields and nested data
        structures, matching the pattern that mirror freshness is the
        mirror's responsibility (see design.md).
        """
        # specs/system/004-io-model-migration/ B7.5: __mirror_bit_fields_to_base
        # only runs at add_field / YAML-decode time, but Field._commit_base
        # reassigns a fresh FieldData on every size/reset_value write, leaving
        # the "fields" -> bit_fields snapshot stale. RN11 flipped the "fields"
        # read here to that snapshot, so re-run the mirror before reading it.
        self.__mirror_bit_fields_to_base()
        # specs/system/004-io-model-migration/ RN12: same B7.5 "mirror
        # freshness is the mirror's job" rationale for the bit_map snapshot
        # read into the "bitmap" key below.
        self.__mirror_bit_map_to_base()
        # specs/system/004-io-model-migration/ RN13: defensive symmetry with the
        # bit_fields / bit_map encode-time re-runs above, so RM6's recursive
        # whole-tree re-mirror has one consistent hook to fold in. Unlike those
        # two there is no known staleness vector for this plain-int counter: all
        # three write sites mirror, and self.__base is assigned once in __init__
        # and never reassigned. The re-run here is belt-and-braces, not a fix.
        self.__mirror_next_field_index_to_base()
        return self.__base

    @property
    def core_parameters(self: _T) -> typing.Dict[str, typing.Any]:
        """
        The dictionary cannot be used to modify the parameters.

        :return: A dictionary of the core parameters.
        """
        # specs/system/004-io-model-migration/ B7.5: __mirror_bit_fields_to_base
        # only runs at add_field / YAML-decode time, but Field._commit_base
        # reassigns a fresh FieldData on every size/reset_value write, leaving
        # the "fields" -> bit_fields snapshot stale. RN11 flipped the "fields"
        # read here to that snapshot, so re-run the mirror before reading it.
        self.__mirror_bit_fields_to_base()
        # specs/system/004-io-model-migration/ RN12: same B7.5 "mirror
        # freshness is the mirror's job" rationale for the bit_map snapshot
        # read into the "bitmap" key below.
        self.__mirror_bit_map_to_base()
        # specs/system/004-io-model-migration/ RN13: defensive symmetry with the
        # bit_fields / bit_map encode-time re-runs above, so RM6's recursive
        # whole-tree re-mirror has one consistent hook to fold in. Unlike those
        # two there is no known staleness vector for this plain-int counter: all
        # three write sites mirror, and self.__base is assigned once in __init__
        # and never reassigned. The re-run here is belt-and-braces, not a fix.
        self.__mirror_next_field_index_to_base()
        value = dict()
        for key, parameter_value in self.__core_data.items():
            if key in _BASE_READ_KEYS:
                value[key] = getattr(self.__base, _BASE_READ_KEYS[key])
            elif key in _BASE_SERIALIZE_ONLY_KEYS:
                value[key] = getattr(
                    self.__base, _BASE_SERIALIZE_ONLY_KEYS[key]
                )
            else:
                value[key] = parameter_value.value

        # specs/system/004-io-model-migration/ RN12: "bitmap" is not a
        # __core_data key, so the loop above skips it -- emit it explicitly
        # from the pydantic snapshot, mirroring RN8's "constraints" and
        # RN11's "fields" read-flips.
        value["bitmap"] = self.__base.bit_map

        return value

    @property
    def user_parameters(self: _T) -> typing.Dict[str, typing.Any]:
        """
        The dictionary cannot be used to modify the parameters.

        :return: A dictionary of the core parameters.
        """
        value = dict()
        for key, parameter_value in self.__user_data.items():
            value[key] = parameter_value.value

        return value

    @property
    def memory(self: _T) -> typing.Any:
        return self.__memory

    @property
    def parent(self: _T) -> typing.Optional[typing.Any]:
        return self.__parent_module

    @property
    def size(self: _T) -> BitsMemoryElement:
        """
        Size object used for tracking Register size.
        """
        return self.__element_size

    @property
    def size_allocated_fields(self: _T) -> int:
        """
        The total number of bits in the field intervals allocated to this
        register.
        """
        allocated_bits = 0
        for this_interval in self.__bit_map.source_intervals:
            allocated_bits += this_interval.number_bits

        return allocated_bits

    @property
    def size_bits(self: _T) -> int:
        """
        The number of bits in the memory units used by the register.
        """
        number_bits = self.__element_size.size_bits
        return number_bits  # type: ignore[return-value]

    @property
    def size_memory_units(self: _T) -> int:
        """
        The integer number of memory units used by the register.
        """
        assert (
            self.__element_size.size_bits % self.__memory.memory_unit_bits
        ) == 0

        return int(
            self.__element_size.size_bits / self.__memory.memory_unit_bits
        )

    def add_field(
        self: _T,
        name: str,
        register_bit_interval: typing.Any,
        field_bit_interval: typing.Optional[typing.Any] = None,
        is_global: bool = False,
    ) -> Field:
        """
        :param name: Name of new field. Must be unique to the register the field
        is a member of, except special names 'reserved' and 'unassigned'. If
        is_global is True then the name must be unique in the set of global
        fields, otherwise the specified ranges will be added to the existing
        global field definition. :param register_bit_interval: Range of
        register bits allocated to the new field. :param field_bit_interval:
        Range of field bits allocated to the register. :param is_global: Is the
        new field referencing a global field definition? :return:

        Not re-entrant on this register: a call made while an add_field on this
        register is still running (e.g. from a size observer) raises
        ConfigurationError and changes nothing. Nested adds on other registers
        are not affected, except that a nested global add of the name of a new
        global field this call is creating makes this call raise
        ConfigurationError.
        """
        if self.__size_review_guard:
            # Checked before the try/finally: the rejected inner call must not
            # clear the flag that the running outer call still depends on.
            raise ConfigurationError(
                "Register {0}: cannot add_field while add_field is already "
                "running on it".format(self["name"])
            )

        self.__size_review_guard = True
        try:
            return self.__add_field_and_subscribe(
                name, register_bit_interval, field_bit_interval, is_global
            )
        finally:
            self.__size_review_guard = False

    def __add_field_and_subscribe(
        self: _T,
        name: str,
        register_bit_interval: typing.Any,
        field_bit_interval: typing.Optional[typing.Any],
        is_global: bool,
    ) -> Field:
        """
        Create a new field or link an existing one. Must be called with the size
        review guard set.

        A new field is added by __create_new_field, which notifies the size
        observers itself. Linking to an existing field is handled by
        __link_to_existing_field.
        """
        existing_fields = self.__set_collection.field_set.find(name)
        existing_fields_this_register = [
            x
            for x in existing_fields
            if (not x["global"])
            and all([y == self for y in x.bit_map.destinations])
        ]
        if (
            existing_fields
            and (not is_global)
            and any(existing_fields_this_register)
        ):
            # User has requested a local field.

            # If there's 0, or >1 then something has gone wrong; there can be
            # only one local field with a given name in a register.
            assert len(existing_fields_this_register) == 1

            return self.__link_to_existing_field(
                existing_fields_this_register[0],
                register_bit_interval,
                field_bit_interval,
            )

        if (
            existing_fields
            and is_global
            and any([x["global"] for x in existing_fields])
        ):
            # User has requested a global field and one already exists.
            global_fields = [x for x in existing_fields if x["global"]]

            # If there's 0, or >1 then something has gone wrong in the field
            # set.
            assert len(global_fields) == 1

            return self.__link_to_existing_field(
                global_fields[0], register_bit_interval, field_bit_interval
            )

        return self.__create_new_field(
            name, register_bit_interval, field_bit_interval, is_global
        )

    def __link_to_existing_field(
        self: _T,
        existing_field: Field,
        register_bit_interval: typing.Any,
        field_bit_interval: typing.Optional[typing.Any],
    ) -> Field:
        """
        Map an existing global or local field onto this register, subscribe the
        register to it, then notify the size observers once if the register
        grew.

        This path is not a transaction: a rejected mapping is not rolled back.
        """
        size_before = self.size_bits

        log.debug(
            "Modifying the existing field, {0}".format(existing_field["name"])
        )
        field = self.__create_field_to_register_mapping(
            existing_field, register_bit_interval, field_bit_interval
        )
        self.__subscribe_to_field(field)

        if self.size_bits != size_before:
            self.size_change_notifier.notify_observers()

        return field

    def __create_new_field(
        self: _T,
        name: str,
        register_bit_interval: typing.Any,
        field_bit_interval: typing.Optional[typing.Any],
        is_global: bool,
    ) -> Field:
        """
        Create a new field and add it to this register as one transaction.

        Order: build the field, which advances the local or global field counter
        and assigns its name; grow the register size; notify the size observers
        (the ripple), once and only if the size grew; reject a global add whose
        name a size observer has since taken; map the bits; commit the field to
        the field set and this register; then subscribe the register to the
        field's size changes.

        If anything raises, the register size and the local field counter are
        restored, and the original exception is re-raised. A global add also
        restores the map-wide global field counter, but only if it still holds
        the value this add's own naming step left: a nested global add that
        succeeded in the meantime keeps its name and the counter is not rewound
        over it. If the growth was notified, all size observers are re-notified
        best-effort, including ones that never heard the grown size; a failure
        there is logged and swallowed. Nothing is rolled back past that point:
        mapped bits are not unmapped, and a failure part-way through
        __commit_new_field, after field_set.add, leaves the field partly
        committed. The commit steps are assumed not to raise.
        """
        log.debug(
            "Creating new bit field, {0}.{1}, {2}<=>{3}".format(
                self["name"],
                name,
                register_bit_interval,
                field_bit_interval,
            )
        )
        if field_bit_interval is None:
            field_bit_interval = (
                (max(register_bit_interval) - min(register_bit_interval)),
                0,
            )

        previous_size_bits = self.__element_size.size_bits
        previous_next_field_index = self.__next_field_index
        previous_next_global_index = (
            self.__set_collection.next_module_global_field_index
        )
        allocated_next_global_index = previous_next_global_index
        notified = False
        try:
            new_field = self.__build_new_field(
                name, field_bit_interval, is_global
            )
            allocated_next_global_index = (
                self.__set_collection.next_module_global_field_index
            )

            # Need to consider the impact of the new field on register size now,
            # otherwise mapping bits can raise.
            self.__review_register_size(register_bit_interval)

            if self.size_bits != previous_size_bits:
                # Observers see the grown size before anything is mapped. The
                # flag is set first: an observer may fail part way through.
                notified = True
                self.size_change_notifier.notify_observers()

            if is_global:
                self.__reject_if_global_name_taken(name)

            self.__bit_map.map_bits(
                BitRange(register_bit_interval),
                BitRange(field_bit_interval),
                new_field,
            )
            self.__commit_new_field(new_field)
        except Exception:
            if is_global:
                self.__restore_global_index_after_failed_add(
                    previous_next_global_index, allocated_next_global_index
                )
            self.__restore_after_failed_add(
                previous_size_bits, previous_next_field_index, notified, name
            )
            raise

        self.__subscribe_to_field(new_field)

        return new_field

    def __reject_if_global_name_taken(self: _T, name: str) -> None:
        """
        Raise ConfigurationError if a global field called name is already in the
        field set. Only a size observer run during the ripple can add one after
        __add_field_and_subscribe found none. Called before the bits are mapped,
        because a rollback does not unmap them.
        """
        if any(x["global"] for x in self.__set_collection.field_set.find(name)):
            raise ConfigurationError(
                "Register {0}: global field {1} already exists".format(
                    self["name"], name
                )
            )

    def __build_new_field(
        self: _T,
        name: str,
        field_bit_interval: typing.Any,
        is_global: bool,
    ) -> Field:
        """
        Create the Field object and assign its structured name. Advances the
        counter of the scope the field belongs to: this register's local counter
        for a local field, or the map-wide global field counter for a global
        one.
        """
        if not is_global:
            new_field = Field(parent=self)
        else:
            new_field = Field()

        new_field["name"] = name
        new_field["size"] = max(field_bit_interval) + 1

        # Local fields are only assigned a structured_name if this register
        # itself has one (i.e. it was created via Module.add_register on a
        # module that has one) -- mirrors Module.add_register's own guard for
        # bare Module()/Register() construction. Global fields are scoped to the
        # shared module/global-field counter instead, the same one
        # RegisterMap.add_module uses, since they interleave one sequence with
        # modules regardless of which register created them.
        if not is_global:
            if self.structured_name is not None:
                structured_name, next_field_index = StructuredName.next_field(
                    self.structured_name, self.__next_field_index
                )
                new_field._assign_structured_name(structured_name)
                self.__next_field_index = next_field_index
                # specs/system/004-io-model-migration/ RN13
                self.__mirror_next_field_index_to_base()
        else:
            structured_name, next_global_index = (
                StructuredName.next_module_global_field(
                    self.__set_collection.next_module_global_field_index
                )
            )
            new_field._assign_structured_name(structured_name)
            self.__set_collection.next_module_global_field_index = (
                next_global_index
            )

        return new_field

    def __commit_new_field(self: _T, new_field: Field) -> None:
        """
        Make a field, whose bits are already mapped, visible on this register.
        """
        self.__set_collection.field_set.add(new_field)
        self.__core_data["fields"].value[new_field["name"]] = new_field
        # specs/system/004-io-model-migration/ RN6
        self.__mirror_bit_fields_to_base()
        # specs/system/004-io-model-migration/ RN7
        self.__mirror_bit_map_to_base()

    def __restore_global_index_after_failed_add(
        self: _T,
        previous_next_global_index: int,
        allocated_next_global_index: int,
    ) -> None:
        """
        Rewind the map-wide global field counter to its value before a failed
        global add of the new field, but only if it still holds the value that
        add's naming step left. Any other value means a nested global add has
        since taken a name, and that name must not be reissued.
        """
        if (
            self.__set_collection.next_module_global_field_index
            == allocated_next_global_index
        ):
            self.__set_collection.next_module_global_field_index = (
                previous_next_global_index
            )

    def __restore_after_failed_add(
        self: _T,
        previous_size_bits: OptionalBitSize,
        previous_next_field_index: int,
        notified: bool,
        name: str,
    ) -> None:
        """
        Put back the register size and local field counter after a failed add of
        the new field ``name``, then re-notify the size observers if they were
        notified of the grown size. The map-wide global field counter is not
        touched here; __restore_global_index_after_failed_add handles it.

        The size is restored through the notifying setter, which recomputes the
        end address of the register's instances. A failure during the
        re-notification is logged and swallowed, so the original exception is
        the one that propagates.
        """
        if self.size_bits != previous_size_bits:
            self.__element_size.size_bits = previous_size_bits
        self.__next_field_index = previous_next_field_index
        self.__mirror_next_field_index_to_base()

        if not notified:
            return

        # Best effort, not notify_or_restore: the owning module is the first
        # observer and rejects the restored size against the next register,
        # which has not been moved back yet. That must not stop the loop
        # reaching the next register, or it is left at the grown-size address.
        self.size_change_notifier.notify_observers_best_effort(
            f"size of register {self['name']} adding field {name}"
        )

    def __subscribe_to_field(self: _T, field: Field) -> None:
        """
        Watch the field for size changes.
        """
        log.debug(
            "Subscribing to field changes, {0}, for {1}".format(
                field["name"], self.__core_data["name"]
            )
        )
        field.size_change_notifier.add_observer(self.__size_observer)

    def __create_field_to_register_mapping(
        self: _T,
        this_field: Field,
        register_bit_interval: typing.Any,
        field_bit_interval: typing.Optional[typing.Any],
    ) -> Field:
        """
        Creating mapping of Field to Register.

        :param this_field:
        :return:
        """
        assert field_bit_interval is not None

        # Need to consider the impact of the new field on register and field
        # size now, otherwise mapping bits can raise.
        self.__review_register_size(register_bit_interval)
        self.__review_field_size(this_field, field_bit_interval)

        self.__bit_map.map_bits(
            BitRange(register_bit_interval),
            BitRange(field_bit_interval),
            this_field,
        )
        # specs/system/004-io-model-migration/ RN7
        self.__mirror_bit_map_to_base()

        return this_field

    def __review_register_size(self: _T, register_interval: typing.Any) -> None:
        # Register size only needs to be increased by the size of the interval
        # being allocated to the register. The field size could be larger even
        # though it is new, for various reasons. eg. register[2:4] <=>
        # field[5:7] => field size = 8, interval size = 3 therefore the register
        # potentially only needs to increase by 3 bits (interval size)
        proposed_register_extent = max(register_interval) + 1

        if proposed_register_extent > self.size_bits:
            # Increase the size of the register to accommodate.
            log.debug(
                "Register size increasing from adding new field, {0}".format(
                    self["name"]
                )
            )

            new_size_change_memory_units = math.ceil(
                float(proposed_register_extent - self.size_bits)
                / self.__memory.memory_unit_bits
            )

            assert (
                self.__element_size.size_bits % self.__memory.memory_unit_bits
            ) == 0

            new_size_memory_units = (
                int(
                    self.__element_size.size_bits
                    / self.__memory.memory_unit_bits
                )
                + new_size_change_memory_units
            )
            final_size = self.__core_data[
                "constraints"
            ].value.apply_size_constraints(new_size_memory_units)

            self.__element_size.size_bits = (
                final_size * self.__memory.memory_unit_bits
            )

    def __review_field_size(
        self: _T, existing_field: Field, field_interval: typing.Any
    ) -> None:
        # A field interval defines the bits in the field being assigned. The max
        # of the interval indicates the extent of the field. If the extent from
        # the interval is greater than the current field size (extent) then the
        # field must be resized.
        proposed_field_extent = max(field_interval) + 1
        if proposed_field_extent > existing_field.size_bits:
            log.debug(
                "Existing field size increasing with new interval, {0}".format(
                    existing_field["name"]
                )
            )
            existing_field["size"] = proposed_field_extent

            existing_field.size_change_notifier.notify_observers()

    def field_exists(self: _T, name: str) -> bool:
        field_in_data = name in self.__core_data["fields"].value

        return field_in_data

    def __getitem__(self: _T, item: str) -> typing.Any:
        if item in _BASE_READ_KEYS:
            # specs/system/004-io-model-migration/ RN4: read through the
            # pydantic model (mirrored on every write; mode returns a Modes,
            # a str subclass, so equality with the legacy "ro" etc. holds).
            value = getattr(self.__base, _BASE_READ_KEYS[item])
        elif item in self.__core_data:
            value = self.__core_data[item].value
        elif item in self.__user_data:
            value = self.__user_data[item].value
        else:
            raise KeyError(
                "Register parameter not in core or user data, {0} ({1})".format(
                    item, self.canonical_id
                )
            )

        return value

    def __setitem__(self: _T, key: str, value: typing.Any) -> None:
        # specs/system/004-io-model-migration/ 15.5: mirrors Module MN4;
        # reject non-str values for description/summary/name at the boundary
        # instead of permissively normalizing on read.
        if key in ("description", "summary") and not isinstance(value, str):
            raise ConfigurationError(
                "Register {0} must be a string, not {1}".format(
                    key, type(value)
                )
            )
        if key == "name" and value is not None and not isinstance(value, str):
            raise ConfigurationError(
                "Register {0} must be a string, not {1}".format(
                    key, type(value)
                )
            )

        if key in self.__core_data:
            self.__core_data[key].validate(value)

            self.__core_data[key].value = value
        else:
            assert not key.startswith("_")

            # Assume user data
            log.info(
                "Creating register user defined parameter, {0}={1} "
                "({2})".format(key, value, self.canonical_id)
            )

            self.__user_data[key] = Parameter(name=key, value=value)
            # specs/system/004-io-model-migration/ UD2: mirror user params onto
            # the pydantic model.
            self.__mirror_user_params_to_base()
        # Assume that any change events in bit fields or constraints will be
        # taken care of using registered observers of the relevant objects.

        # specs/system/004-io-model-migration/ RN1/RN2: mirror description/
        # summary/name onto the pydantic model (values now validated strict
        # above). RN3: mirror mode/public when the value is the right type
        # (str for mode, bool for public).
        if key in ("description", "summary", "name"):
            setattr(self.__base, key, value)
        elif key == "mode" and isinstance(value, str):
            self.__base.mode = Modes(value)
        elif key == "public" and isinstance(value, bool):
            self.__base.is_public = value

    def __apply_bit_map(
        self: _T, bit_map_entries: typing.List[BitMapData]
    ) -> None:
        """Apply bit-map entries from already-validated BitMapData instances.

        This replaces the legacy acquire_bit_map closure's logic, reading from
        typed BitMapData entries instead of raw dicts.
        """
        for entry in bit_map_entries:
            destination_id = str(entry.destination_id)

            # Same structured_name-first, canonical_id-fallback matching rule
            # the legacy acquire_bit_map used (see the long comment in the
            # legacy code -- this IS that logic, just reading a typed
            # BitMapData instead of a raw dict).
            structured_name_matches = [
                x
                for x in self.__set_collection.field_set
                if x.structured_name is not None
                and str(x.structured_name) == destination_id
            ]
            found_objects = structured_name_matches or [
                x
                for x in self.__set_collection.field_set
                if x.canonical_id == destination_id
            ]

            if len(found_objects) == 0:
                raise ParseError(
                    "Destination element not found in destination set, "
                    "{0}".format(destination_id)
                )

            assert len(found_objects) == 1

            self.__create_field_to_register_mapping(
                found_objects[0],
                [entry.source.start, entry.source.end],
                [entry.destination.start, entry.destination.end],
            )

    @classmethod
    def from_data(
        cls: typing.Type[_T],
        model: RegisterData,
        memory_space: typing.Any,
        set_collection: typing.Any,
        parent: typing.Optional[typing.Any] = None,
    ) -> _T:
        """Build a Register directly from an already-validated RegisterData.

        Reads typed attributes from the validated RegisterData; used after
        io_model validation has already occurred. Mirrors Field.from_data's
        pattern (specs/system/004-
        io-model-migration/ RM5.3).
        """
        register = cls(memory_space, set_collection, parent=parent)

        constraints_parameter = ConstraintsParameter.from_data(
            model.constraints, memory_space
        )
        register.__core_data["constraints"] = constraints_parameter
        register.__register_constraint_notifiers()
        register.review_constraints_change()

        register["description"] = model.description
        register["mode"] = model.mode.value
        register["name"] = model.name
        register["public"] = model.is_public
        register["summary"] = model.summary

        if model.structured_name is not None:
            register._assign_structured_name(model.structured_name)

        # specs/system/004-io-model-migration/ RM5.3: consume the counter the
        # model already carries (backfilled upstream by
        # io_model.RegisterMap.load() for any document reaching this point via
        # the real production path) -- do NOT recompute/backfill it here.
        register.__next_field_index = model.next_field_index
        register.__mirror_next_field_index_to_base()

        for encapsulation in model.bit_fields:
            field = Field.from_data(
                encapsulation.field, parent_register=register
            )
            register.__set_collection.field_set.add(field)
            register.__core_data["fields"].value[field["name"]] = field
        register.__mirror_bit_fields_to_base()

        register.__apply_bit_map(model.bit_map)

        if model.user_defined:
            for name, value in model.user_defined.items():
                register.__user_data[name] = Parameter(name=name, value=value)
        register.__mirror_user_params_to_base()

        return register
