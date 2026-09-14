#
# Copyright 2018 Russell Smiley
#
# This file is part of registermap.
#
# registermap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registermap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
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
