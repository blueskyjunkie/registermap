#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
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
