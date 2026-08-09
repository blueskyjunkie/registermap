#  Copyright (c) 2026 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Define the interface implemented by elements that own a BitMap."""

import abc

from ._bitmap import BitMap


class BitStoreInterface(metaclass=abc.ABCMeta):
    """Interface for register map elements that own a bit mapping."""

    @property
    @abc.abstractmethod
    def bit_map(self) -> BitMap:
        pass

    @property
    @abc.abstractmethod
    def id(self) -> int:
        pass

    @property
    @abc.abstractmethod
    def size_bits(self) -> int:
        pass
