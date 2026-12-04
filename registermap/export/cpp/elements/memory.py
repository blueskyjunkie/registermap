#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from ....export.base import MemoryBase


class Memory(MemoryBase):
    __known_types = {
        8: "std::uint_least8_t",
        16: "std::uint_least16_t",
        32: "std::uint_least32_t",
        64: "std::uint_least64_t",
    }

    def __init__(self, memory_element, memory_size):
        super().__init__(memory_element, memory_size)

        self.alignment = ""

    @property
    def size_type(self):
        assert self.memory_unit_bits <= max(
            [x for x in self.__known_types.keys()]
        )

        least_size = min(
            [x for x in self.__known_types.keys() if x >= self.memory_unit_bits]
        )

        this_type = self.__known_types[least_size]

        return this_type
