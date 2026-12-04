#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Register view for SVD export."""

from ....export.base import RegisterBase


class Register(RegisterBase):
    """Representation of a Register for SVD output."""

    @property
    def address_offset_bytes(self) -> int:
        """Register byte offset within its module."""
        return self._element.module_offset * self.memory_unit_bytes

    @property
    def size_bits(self) -> int:
        """The size of the register in bits."""
        return self._element.size_bits

    @property
    def description(self) -> str:
        """The register description, empty when unset."""
        return self._element["description"]

    @property
    def mode(self) -> str:
        """The register access mode as its string value (e.g. "rw")."""
        return self._element["mode"].value
