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

"""Memory space view for SVD export."""

from ....export.base import MemoryBase


class Memory(MemoryBase):
    """Representation of the memory space for SVD output."""

    @property
    def size_type(self) -> str:
        """SVD has no language type for memory units."""
        raise NotImplementedError("SVD export does not declare memory types")
