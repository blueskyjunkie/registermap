#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map memory configuration data model for input and output."""

import typing

import pydantic

from ...exceptions import ConfigurationError
from ..memory import AddressIndex, BitSize, OptionalBitSize, OptionalMemorySize
from ._default_values import (
    DEFAULT_ADDRESS_BITS,
    DEFAULT_BASE_ADDRESS,
    DEFAULT_MEMORY_UNIT_BITS,
    DEFAULT_PAGE_SIZE_MEMORY_UNITS,
)


def validate_memory_unit_bits(value: typing.Any) -> None:
    """Check a memory unit width before any coercion or write.

    Shared by `MemoryConfiguration` load validation and
    `core.memory.MemoryConfiguration.memory_unit_bits` so the rule cannot drift
    between the YAML/model path and the live element path.

    A bool is an int subclass, so True passes as 1 and False is rejected as 0.
    A lower bound of 1 is checked here rather than with `ge=1`, which would
    raise pydantic.ValidationError instead of ConfigurationError.

    The model path calls this in an after-validator, so `value` is already
    coerced by pydantic (e.g. "0", 0.0 and False all arrive as int 0). The
    live setter calls it with the raw value, where non-int values are not
    checked here and the setter rejects them itself.

    Args:
        value: The candidate memory unit width in bits. Non-int values are
            not checked here.

    Raises:
        ConfigurationError: when `value` is an int less than 1.
    """
    if isinstance(value, int) and value < 1:
        raise ConfigurationError(
            "Memory unit bits must be at least 1, not {0}".format(value)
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

    # mode="after" runs once pydantic has coerced the input to int, so
    # quoted/float forms ("0", 0.0, "-8", -8.0) and False are checked on their
    # coerced value. See validate_memory_unit_bits for the rule and why it is
    # not `ge=1`.
    @pydantic.field_validator("memory_unit_bits", mode="after")
    @classmethod
    def _validate_memory_unit_bits(cls, value: int) -> int:
        validate_memory_unit_bits(value)
        return value
