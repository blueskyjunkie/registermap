#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from ....export.base import FieldBase


class Field(FieldBase):
    __known_types = {
        8: "u8",
        16: "u16",
        32: "u32",
        64: "u64",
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

    @property
    def bit_offset(self) -> int:
        destination_intervals = list(
            self._element.bit_map.destination_intervals.values()
        )
        assert len(destination_intervals) == 1
        return min(destination_intervals[0].value)
