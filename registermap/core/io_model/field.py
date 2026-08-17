#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map field data model for input and output."""

import typing

import pydantic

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


class FieldData(pydantic.BaseModel):
    # specs/features/012-io-model-user-defined-parameters/: legacy Field
    # supports arbitrary user-defined YAML parameters that must round-trip
    # verbatim; pydantic's default extra="ignore" would silently drop them.
    model_config = pydantic.ConfigDict(extra="allow")

    description: str = DEFAULT_EMPTY_TEXT
    summary: str = DEFAULT_EMPTY_TEXT

    name: str
    structured_name: OptionalStructuredName = None

    parent: typing.Annotated[
        OptionalStructuredName, pydantic.AfterValidator(field_parent)
    ]
    reset_value: int
    size: BitSize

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
