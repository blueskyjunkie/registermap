#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map module data model for input and output."""

import typing

import pydantic

from ._constraints import ConstraintCollection
from ._default_values import DEFAULT_EMPTY_TEXT
from ._names import OptionalStructuredName, StructuredName
from ._register import RegisterCollection


class ModuleData(pydantic.BaseModel):
    # specs/system/004-io-model-migration/ Slice UD0: user-defined parameters
    # now ride a declared `user_defined` sub-member populated by
    # `io_model.RegisterMap.load()`'s pre-validate raw-dict sweep;
    # `extra="ignore"` (over `forbid`) so an unknown key from a newer build is
    # not a hard load error. populate_by_name=True lets model_validate accept
    # the legacy on-disk camelCase keys (structuredName, nextRegisterIndex) that
    # the pydantic.Field(alias=...) declarations below map -- the same
    # technique RegisterData and ConstraintCollection use (see AGENTS.md
    # "Ongoing migration to pydantic").
    model_config = pydantic.ConfigDict(
        extra="ignore",
        populate_by_name=True,
    )

    description: str = DEFAULT_EMPTY_TEXT
    summary: str = DEFAULT_EMPTY_TEXT

    name: typing.Optional[str] = None
    structured_name: OptionalStructuredName = pydantic.Field(
        default=None, alias="structuredName"
    )

    constraints: ConstraintCollection

    instances: int = 1
    registers: RegisterCollection

    next_register_index: int = pydantic.Field(
        default=0, alias="nextRegisterIndex"
    )

    user_defined: dict[str, typing.Any] = pydantic.Field(
        default_factory=dict, alias="userDefined"
    )

    @classmethod
    def create(
        cls: typing.Type["ModuleData"],
        next_module_global_field_index: int,
        **kwargs: typing.Any,
    ) -> typing.Tuple["ModuleData", int]:
        """Construct a ModuleData, assigning its structured_name.

        Args:
            next_module_global_field_index: the current value of the
                owning `RegisterMap`'s persisted next-available-index
                counter for this shared module/global-field scope.
            **kwargs: the remaining `ModuleData` fields.

        Returns:
            The newly constructed `ModuleData`, and the counter value the
            caller should persist on the owning `RegisterMap` for the next
            assignment.
        """
        structured_name, next_index = StructuredName.next_module_global_field(
            next_module_global_field_index
        )
        return (
            cls(structured_name=str(structured_name), **kwargs),
            next_index,
        )


class ModuleEncapsulation(pydantic.BaseModel):
    module: ModuleData
