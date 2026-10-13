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
import typing

import pydantic

from registermap.core.elements.base import (
    IdentityElement,
)

from ....core._observable import Observable, notify_or_restore
from ....core.bits import BitMap, BitStoreInterface
from ....core.io_model import FieldData, StructuredName
from ....core.memory import BitSize
from ....core.observer import SizeChangeObserver
from ....exceptions import ConfigurationError, ParseError
from ._parameters import (
    GlobalParameter,
    NameParameter,
    Parameter,
    ResetValueParameter,
    SizeParameter,
    StringParameter,
)

log = logging.getLogger(__name__)

_T = typing.TypeVar("_T", bound="Field")

# specs/system/004-io-model-migration/ B3: legacy Field key -> attribute on
# the pydantic FieldData (__base) for write-through migration.
_KEY_TO_BASE_ATTRIBUTE: typing.Dict[str, str] = {
    "description": "description",
    "summary": "summary",
    "name": "name",
    "resetValue": "reset_value",
    "size": "size",
}
_STR_BASE_ATTRIBUTES = frozenset({"description", "summary", "name"})
_BASE_ATTRIBUTE_TO_KEY: typing.Dict[str, str] = {
    attr: key for key, attr in _KEY_TO_BASE_ATTRIBUTE.items()
}


class Field(IdentityElement, BitStoreInterface):
    """
    Representation of a bit field in a register.

    The following parameters are available for every BitField:

    # description (str) - Expanded description of the BitField object.
    # global (bool) - Assert whether or not the BitField object is global.
    # name (str) - Alphanumeric name of the BitField object.
    # public (bool) - Assert whether or not the BitField object is public.
    # resetValue (int) - Reset (default) value of the BitField object.
    # size (int) - The number of bits in the BitField object.
    # summary (str) - Short description of the BitField object.
    """

    __default_name = "unassigned"

    __base: FieldData

    def __init__(self: _T, parent: typing.Optional[typing.Any] = None) -> None:
        super().__init__()

        self.size_change_notifier = Observable()

        self.__bit_map = BitMap(self)
        self.__parent_register = parent
        self.__size_change_observer = SizeChangeObserver(self)

        # structured_name (specs/features/
        # 006-legacy-layer-structured-name-wiring/) is assigned once, by the
        # owning Register (local fields) or RegisterMap (global fields), via
        # _assign_structured_name -- never set here at construction time.
        self.__structured_name: typing.Optional[StructuredName] = None

        self.__core_data: typing.Dict[str, typing.Any] = {
            "description": StringParameter(name="description", value=""),
            "global": GlobalParameter(self),
            "name": NameParameter(value=self.__default_name),
            "resetValue": ResetValueParameter(value=0, size=0),
            "summary": StringParameter(name="summary", value=""),
        }
        self.__core_data["size"] = SizeParameter(self.__core_data["resetValue"])

        # specs/system/004-io-model-migration/ B1: description/summary are
        # backed by __base; structured_name stays None (the element's own
        # __structured_name too) until the owning Register/RegisterMap
        # calls _assign_structured_name, which also fills __base.
        self.__base = FieldData(
            name=self.__default_name,
            structured_name=None,
            parent=None,
            reset_value=0,
            size=typing.cast(BitSize, 0),
        )

        self.__user_data: typing.Dict[str, Parameter] = (
            collections.OrderedDict()
        )

        # specs/system/004-io-model-migration/ B8: make data.parent correct
        # right after Register.add_field constructs Field(parent=self),
        # including the bare-register case where _assign_structured_name
        # never fires.
        self.__mirror_parent_to_base()

    def __getitem__(self: _T, item: str) -> typing.Any:
        if item in _KEY_TO_BASE_ATTRIBUTE:
            # specs/system/004-io-model-migration/ B6: the five scalar core
            # parameters read from the pydantic model (always in sync with
            # the legacy storage after B5 made decode strict).
            value = getattr(self.__base, _KEY_TO_BASE_ATTRIBUTE[item])
        elif item in self.__core_data:
            value = self.__core_data[item].value
        elif item in self.__user_data:
            value = self.__user_data[item].value
        else:
            raise KeyError(
                "Field parameter not in core or user data, {0} ({1})".format(
                    item, self.canonical_id
                )
            )

        return value

    def __setitem__(self: _T, key: str, value: typing.Any) -> None:
        previous_size = (
            self.__core_data["size"].value if key == "size" else None
        )

        if key in _KEY_TO_BASE_ATTRIBUTE and key in self.__core_data:
            self.__set_mirrored_core_item(key, value)
        elif key in self.__core_data:
            self.__core_data[key].value = value
        else:
            assert not key.startswith("_")

            # Assume user data
            self.__user_data[key] = Parameter(name=key, value=value)
            # specs/system/004-io-model-migration/ UD1: mirror user params onto
            # the pydantic model.
            self.__mirror_user_params_to_base()

        if key == "size":
            log.debug(
                "Notifying on field size change, {0}: {1}".format(
                    self.__core_data["name"].value, value
                )
            )

            # An observer rejecting the new size undoes the write, so the
            # field never keeps a size its neighbours refused.
            notify_or_restore(
                self.size_change_notifier.notify_observers,
                lambda: self.__restore_size(previous_size),
                "field size",
            )

    def __restore_size(self: _T, previous_size: typing.Any) -> None:
        self.__core_data["size"].value = previous_size
        self.__set_base_attribute("size")

    def __set_mirrored_core_item(self: _T, key: str, value: typing.Any) -> None:
        # The legacy Parameter is written first (it owns the per-key
        # validation), then mirrored onto the pydantic FieldData model, which
        # re-validates the cross-field bound (reset_value vs size). A pydantic
        # rejection hardens to ConfigurationError at the element boundary;
        # roll both stores back so a rejected set leaves the field unchanged.
        attr = _KEY_TO_BASE_ATTRIBUTE[key]
        previous = self.__core_data[key].value
        previous_base = getattr(self.__base, attr)

        self.__core_data[key].value = value
        try:
            self.__set_base_attribute(attr)
        except ConfigurationError:
            self.__core_data[key].value = previous
            setattr(self.__base, attr, previous_base)
            raise

    def __write_through_to_base(self: _T, key: str) -> None:
        # Mirror onto the pydantic FieldData model. Legacy Params here hold
        # pre-Spec-004 values in __core_data; only mirror when the stored
        # value has the type the attribute really takes (str for
        # description/summary/name, int for resetValue/size) so legacy
        # permissive decode (e.g. description: 42) keeps working. Validation
        # failures harden to ConfigurationError at the element boundary.
        # (specs/system/004-io-model-migration/ B3)
        attr = _KEY_TO_BASE_ATTRIBUTE[key]
        value = self.__core_data[key].value
        is_str = isinstance(value, str) and attr in _STR_BASE_ATTRIBUTES
        is_int = isinstance(value, int) and attr in ("reset_value", "size")
        if is_str or is_int:
            self.__set_base_attribute(attr)

    def __set_base_attribute(self: _T, attr: str) -> None:
        # Mirror one attribute onto __base, reading the just-updated value
        # from the legacy parameter, and revalidate once so the cross-field
        # bound (reset_value vs size) is enforced even when the legacy Params
        # tolerated the combination. pydantic validation errors harden to
        # ConfigurationError here.
        try:
            setattr(
                self.__base,
                attr,
                self.__core_data[_BASE_ATTRIBUTE_TO_KEY[attr]].value,
            )
            if attr in ("reset_value", "size"):
                self._commit_base()
        except pydantic.ValidationError as e:
            raise ConfigurationError(str(e)) from e

    def _commit_base(self: _T) -> None:
        # Rebuild the mirrored FieldData from its current values so pydantic
        # re-runs the model_validator (construction-time validation), keeping
        # the reset_value-vs-size invariant on the model. Rebuilding avoids
        # validate_assignment (which would coerce hosted StructuredName
        # values on assignment); the legacy Params already guard size/reset
        # on their own paths.
        base = self.__base
        try:
            self.__base = FieldData(
                description=base.description,
                summary=base.summary,
                name=base.name,
                structured_name=(
                    str(base.structured_name)
                    if base.structured_name is not None
                    else None
                ),
                parent=str(base.parent) if base.parent is not None else None,
                reset_value=base.reset_value,
                size=base.size,
                # specs/system/004-io-model-migration/ UD1: preserve mirrored
                # user params across rebuild.
                user_defined=base.user_defined,
            )
        except pydantic.ValidationError as e:
            raise ConfigurationError(str(e)) from e

    def __mirror_parent_to_base(self: _T) -> None:
        # specs/system/004-io-model-migration/ B8: recompute-fresh mirror of
        # the live parent register onto FieldData.parent, mirroring
        # Register.__mirror_bit_fields_to_base. Fired at every __parent_register
        # reassignment (setters, YAML decode) and from Register's .data property
        # getter as part of the B7.5 freshness pattern (mirror freshness is the
        # mirror's job).
        if self.__parent_register is None:
            parent_value: typing.Optional[str] = None
        elif self.__parent_register.structured_name is not None:
            parent_value = str(self.__parent_register.structured_name)
        else:
            parent_value = self.__parent_register.canonical_id

        self.__base.parent = parent_value

    def __mirror_user_params_to_base(self: _T) -> None:
        # specs/system/004-io-model-migration/ UD1: clear-and-rebuild mirror of
        # the live legacy __user_data OrderedDict onto FieldData.user_defined,
        # keeping insertion order via dict comprehension.
        self.__base.user_defined = {
            k: p.value for k, p in self.__user_data.items()
        }

    @property
    def bit_map(self: _T) -> BitMap:
        return self.__bit_map

    @property
    def data(self: _T) -> FieldData:
        """The pydantic io_model backing this field (specs/system/
        004-io-model-migration/). Read-only, for introspection/testing of the
        migration; mutating it would bypass the legacy Parameter storage.
        """
        return self.__base

    @property
    def canonical_id(self: _T) -> str:
        if self.__parent_register is not None:
            canonical_name = "{0}.{1}".format(
                self.__parent_register.canonical_id,
                self.__base.name,
            )
        else:
            canonical_name = "{0}".format(self.__base.name)

        return canonical_name

    @property
    def structured_name(self: _T) -> typing.Optional[StructuredName]:
        """
        This field's permanent, assign-once structured name, or None if it
        hasn't been assigned yet (e.g. legacy pre-006 field still being
        loaded). See _assign_structured_name.
        """
        return self.__structured_name

    def _assign_structured_name(self: _T, value: StructuredName) -> None:
        """
        Assign this field's structured_name. Should only be called by the
        owning Register (local fields) or RegisterMap (global fields), right
        after construction -- not double-underscore private because those
        are different classes, matching the BitMap._remove_reciprocal_map
        precedent for a cross-class-but-restricted method. May only be
        called once per field -- structured_name is permanent for the
        field's lifetime (specs/features/
        006-legacy-layer-structured-name-wiring/ FR-5). In particular,
        `link_to_existing_global_field`/`link_to_existing_local_field`
        (`_register.py`) reuse an existing Field and must NOT call this.
        """
        if self.__structured_name is not None:
            raise ConfigurationError(
                "structured_name is already assigned, {0}".format(
                    self.__structured_name
                )
            )

        self.__structured_name = value
        self.__base.structured_name = value

        # specs/system/004-io-model-migration/ B8: the parent register may
        # have just gained its structured_name too; recompute the parent
        # mirror against the live register.
        self.__mirror_parent_to_base()

    @property
    def core_parameters(self: _T) -> typing.Dict[str, typing.Any]:
        """
        The dictionary cannot be used to modify the parameters.

        :return: A dictionary of the core parameters.
        """
        p = dict()
        for key, v in self.__core_data.items():
            if key in _KEY_TO_BASE_ATTRIBUTE:
                p[key] = getattr(self.__base, _KEY_TO_BASE_ATTRIBUTE[key])
            else:
                p[key] = v.value

        return p

    @property
    def user_parameters(self: _T) -> typing.Dict[str, typing.Any]:
        """
        The dictionary cannot be used to modify the parameters.

        :return: A dictionary of the user defined parameters.
        """
        p = dict()
        for key, v in self.__user_data.items():
            p[key] = v.value

        return p

    @property
    def parent(self: _T) -> typing.Optional[typing.Any]:
        """
        :return: Parent register of field. None if no parent (implies a global
        field).
        """
        return self.__parent_register

    @property
    def size_bits(self: _T) -> int:
        # specs/system/004-io-model-migration/ B6: reads the pydantic model
        # (mirrored on every size write).
        return self.__base.size

    def review_size_change(self: _T) -> None:
        # Cascade the size change
        self.size_change_notifier.notify_observers()

    @classmethod
    def from_data(
        cls: typing.Type[_T],
        model: FieldData,
        parent_register: typing.Optional[typing.Any] = None,
    ) -> _T:
        field = cls()

        field.__core_data["name"] = NameParameter(value=model.name)
        field.__write_through_to_base("name")

        field.__core_data["resetValue"] = ResetValueParameter(
            value=model.reset_value, size=model.size
        )
        field.__core_data["size"] = SizeParameter(
            field.__core_data["resetValue"]
        )
        field.__core_data["size"].size_change_notifier.add_observer(
            field.__size_change_observer
        )
        field.__write_through_to_base("size")
        field.__write_through_to_base("resetValue")

        field.__core_data["description"] = StringParameter(
            name="description", value=model.description
        )
        field.__write_through_to_base("description")

        field.__core_data["summary"] = StringParameter(
            name="summary", value=model.summary
        )
        field.__write_through_to_base("summary")

        field.__apply_parent(model.parent, parent_register)

        if model.structured_name is not None:
            field._assign_structured_name(model.structured_name)

        for name, value in model.user_defined.items():
            field.__user_data[name] = Parameter(name=name, value=value)
        field.__mirror_user_params_to_base()

        return field

    def __apply_parent(
        self: _T,
        model_parent: typing.Optional[typing.Any],
        parent_register: typing.Optional[typing.Any],
    ) -> None:
        if model_parent is not None:
            if parent_register is None:
                raise ParseError(
                    "Parent register not specified for YAML acquisition of a "
                    "local field"
                )

            value = str(model_parent)
            parent_structured_name = parent_register.structured_name
            matches_structured_name = (
                parent_structured_name is not None
                and str(parent_structured_name) == value
            )
            matches_canonical_id = parent_register.canonical_id == value

            if not (matches_structured_name or matches_canonical_id):
                raise ParseError(
                    "Parent register does not match YAML specification, "
                    "spec({0}), yaml({1})".format(
                        parent_register.canonical_id, value
                    )
                )

            self.__parent_register = parent_register

        # else: model_parent is None -> field stays global. The
        # parent_register argument is intentionally ignored in this branch,
        # matching the legacy decode behaviour of never running (and
        # therefore never assigning __parent_register) when the on-disk
        # "parent" key was absent, regardless of what parent_register the
        # caller happened to pass.

        self.__mirror_parent_to_base()

    def convert_to_local(
        self: _T,
        parent_register: typing.Any,
        remove_others: bool = False,
    ) -> None:
        """
        Convert field to non-global, that is, dedicated bit maps to a single
        register.
        """

        def remove_other_registers() -> None:
            nonlocal parent_register

            other_registers = [
                x
                for x in self.__bit_map.destinations
                if x != parent_register.bit_map.source
            ]

            assert len(other_registers) == (
                len(self.__bit_map.destinations) - 1
            )

            for this_register in other_registers:
                self.__bit_map.remove_destination(this_register)

        if parent_register.bit_map.source not in self.__bit_map.destinations:
            raise ConfigurationError(
                "Field does not map to the register selected for parent"
            )
        if not remove_others:
            if (
                parent_register.bit_map.source in self.__bit_map.destinations
            ) and (len(self.__bit_map.destinations) > 1):
                raise ConfigurationError("Field maps to multiple registers")
        else:
            remove_other_registers()

        self.__parent_register = parent_register

        # specs/system/004-io-model-migration/ B8: recompute-fresh mirror of
        # the live parent register onto FieldData.parent (structured name if
        # the register has one, else its canonical_id).
        self.__mirror_parent_to_base()

    def convert_to_global(self: _T) -> None:
        """
        Convert field to global, that is, allowing bit maps to multiple
        registers.
        """
        self.__parent_register = None
        # specs/system/004-io-model-migration/ B8: recompute-fresh mirror --
        # a global field has no parent register, so data.parent becomes None.
        self.__mirror_parent_to_base()
