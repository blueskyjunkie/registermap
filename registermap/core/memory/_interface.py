#  Copyright (c) 2018 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Memory related interface definitions."""

import abc
import typing

from ._annotations import AddressIndex, MemoryIndex

T = typing.TypeVar("T", bound="AddressableElementInterface")


class AddressableElementInterface(abc.ABC):
    """Interface for addressable memory elements."""

    @property
    @abc.abstractmethod
    def start_address(self: T) -> AddressIndex:
        """Start address of the memory element."""
        pass

    @property
    @abc.abstractmethod
    def end_address(self: T) -> AddressIndex:
        """End address of the memory element."""
        pass

    @property
    @abc.abstractmethod
    def size_memory_units(self: T) -> MemoryIndex:
        """Size of the memory element in memory units."""
        pass
