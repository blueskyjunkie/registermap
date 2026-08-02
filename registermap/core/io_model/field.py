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
from ._names import OptionalStructuredName


def field_parent(v: OptionalStructuredName) -> OptionalStructuredName:
    assert (
        (v is not None)
        and (v.field is None)
        and (v.module_global_field is not None)
        and (v.register is not None)
    )

    return v


class FieldData(pydantic.BaseModel):
    description: str = DEFAULT_EMPTY_TEXT
    summary: str = DEFAULT_EMPTY_TEXT

    name: str

    parent: typing.Annotated[
        OptionalStructuredName, pydantic.AfterValidator(field_parent)
    ]
    reset_value: int
    size: BitSize


class FieldEncapsulation(pydantic.BaseModel):
    field: FieldData


FieldCollection = typing.List[FieldEncapsulation]
