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
from ....core.memory import BitsMemoryElement
from ....core.observer import ConstraintsChangeObserver, SizeChangeObserver
from ....exceptions import ConfigurationError, ParseError
from ....export.io import yaml
from ....export.io.yaml.parameters.encode import parameter
from ....export.io.yaml.parameters.parse import (
    complex_parameter,
    integer_parameter,
    string_parameter,
)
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
# must stay legacy here too. __encode_core_parameters' YAML shape is NOT
# driven generically off this dict, though: the on-disk top-level key is
# "bitFields", not "fields" (BitFieldsParameter.__parameter_name), and the
# base value is a list, not a single pydantic model with .model_dump() --
# see __encode_core_parameters' dedicated "fields" branch.
#
# RN12: "bit_map"'s serialize-flip is deliberately NOT in this dict. This
# dict is only consulted as `if key in _BASE_SERIALIZE_ONLY_KEYS` while
# iterating self.__core_data, and "bit_map" is not a __core_data key, so a
# dict entry would be dead. Its flip is handled by dedicated explicit
# branches in core_parameters / __encode_core_parameters instead -- the
# RN8/RN11 dict pattern does not extend to it.
_BASE_SERIALIZE_ONLY_KEYS: typing.Dict[str, str] = {
    "constraints": "constraints",
    "fields": "bit_fields",
}

# On-disk (camelCase) YAML keys that __encode_core_parameters /
# __bit_map.to_yaml_data() emit AND that an acquire_* helper does consume on
# decode -- but the parsed value is stored somewhere other than __core_data
# under this key name, so acquire_user_defined_parameters' "name not in
# __core_data" guard sees the key as unclaimed and phantom-captures it:
#   "bitFields"      -> acquire_fields lands the value in __core_data["fields"]
#                       (a different key)
#   "bitmap"         -> acquire_bit_map lands it on self.__bit_map
#   "structuredName" -> acquire_structured_name lands it on
#                       self.__structured_name
#   "nextFieldIndex" -> acquire_next_field_index lands it on
#                       self.__next_field_index
# Without this exclusion the phantom user param is re-emitted as a stale
# load-time copy over the freshly-mirrored core value. Distinct from
# _BASE_*_KEYS above, whose keys are internal __core_data names.
_PHANTOM_USER_PARAM_ON_DISK_KEYS: typing.FrozenSet[str] = frozenset(
    {"bitFields", "bitmap", "structuredName", "nextFieldIndex"}
)


