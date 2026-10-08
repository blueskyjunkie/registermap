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
