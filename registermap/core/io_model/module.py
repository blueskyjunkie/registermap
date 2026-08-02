#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map module data model for input and output."""

import pydantic

from ._default_values import DEFAULT_EMPTY_TEXT
from .constraints import ConstraintCollection
from .register import RegisterCollection


class ModuleData(pydantic.BaseModel):
    description: str = DEFAULT_EMPTY_TEXT
    summary: str = DEFAULT_EMPTY_TEXT

    name: str

    constraints: ConstraintCollection

    instances: int
    registers: RegisterCollection


class ModuleEncapsulation(pydantic.BaseModel):
    module: ModuleData
