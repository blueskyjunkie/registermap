#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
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
