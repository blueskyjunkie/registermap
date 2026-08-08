#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.
import typing

from ..memory import (
    AddressIndex,
    BitSize,
    OptionalBitSize,
    OptionalMemorySize,
)

DEFAULT_ADDRESS_BITS: OptionalBitSize = None
DEFAULT_BASE_ADDRESS: AddressIndex = typing.cast(AddressIndex, 0x0)
DEFAULT_PAGE_SIZE_MEMORY_UNITS: OptionalMemorySize = None
DEFAULT_MEMORY_UNIT_BITS: BitSize = typing.cast(BitSize, 8)

DEFAULT_EMPTY_TEXT = ""
