#  Copyright (c) 2023 Russell Smiley
# SPDX-License-Identifier: MIT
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
