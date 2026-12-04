#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from ....export.base import MemoryBase


class Memory(MemoryBase):
    __known_types = {
        8: "u8",
        16: "u16",
        32: "u32",
        64: "u64",
    }

    @property
    def size_type(self) -> str:
        assert self.memory_unit_bits <= max(
            [x for x in self.__known_types.keys()]
        )

        least_size = min(
            [x for x in self.__known_types.keys() if x >= self.memory_unit_bits]
        )

        this_type = self.__known_types[least_size]

        return this_type

    @property
    def span_bytes(self) -> int:
        return self.size * self.memory_unit_bytes
