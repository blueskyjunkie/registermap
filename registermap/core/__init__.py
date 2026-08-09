#
# Copyright 2017 Russell Smiley
#
# This file is part of registermap.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#

"""Core objects consumed by other parts of ``registermap``."""

from ._core import AddressObservedElement, SizeObservedElement  # noqa: F401
from ._parameters import ElementsParameter, ModulesParameter  # noqa: F401
from ._registermap import RegisterMap  # noqa: F401
from .memory import (  # noqa: F401
    AddressableElementInterface,
    AddressableMemoryElement,
    AddressIndex,
    BitSize,
    BitsMemoryElement,
    MemoryConfiguration,
    MemorySize,
    MemoryUnitMemoryElement,
    OptionalAddressIndex,
    OptionalBitSize,
    OptionalMemorySize,
)
