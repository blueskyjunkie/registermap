#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core type declarations relating to memory configuration."""

from ._annotations import (  # noqa: F401
    AddressIndex,
    BitSize,
    MemorySize,
    OptionalAddressIndex,
    OptionalBitSize,
    OptionalMemorySize,
)
from ._configuration import MemoryConfiguration  # noqa: F401
from ._elements import (  # noqa: F401
    AddressableMemoryElement,
    BitsMemoryElement,
    MemoryUnitMemoryElement,
)
from ._interface import AddressableElementInterface  # noqa: F401