class Register(
    IdentityElement,
    BitStoreInterface,
    SizeObservableInterface,
    yaml.Export,
    yaml.Import,
):
    """
    Representation of the size of a register, it's fields and "core" and user
    defined parameters. Fields and constraints define the registers size.
    """

    __default_size_memory_units = 1
    __yaml_name = "register"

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
        self.__size_change_made = False
        self.__size_observer = SizeChangeObserver(self)

        # structured_name (specs/features/
        # 006-legacy-layer-structured-name-wiring/) is assigned once, by the
        # owning Module, via _assign_structured_name -- never set here at
        # construction time. __next_field_index is this register's own
        # local-field-scoped counter, consumed by Register.add_field.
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
        # via Field.__init__/_assign_structured_name -- and again at encode
        # time), field.data.parent is normally already correct here. This
        # method still recomputes it independently to stay correct for the
        # "register.to_yaml_data() after a parent canonical_id change without
        # the field itself being encoded" path (structured_name if assigned,
        # else canonical_id), matching legacy Field.__encode_core_parameters'
        # own live computation. Consolidating the two recompute paths is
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
        """

        def create_new_field() -> Field:
            nonlocal \
                field_bit_interval, \
                is_global, \
                name, \
                register_bit_interval, \
                self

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

            if not is_global:
                new_field = Field(parent=self)
            else:
                new_field = Field()

            new_field["name"] = name
            new_field["size"] = max(field_bit_interval) + 1

            # Local fields are only assigned a structured_name if this
            # register itself has one (i.e. it was created via
            # Module.add_register on a module that has one) -- mirrors
            # Module.add_register's own guard for bare Module()/Register()
            # construction. Global fields are scoped to the shared
            # module/global-field counter instead, the same one
            # RegisterMap.add_module uses, since they interleave one
            # sequence with modules regardless of which register created
            # them.
            if not is_global:
                if self.structured_name is not None:
                    structured_name, next_field_index = (
                        StructuredName.next_field(
                            self.structured_name, self.__next_field_index
                        )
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

            # Need to consider the impact of the new field on register size now,
            # otherwise mapping bits can raise.
            self.__review_register_size(register_bit_interval)

            self.__bit_map.map_bits(
                BitRange(register_bit_interval),
                BitRange(field_bit_interval),
                new_field,
            )

            self.__set_collection.field_set.add(new_field)
            self.__core_data["fields"].value[new_field["name"]] = new_field
            # specs/system/004-io-model-migration/ RN6
            self.__mirror_bit_fields_to_base()
            # specs/system/004-io-model-migration/ RN7
            self.__mirror_bit_map_to_base()

            return new_field

        def link_to_existing_global_field() -> Field:
            """
            Link existing global Field to Register.

            :return:
            """
            # mypy can't see `existing_fields`'s assignment further down this
            # same enclosing scope once the enclosing method is annotated.
            nonlocal existing_fields  # type: ignore[misc]
            nonlocal field_bit_interval, name, register_bit_interval, self

            log.debug("Modifying the existing global field, {0}".format(name))
            global_field = [x for x in existing_fields if x["global"]]

            # If there's 0, or >1 then something has gone wrong in the function
            # above.
            assert len(global_field) == 1

            revised_field = self.__create_field_to_register_mapping(
                global_field[0], register_bit_interval, field_bit_interval
            )

            return revised_field

        def link_to_existing_local_field(local_field: Field) -> Field:
            """
            Link local (non-global) Field to Register.

            :param local_field:
            :return:
            """
            nonlocal name, self

            log.debug("Modifying the existing local field, {0}".format(name))

            revised_field = self.__create_field_to_register_mapping(
                local_field, register_bit_interval, field_bit_interval
            )

            return revised_field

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
            # User has requested a local field

            # If there's 0, or >1 then something has gone wrong; there can be
            # only one local field with a given name in a register.
            assert len(existing_fields_this_register) == 1

            field = link_to_existing_local_field(
                existing_fields_this_register[0]
            )
        elif (
            existing_fields
            and is_global
            and any([x["global"] for x in existing_fields])
        ):
            # User has requested a global field and one already exists.
            field = link_to_existing_global_field()
        else:
            # Create a new field.
            field = create_new_field()

        log.debug(
            "Subscribing to field changes, {0}, for {1}".format(
                field["name"], self.__core_data["name"]
            )
        )
        # Watch the field for size changes.
        field.size_change_notifier.add_observer(self.__size_observer)

        if self.__size_change_made:
            self.size_change_notifier.notify_observers()
            self.__size_change_made = False

        return field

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
            self.__size_change_made = True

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

        # specs/system/004-io-model-migration/ RN1/RN2/RN3: mirror description/
        # summary/name/mode onto the pydantic model when the value is the
        # right type (str for description/summary/name/mode, bool for
        # public); legacy permissive decode keeps working until a strict
        # slice.
        if (key in ("description", "summary", "name", "mode")) and isinstance(
            value, str
        ):
            if key == "mode":
                self.__base.mode = Modes(value)
            else:
                setattr(self.__base, key, value)
        elif (key == "public") and isinstance(value, bool):
            self.__base.is_public = value

    @classmethod
    def from_yaml_data(  # type: ignore[override]
        cls: typing.Type[_T],
        yaml_data: dict,
        memory_space: typing.Any,
        set_collection: typing.Any,
        optional: bool = False,
        parent: typing.Optional[typing.Any] = None,
    ) -> _T:
        register = cls(memory_space, set_collection, parent=parent)

        good_result = register.__decode_register(yaml_data, optional=optional)

        if (not good_result) and (not optional):
            raise ParseError("Error parsing Register YAML data")

        return register

    def __decode_register(
        self: _T, yaml_data: dict, optional: bool = True
    ) -> bool:
        def acquire_fields(this_data: dict) -> None:
            nonlocal self
            self.__core_data["fields"] = BitFieldsParameter.from_yaml_data(
                this_data, optional=True, parent=self
            )

            for field in self.__core_data["fields"].value.values():
                self.__set_collection.field_set.add(field)

            # specs/system/004-io-model-migration/ RN6
            self.__mirror_bit_fields_to_base()

        def backfill_field_structured_names(this_data: dict) -> None:
            nonlocal self

            for field in self.__core_data["fields"].value.values():
                if field.structured_name is not None:
                    continue

                if field["global"]:
                    structured_name, next_global_index = (
                        StructuredName.next_module_global_field(
                            self.__set_collection.next_module_global_field_index
                        )
                    )
                    field._assign_structured_name(structured_name)
                    self.__set_collection.next_module_global_field_index = (
                        next_global_index
                    )
                elif self.__structured_name is not None:
                    structured_name, next_field_index = (
                        StructuredName.next_field(
                            self.__structured_name, self.__next_field_index
                        )
                    )
                    field._assign_structured_name(structured_name)
                    self.__next_field_index = next_field_index
                    # specs/system/004-io-model-migration/ RN13
                    self.__mirror_next_field_index_to_base()

        def acquire_bit_map(this_data: dict) -> None:
            """
            Acquire the register to field bit interval mapping from YAML data.

            :param this_data: Register YAML data
            """
            nonlocal self

            try:
                for this_interval_data in this_data["bitmap"]:
                    source_range_data = this_interval_data["source"]
                    destination_range_data = this_interval_data["destination"]
                    destination_id = this_interval_data["destinationId"]

                    # structured_name (task 19, FR-7) is preferred and
                    # checked first: it's assigned by a global monotonic
                    # counter scheme (spec 005 FR-8), so at most one field
                    # can ever match by structured_name, and that match is
                    # authoritative whenever present. canonical_id is only
                    # consulted as a fallback, for data encoded before its
                    # destination had a structured_name (pre-cutover data,
                    # task 18/19) -- not as an equally-weighted alternative,
                    # because canonical_id is a user-chosen, unconstrained
                    # string that can coincidentally collide with an
                    # unrelated field's structured_name (e.g. a field named
                    # "m1.r1.f1" colliding with a different field's
                    # counter-derived structured_name of the same text). A
                    # per-field OR of both identifier types, checked with
                    # equal weight, would surface both matches as
                    # ambiguous; checking structured_name first and only
                    # falling back to canonical_id when nothing matched
                    # resolves that ambiguity correctly.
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

                    source_range = BitRange.from_yaml_data(
                        {"range": source_range_data}
                    )
                    destination_range = BitRange.from_yaml_data(
                        {"range": destination_range_data}
                    )

                    self.__create_field_to_register_mapping(
                        found_objects[0],
                        list(source_range.value),  # type: ignore[arg-type]
                        list(destination_range.value),  # type: ignore[arg-type]
                    )

            except KeyError as e:
                raise ParseError("Mapping not specified in YAML") from e

        def acquire_constraints(this_data: dict) -> None:
            nonlocal self
            self.__core_data["constraints"] = (
                ConstraintsParameter.from_yaml_data(
                    this_data, self.__memory, optional=True
                )
            )
            self.__register_constraint_notifiers()
            # specs/system/004-io-model-migration/ RN5: the load path bypasses
            # __setitem__, so mirror the just-parsed table explicitly.
            self.review_constraints_change()

        def acquire_description(this_data: dict) -> None:
            nonlocal self
            self.__core_data["description"] = Parameter.from_yaml_data(
                this_data, "description", optional=True
            )
            # specs/system/004-io-model-migration/ RN1
            if isinstance(self.__core_data["description"].value, str):
                self.__base.description = self.__core_data["description"].value

        def acquire_mode(this_data: dict) -> None:
            nonlocal self
            self.__core_data["mode"] = ModeParameter.from_yaml_data(
                this_data, optional=True
            )
            # specs/system/004-io-model-migration/ RN3
            mode_value = self.__core_data["mode"].value
            if isinstance(mode_value, str) and (
                mode_value in Modes._value2member_map_
            ):
                self.__base.mode = Modes(mode_value)

        def acquire_name(this_data: dict) -> None:
            nonlocal self
            self.__core_data["name"] = Parameter.from_yaml_data(
                this_data, "name", optional=False
            )
            # specs/system/004-io-model-migration/ RN2
            if isinstance(self.__core_data["name"].value, str):
                self.__base.name = self.__core_data["name"].value

        def acquire_public(this_data: dict) -> None:
            nonlocal self
            self.__core_data["public"] = PublicParameter.from_yaml_data(
                this_data, optional=True
            )
            # specs/system/004-io-model-migration/ RN3
            if isinstance(self.__core_data["public"].value, bool):
                self.__base.is_public = self.__core_data["public"].value

        def acquire_structured_name(this_data: dict) -> None:
            nonlocal self

            def record_value(value: str) -> None:
                nonlocal self
                self._assign_structured_name(StructuredName(value))

            string_parameter(
                this_data, "structuredName", record_value, optional=True
            )

            if (self.__structured_name is None) and (
                self.__parent_module is not None
            ):
                # Pre-006 YAML file: no structuredName key was present.
                # Backfill from the parent Module, if it has one -- getattr
                # with a default, not hasattr/direct access, so this safely
                # no-ops against lightweight MockModule/bare Module()
                # parents used by some register-level unit tests that
                # don't implement this concept.
                next_register_structured_name = getattr(
                    self.__parent_module,
                    "_next_register_structured_name",
                    None,
                )
                if next_register_structured_name is not None:
                    backfilled_structured_name = next_register_structured_name()
                    if backfilled_structured_name is not None:
                        self._assign_structured_name(backfilled_structured_name)

        def acquire_next_field_index(this_data: dict) -> None:
            nonlocal self

            def record_value(value: int) -> None:
                nonlocal self
                self.__next_field_index = value
                # specs/system/004-io-model-migration/ RN13
                self.__mirror_next_field_index_to_base()

            integer_parameter(
                this_data, "nextFieldIndex", record_value, optional=True
            )

        def acquire_summary(this_data: dict) -> None:
            nonlocal self
            self.__core_data["summary"] = Parameter.from_yaml_data(
                this_data, "summary", optional=True
            )
            # specs/system/004-io-model-migration/ RN1
            if isinstance(self.__core_data["summary"].value, str):
                self.__base.summary = self.__core_data["summary"].value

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
            # specs/system/004-io-model-migration/ UD2: mirror user params onto
            # the pydantic model.
            self.__mirror_user_params_to_base()

        def get_parameters(this_data: dict) -> bool:
            acquire_constraints(this_data)
            acquire_description(this_data)
            acquire_mode(this_data)
            acquire_name(this_data)
            acquire_public(this_data)
            acquire_structured_name(this_data)
            acquire_next_field_index(this_data)
            acquire_summary(this_data)

            # Field acquisition must be done after the basic register data is
            # acquired.
            acquire_fields(this_data)

            # Backfill any fields that didn't have a structuredName key
            # (pre-006 YAML) before acquire_bit_map runs, since bit map
            # destinationId matching (task 19) prefers structured_name.
            backfill_field_structured_names(this_data)

            # BitMap acquisition must come after the other parameters because it
            # uses those parameters as part of the set up.
            acquire_bit_map(this_data)

            acquire_user_defined_parameters(this_data)

            # Legacy artifact of not using exceptions to signal problems.
            return True

        return complex_parameter(
            yaml_data, Register.__yaml_name, get_parameters, optional=optional
        )

    def __encode_core_parameters(self: _T) -> typing.List[dict]:
        """
        Encode Register core parameters ready for use with yaml.dump.

        :return: List of encoded parameters.
        """

        # specs/system/004-io-model-migration/ B7.5: re-run the bit_fields
        # and bit_map mirrors before the `fields` / `bitmap` branches below
        # read `self.__base` (rationale in `core_parameters`). RN12 added the
        # bit_map re-run for the same reason.
        self.__mirror_bit_fields_to_base()
        self.__mirror_bit_map_to_base()
        # specs/system/004-io-model-migration/ RN13: defensive symmetry with the
        # bit_fields / bit_map re-runs above (see the fuller note in
        # `core_parameters`) -- no known staleness vector for this plain-int
        # counter, just a consistent hook for RM6's whole-tree re-mirror.
        self.__mirror_next_field_index_to_base()
        # specs/system/004-io-model-migration/ UD2: re-run the recompute-fresh
        # user params mirror at encode time for the same reason.
        self.__mirror_user_params_to_base()

        encoded_parameters = list()
        encoded_parameters.append(
            parameter("_size_memory_units", self.size_memory_units)
        )

        for key, parameter_data in self.__core_data.items():
            if key in _BASE_READ_KEYS:
                # specs/system/004-io-model-migration/ RN4: serialize from
                # the pydantic model (same insertion order as before). Modes
                # is a str Enum, so emit .value -- a raw Enum would hit
                # yaml's object representer instead of a plain string.
                base_value = getattr(self.__base, _BASE_READ_KEYS[key])
                if isinstance(base_value, Modes):
                    base_value = base_value.value
                parameter_yaml_data = parameter(key, base_value)
            elif key == "fields":
                # specs/system/004-io-model-migration/ RN11: serialize the
                # pydantic bit_fields snapshot the same way
                # BitFieldsParameter.to_yaml_data() did, so the encoded YAML
                # stays byte-identical -- a dedicated branch (not the
                # _BASE_SERIALIZE_ONLY_KEYS one below) because the on-disk
                # top-level key is "bitFields", not "fields", and the base
                # value is a list of FieldEncapsulation, each dumped
                # individually rather than a single model with .model_dump().
                # UD0 slice: exclude user_defined to preserve legacy encoding.
                parameter_yaml_data = {
                    "bitFields": [
                        encapsulation.model_dump(
                            by_alias=True,
                            exclude_none=True,
                            exclude={"field": {"user_defined"}},
                        )
                        for encapsulation in self.__base.bit_fields
                    ]
                }
            elif key in _BASE_SERIALIZE_ONLY_KEYS:
                # specs/system/004-io-model-migration/ RN8: serialize the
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

        # structured_name is None until assigned (Module.add_register, or
        # task 15's backfill for pre-006 files); nextFieldIndex is always a
        # plain int, so it always round-trips.
        if self.__structured_name is not None:
            encoded_parameters.append(
                parameter("structuredName", str(self.__structured_name))
            )
        encoded_parameters.append(
            parameter("nextFieldIndex", self.__next_field_index)
        )

        # specs/system/004-io-model-migration/ RN12: serialize the pydantic
        # bit_map snapshot instead of self.__bit_map.to_yaml_data() reading
        # the live BitMap, mirroring RN11's "bitFields" branch. mode="json"
        # (unlike RN11's python-mode dump, which it needs to preserve HexInt)
        # is required here: python-mode model_dump leaves destination_id as a
        # StructuredName and destination/source as BitRangeData objects,
        # whereas mode="json" yields the plain-string shape legacy
        # BitMap.to_yaml_data() emits ({'destinationId': <str>,
        # 'destination': '[a:b]', 'source': '[c:d]'}). BitMapData carries no
        # HexInt-style field, so there is nothing to lose in json mode.
        encoded_parameters.append(
            {
                "bitmap": [
                    entry.model_dump(
                        mode="json", by_alias=True, exclude_none=True
                    )
                    for entry in self.__base.bit_map
                ]
            }
        )

        return encoded_parameters

    def __encode_user_parameters(self: _T) -> typing.List[dict]:
        """
        Encode Register user parameters ready for use with yaml.dump.

        :return: List of encoded parameters.
        """
        encoded_parameters = list()

        for parameter_data in self.__user_data.values():
            parameter_yaml_data = parameter_data.to_yaml_data()
            encoded_parameters.append(parameter_yaml_data)

        return encoded_parameters

    def to_yaml_data(self: _T) -> dict:
        yaml_data: dict = {self.__yaml_name: {}}

        core_parameters = self.__encode_core_parameters()
        user_parameters = self.__encode_user_parameters()

        parameters = core_parameters + user_parameters

        for this_parameter in parameters:
            yaml_data[self.__yaml_name].update(this_parameter)

        return yaml_data
