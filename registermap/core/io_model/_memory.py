#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map memory configuration data model for input and output."""

import pydantic

from ..memory import AddressIndex, BitSize, OptionalBitSize, OptionalMemorySize
from ._default_values import (
    DEFAULT_ADDRESS_BITS,
    DEFAULT_BASE_ADDRESS,
    DEFAULT_MEMORY_UNIT_BITS,
    DEFAULT_PAGE_SIZE_MEMORY_UNITS,
)


class MemoryConfiguration(pydantic.BaseModel):
    """Define memory configuration parameters.

    Field aliases match the legacy YAML key names used by the on-disk
    register map format. ``populate_by_name`` keeps the snake_case field
    names usable directly (as the rest of ``io_model`` does).
    """

    model_config = pydantic.ConfigDict(populate_by_name=True)

    address_bits: OptionalBitSize = pydantic.Field(
        alias="addressBits", default=DEFAULT_ADDRESS_BITS
    )
    base_address: AddressIndex = pydantic.Field(
        alias="baseAddress", default=DEFAULT_BASE_ADDRESS
    )
    memory_unit_bits: BitSize = pydantic.Field(
        alias="memoryUnitBits", default=DEFAULT_MEMORY_UNIT_BITS
    )
    page_size_memory_units: OptionalMemorySize = pydantic.Field(
        alias="pageSizeMemoryUnits", default=DEFAULT_PAGE_SIZE_MEMORY_UNITS
    )
