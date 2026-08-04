#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map data model for input and output."""

import typing

import pydantic

from ._default_values import DEFAULT_EMPTY_TEXT
from .memory import MemoryConfiguration
from .module import ModuleEncapsulation

ModuleCollection = typing.List[ModuleEncapsulation]


class RegisterMap(pydantic.BaseModel):
    description: str = DEFAULT_EMPTY_TEXT
    summary: str = DEFAULT_EMPTY_TEXT

    memory_space: MemoryConfiguration
    modules: ModuleCollection

    next_module_global_field_index: int = 0
