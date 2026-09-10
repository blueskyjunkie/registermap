#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map field data model for input and output."""

import typing

import pydantic

from ...export.io.yaml.parameters.encode import HexInt
from ..memory import BitSize
from ._default_values import DEFAULT_EMPTY_TEXT
from ._names import OptionalStructuredName, StructuredName


def field_parent(value: OptionalStructuredName) -> OptionalStructuredName:
    # A local field's parent identifies its containing register. A global
    # field has no parent at all -- it is identified by its own
    # structured_name instead (see FieldData.create_global).
    if value is not None:
        assert (
            (value.field is None)
            and (value.module_global_field is not None)
            and (value.register is not None)
        )

    return value


def _coerce_parent(
    value: typing.Union[StructuredName, str, None],
) -> typing.Union[StructuredName, str, None]:
    # B7 (specs/system/004-io-model-migration/): a local field's parent
    # register may not have a structured_name yet, so falls back to its
    # plain legacy canonical_id string instead -- the same gap RN10 closed
    # for BitMapData.destination_id. StructuredName.__init__ raises a bare
    # RuntimeError (not ValueError) for a non-matching string, which would
    # abort pydantic's usual union-member fallback, so the fallback is done
    # explicitly here via a PlainValidator rather than relying on it.
    if value is None:
        return None
    if isinstance(value, StructuredName):
        return field_parent(value)
    try:
        structured = StructuredName(value)
    except RuntimeError:
        return value
    return field_parent(structured)


class FieldData(pydantic.BaseModel):
    # specs/system/004-io-model-migration/ Slice UD0: user-defined parameters
    # now ride a declared `user_defined` sub-member populated by
    # `io_model.RegisterMap.load()`'s pre-validate raw-dict sweep;
    # `extra="ignore"` (over `forbid`) so an unknown key from a newer build is
    # not a hard load error.
    model_config = pydantic.ConfigDict(
        extra="ignore",
        populate_by_name=True,
    )

    description: str = DEFAULT_EMPTY_TEXT
    summary: str = DEFAULT_EMPTY_TEXT

    name: str
    structured_name: OptionalStructuredName = pydantic.Field(
        default=None, alias="structuredName"
    )

    # B7.6 (specs/system/004-io-model-migration/): the legacy YAML encoder
    # omits `parent` entirely for global (module-level) fields, so a loaded
    # dict often has no "parent" key. pydantic v2 treats a union that merely
    # includes None as still-required unless an explicit default is given, so
    # `parent` needs `= None` on top of the None union member.
    parent: typing.Annotated[
        typing.Union[StructuredName, str, None],
        pydantic.PlainValidator(_coerce_parent),
    ] = None
    reset_value: int = pydantic.Field(alias="resetValue")
    size: BitSize

    user_defined: dict[str, typing.Any] = pydantic.Field(
        default_factory=dict, alias="userDefined"
    )

    # RN11 (specs/system/004-io-model-migration/): legacy always stores
    # parent/structuredName as a plain string, never a live StructuredName
    # object, in its yaml_data dict (Field.__encode_core_parameters does
    # `str(parent_structured_name)` itself). model_dump()'s default "python"
    # mode leaves a StructuredName value as the object (needed to keep
    # reset_value's HexInt wrapping -- "json" mode strips subclasses), so it
    # needs its own serializer for the same reason reset_value does.
    @pydantic.field_serializer("parent")
    def _serialize_parent(
        self, value: typing.Union[StructuredName, str, None]
    ) -> typing.Optional[str]:
        return str(value) if value is not None else None

    @pydantic.field_serializer("structured_name")
    def _serialize_structured_name(
        self, value: OptionalStructuredName
    ) -> typing.Optional[str]:
        return str(value) if value is not None else None

    # B7 (specs/system/004-io-model-migration/): legacy Field always wraps
    # resetValue in HexInt (export/io/yaml/parameters/encode.py) so it dumps
    # to YAML as hex, not decimal -- mirror that here so a future read-flip
    # of Register's bit_fields onto FieldData stays byte-identical.
    @pydantic.field_serializer("reset_value")
    def _serialize_reset_value(self, value: int) -> int:
        # Return type is annotated `int`, not `HexInt`, only because
        # pydantic can't build a core schema for a plain `int` subclass with
        # no `__get_pydantic_core_schema__`; HexInt *is* an int at runtime,
        # so the returned value is still a real HexInt instance.
        return HexInt(value)

    # specs/system/004-io-model-migration/ B3: mirror the legacy coupling
    # (ResetValueParameter.validate / SizeParameter.__validate_size) so the
    # pydantic model is as strict: positive int reset within the field's
    # capacity, non-negative size. pydantic wraps the ValueError as a
    # ValidationError.
    @pydantic.model_validator(mode="after")
    def _validate_reset_value_and_size(self: "FieldData") -> "FieldData":
        if self.size < 0:
            raise ValueError("size must be non-negative")
        if self.reset_value < 0:
            raise ValueError("reset value must be non-negative")
        max_value = (2**self.size) - 1
        if self.reset_value > max_value:
            raise ValueError(
                "reset value cannot exceed field capacity ({0})".format(
                    max_value
                )
            )

        return self

    @classmethod
    def create_global(
        cls: typing.Type["FieldData"],
        next_module_global_field_index: int,
        **kwargs: typing.Any,
    ) -> typing.Tuple["FieldData", int]:
        """Construct a global FieldData, assigning its structured_name.

        Global fields share the module/global-field counter with modules
        (FR-2) and never have a `parent` -- that's fixed here, not
        accepted from the caller, so a global field can't accidentally be
        given one.

        Args:
            next_module_global_field_index: the current value of the
                owning `RegisterMap`'s persisted next-available-index
                counter for this shared scope.
            **kwargs: the remaining `FieldData` fields (`name`,
                `reset_value`, `size`, and optionally `description`/
                `summary`) -- not `parent`.

        Returns:
            The newly constructed `FieldData`, and the counter value the
            caller should persist on the owning `RegisterMap` for the next
            assignment.
        """
        structured_name, next_index = StructuredName.next_module_global_field(
            next_module_global_field_index
        )
        return (
            cls(
                structured_name=str(structured_name),
                parent=None,
                **kwargs,
            ),
            next_index,
        )

    @classmethod
    def create_local(
        cls: typing.Type["FieldData"],
        register: "StructuredName",
        next_field_index: int,
        **kwargs: typing.Any,
    ) -> typing.Tuple["FieldData", int]:
        """Construct a local FieldData, assigning its structured_name.

        Local fields draw from their parent register's own field counter
        (FR-4), and their `parent` is fixed to that register's
        `structured_name` -- not accepted from the caller, so a local
        field can't be constructed pointing at the wrong register.

        Args:
            register: the parent register's `StructuredName`.
            next_field_index: the current value of the parent register's
                persisted next-available-field-index counter.
            **kwargs: the remaining `FieldData` fields (`name`,
                `reset_value`, `size`, and optionally `description`/
                `summary`) -- not `parent`.

        Returns:
            The newly constructed `FieldData`, and the counter value the
            caller should persist on the parent register for the next
            assignment.
        """
        structured_name, next_index = StructuredName.next_field(
            register, next_field_index
        )
        return (
            cls(
                structured_name=str(structured_name),
                parent=str(register),
                **kwargs,
            ),
            next_index,
        )


class FieldEncapsulation(pydantic.BaseModel):
    field: FieldData


FieldCollection = typing.List[FieldEncapsulation]
