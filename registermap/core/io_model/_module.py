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
from ._names import StructuredName
from ._register import RegisterCollection


class ModuleData(pydantic.BaseModel):
    # specs/features/012-io-model-user-defined-parameters/: legacy Module
    # supports arbitrary user-defined YAML parameters that must round-trip
    # verbatim; pydantic's default extra="ignore" would silently drop them.
    model_config = pydantic.ConfigDict(extra="allow")

    description: str = DEFAULT_EMPTY_TEXT
    summary: str = DEFAULT_EMPTY_TEXT

    name: str
    structured_name: StructuredName

    constraints: ConstraintCollection

    instances: int
    registers: RegisterCollection

    next_register_index: int = 0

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
