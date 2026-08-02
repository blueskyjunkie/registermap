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
from .bit_map import BitMapCollection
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

    constraints: ConstraintCollection

    bit_fields: FieldCollection
    bit_map: BitMapCollection
    is_global: bool = False
    is_public: bool = True
    mode: Modes = Modes.rw


class RegisterEncapsulation(pydantic.BaseModel):
    register: RegisterData


RegisterCollection = typing.List[RegisterEncapsulation]
