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

from ....export.base import RegisterBase
from ....export.base.register import RegisterFieldsIndirection


class Register(RegisterBase):
    """Representation of a Register for Rust output using jinja2."""

    @property
    def fields(self) -> RegisterFieldsIndirection:
        """Fields ordered by ascending bit offset."""
        raw_fields = list(self._element["fields"].values())
        raw_fields.sort(key=lambda field: self._FieldType(field).bit_offset)
        return RegisterFieldsIndirection(raw_fields, self._FieldType)

    @property
    def size_bytes(self) -> int:
        """The size of the register in bytes."""
        return self._element.size_memory_units * self.memory_unit_bytes

    @property
    def module_offset_bytes(self) -> str:
        """Register's byte offset within its module (hex string)."""
        return hex(self._element.module_offset * self.memory_unit_bytes)

    @property
    def type(self) -> str:
        """The Rust type corresponding to the register size."""
        __known_types = {
            8: "u8",
            16: "u16",
            32: "u32",
            64: "u64",
        }

        assert self._element.size_bits <= max(__known_types.keys())

        least_size = min(
            x for x in __known_types.keys() if x >= self._element.size_bits
        )

        return __known_types[least_size]
