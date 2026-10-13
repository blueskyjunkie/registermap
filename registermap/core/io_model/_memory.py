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


def validate_address_bits(value: typing.Any) -> None:
    """Check a maximum address width before any coercion or write.

    Shared by `MemoryConfiguration` load validation and
    `core.memory.MemoryConfiguration.address_bits` so the rule cannot drift
    between the YAML/model path and the live element path.

    None is valid (unlimited address bits) and is not checked here. Non-int
    values are not checked here either; the live setter rejects them itself.

    Args:
        value: The candidate address width in bits, or None for unlimited.

    Raises:
        ConfigurationError: when `value` is an int less than 1.
    """
    if isinstance(value, int) and value < 1:
        raise ConfigurationError(
            "Memory address bits must be at least 1, not {0}".format(value)
        )


def validate_base_address(value: typing.Any) -> None:
    """Check a base address before any coercion or write.

    Shared by `MemoryConfiguration` load validation and
    `core.memory.MemoryConfiguration.base_address` so the rule cannot drift
    between the YAML/model path and the live element path.

    Args:
        value: The candidate base address. Non-int values are not checked
            here.

    Raises:
        ConfigurationError: when `value` is an int less than 0.
    """
    if isinstance(value, int) and value < 0:
        raise ConfigurationError(
            "Base address must be non-negative, not {0}".format(value)
        )


def validate_page_size_memory_units(value: typing.Any) -> None:
    """Check a page size before any coercion or write.

    Shared by `MemoryConfiguration` load validation and
    `core.memory.MemoryConfiguration.page_size_memory_units` so the rule cannot
    drift between the YAML/model path and the live element path.

    None (paging disabled) is valid and is not checked here. Non-int values are
    not checked here either; the live setter rejects them itself.

    Args:
        value: The candidate page size in memory units, or None to disable
            paging.

    Raises:
        ConfigurationError: when `value` is an int less than 1.
    """
    if isinstance(value, int) and value < 1:
        raise ConfigurationError(
            "Page size must be at least 1, not {0}".format(value)
        )


def validate_base_address_within_memory(
    base_address: typing.Any, maximum_memory_address: typing.Any
) -> None:
    """Check a base address lies within the addressable memory.

    Shared by `MemoryConfiguration` load validation and
    `core.memory.MemoryConfiguration.base_address` so the rule cannot drift
    between the YAML/model path and the live element path.

    A falsy `maximum_memory_address` (unlimited address bits) disables the
    check.

    Args:
        base_address: The candidate base address.
        maximum_memory_address: The first address beyond the addressable
            memory, i.e. ``2 ** address_bits``, or None when unlimited.

    Raises:
        ConfigurationError: when `base_address` exceeds
            `maximum_memory_address`.
    """
    if maximum_memory_address and (base_address > maximum_memory_address):
        raise ConfigurationError(
            "Base address must be less than maximum addressable memory, "
            + hex(base_address)
            + " < "
            + hex(maximum_memory_address)
        )


def validate_page_size_has_address_bits(
    page_size: typing.Any, address_bits: typing.Any
) -> None:
    """Check a page size is only specified once address bits are known.

    Shared by `MemoryConfiguration` load validation and
    `core.memory.MemoryConfiguration.page_size_memory_units` so the rule cannot
    drift between the YAML/model path and the live element path.

    Args:
        page_size: The candidate page size, or None for paging disabled.
        address_bits: The address width in bits, or None for unlimited.

    Raises:
        ConfigurationError: when a page size is given without address bits.
    """
    if (page_size is not None) and (address_bits is None):
        raise ConfigurationError("Must specify address size before page size")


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

    @pydantic.field_validator("address_bits", mode="after")
    @classmethod
    def _validate_address_bits(
        cls, value: typing.Optional[int]
    ) -> typing.Optional[int]:
        validate_address_bits(value)
        return value

    @pydantic.field_validator("base_address", mode="after")
    @classmethod
    def _validate_base_address(cls, value: int) -> int:
        validate_base_address(value)
        return value

    @pydantic.field_validator("page_size_memory_units", mode="after")
    @classmethod
    def _validate_page_size_memory_units(
        cls, value: typing.Optional[int]
    ) -> typing.Optional[int]:
        validate_page_size_memory_units(value)
        return value

    # Inter-field rules need both values, so they run after all fields have
    # been coerced and validated individually.
    @pydantic.model_validator(mode="after")
    def _validate_inter_field(self) -> "MemoryConfiguration":
        validate_page_size_has_address_bits(
            self.page_size_memory_units, self.address_bits
        )
        if self.address_bits is not None:
            validate_base_address_within_memory(
                self.base_address, pow(2, self.address_bits)
            )
        return self
