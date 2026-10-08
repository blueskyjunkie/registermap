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

"""Field view for SVD export."""

import typing

from ....export.base import FieldBase


class Field(FieldBase):
    """
    Representation of a Field for SVD output.

    Assumes a field has exactly one destination interval.
    """

    @property
    def type(self) -> str:
        """SVD has no per-field data type."""
        raise NotImplementedError("SVD export does not declare field types")

    def __destination_endpoints(self) -> typing.FrozenSet[int]:
        # The interval value holds only the start and end bit positions.
        destination_intervals = list(
            self._element.bit_map.destination_intervals.values()
        )
        assert len(destination_intervals) == 1
        return destination_intervals[0].value

    @property
    def bit_offset(self) -> int:
        """Least significant bit position of the field in its register."""
        return min(self.__destination_endpoints())

    @property
    def bit_width(self) -> int:
        """The number of bits in the field within its register."""
        endpoints = self.__destination_endpoints()
        return max(endpoints) - min(endpoints) + 1

    @property
    def description(self) -> str:
        """The field description, empty when unset."""
        return self._element["description"]
