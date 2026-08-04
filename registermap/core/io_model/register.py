#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map register data model for input and output."""

import enum
import typing

import pydantic

from ._default_values import DEFAULT_EMPTY_TEXT
from ._names import StructuredName
from .bitmap import BitMapCollection
from .constraints import ConstraintCollection
from .field import FieldCollection


class Modes(str, enum.Enum):
    r = "r"
    w = "w"
    rw = "rw"


class RegisterData(pydantic.BaseModel):
    description: str = DEFAULT_EMPTY_TEXT
    summary: str = DEFAULT_EMPTY_TEXT

    name: str
    structured_name: StructuredName

    constraints: ConstraintCollection

    bit_fields: FieldCollection
    bit_map: BitMapCollection
    is_global: bool = False
    is_public: bool = True
    mode: Modes = Modes.rw

    next_field_index: int = 0

    @classmethod
    def create(
        cls: typing.Type["RegisterData"],
        module_global_field: "StructuredName",
        next_register_index: int,
        **kwargs: typing.Any,
    ) -> typing.Tuple["RegisterData", int]:
        """Construct a RegisterData, assigning its structured_name.

        Args:
            module_global_field: the parent module's `StructuredName`.
            next_register_index: the current value of the parent module's
                persisted next-available-register-index counter.
            **kwargs: the remaining `RegisterData` fields.

        Returns:
            The newly constructed `RegisterData`, and the counter value the
            caller should persist on the parent module for the next
            assignment.
        """
        structured_name, next_index = StructuredName.next_register(
            module_global_field, next_register_index
        )
        return (
            cls(structured_name=str(structured_name), **kwargs),
            next_index,
        )


class RegisterEncapsulation(pydantic.BaseModel):
    register: RegisterData


RegisterCollection = typing.List[RegisterEncapsulation]
