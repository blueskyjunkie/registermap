#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from ....export.base import FieldBase


class Field(FieldBase):
    __known_types = {
        8: "std::uint8_t",
        16: "std::uint16_t",
        32: "std::uint32_t",
        64: "std::uint64_t",
    }

    def __init__(self, field_element):
        super().__init__(field_element)

    @property
    def type(self):
        assert self._element["size"] <= max(
            [x for x in self.__known_types.keys()]
        )

        least_size = min(
            [x for x in self.__known_types.keys() if x >= self._element["size"]]
        )

        this_type = self.__known_types[least_size]

        return this_type
