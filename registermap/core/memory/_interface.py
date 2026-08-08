#  Copyright (c) 2018 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Memory related interface definitions."""

import abc
import typing

from ._annotations import OptionalAddressIndex, OptionalMemorySize

_T = typing.TypeVar("_T", bound="AddressableElementInterface")


class AddressableElementInterface(abc.ABC):
    """Interface for addressable memory elements."""

    @property
    @abc.abstractmethod
    def start_address(self: _T) -> OptionalAddressIndex:
        """Start address of the memory element, if set."""
        pass

    @property
    @abc.abstractmethod
    def end_address(self: _T) -> OptionalAddressIndex:
        """End address of the memory element, if set."""
        pass

    @property
    @abc.abstractmethod
    def size_memory_units(self: _T) -> OptionalMemorySize:
        """Size of the memory element in memory units, if set."""
        pass
