#  Copyright (c) 2023 Russell Smiley
# SPDX-License-Identifier: MIT

"""Core type declarations relating to memory configuration."""

import typing

AddressIndex = typing.NewType("AddressIndex", int)
OptionalAddressIndex = typing.Optional[AddressIndex]

BitSize = typing.NewType("BitSize", int)
OptionalBitSize = typing.Optional[BitSize]

MemorySize = typing.NewType("MemorySize", int)
OptionalMemorySize = typing.Optional[MemorySize]
