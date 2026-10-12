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

"""Define register properties relating to register map export."""

import abc
import typing

from ...core.interval import make_contiguous


class RegisterFieldsIndirection:
    def __init__(
        self, field_elements: typing.List[typing.Any], FieldType: type
    ) -> None:
        self.__elements = field_elements
        self.__FieldType = FieldType

    def __getitem__(self, item: int) -> typing.Any:
        return self.__FieldType(self.__elements[item])

    def __len__(self) -> int:
        return len(self.__elements)


class RegisterBase(metaclass=abc.ABCMeta):
    """
    Representation of a Register for output using jinja2.

    `RegisterBase` just represents the assigned fields in the export. See
    `RegisterContiguousFieldIntervals` for a representation including unassigned
    and reserved bit intervals.
    """

    def __init__(self, element: typing.Any, FieldType: type) -> None:
        super().__init__()

        self._element = element
        self._FieldType = FieldType

    @property
    def name(self) -> str:
        return self._element["name"]

    @property
    def fields(self) -> RegisterFieldsIndirection:
        return RegisterFieldsIndirection(
            list(self._element["fields"].values()), self._FieldType
        )

    @property
    def address(self) -> str:
        """
        The absolute address of the register in the register map, formatted for
        text output in hexadecimal.
        """
        return hex(self._element.start_address)

    @property
    def offset(self) -> str:
        """
        The offset of the register in the register map, relative to the base
        address of the register map, formatted for text output in hexadecimal.
        """
        return hex(self._element.offset)

    @property
    def module_offset(self) -> str:
        """
        The offset of the register in the register map, relative to its parent
        module, formatted for text output in hexadecimal.
        """
        return hex(self._element.module_offset)

    @property
    def memory_unit_bytes(self) -> int:
        """
        The number of bytes in one memory unit, as configured for the register
        map.

        Requires ``memory_unit_bits`` to be a positive multiple of 8, which
        ``exporter.main`` enforces for c, c++, rust and svd.
        """
        return int(self._element.memory.memory_unit_bits / 8)

    @property
    def preceding_gap_bytes(self) -> int:
        """
        The size of any gap between the end address of the preceding register
        and the start address of this register.

        For sequential registers the start address would be one more than the
        end address of the preceding register, resulting in a gap of zero.
        """
        return (
            self._element.start_address
            - self._element.previous_element.end_address
            - 1
        ) * self.memory_unit_bytes


class RegisterContiguousFieldIntervals(RegisterBase):
    """
    Represent the register with a field for every bit interval, including
    unassigned or reserved ranges. For C and C++ idiomatic export,.
    """

    def __init__(self, element: typing.Any, FieldType: type) -> None:
        super().__init__(element, FieldType)

        self.__field_items = element["fields"].items()

    @property
    def fields(self) -> RegisterFieldsIndirection:
        register_intervals = make_contiguous(
            self._element.bit_map.source_intervals,
            (self._element.size_bits - 1),
        )

        contiguous_fields = list()
        for this_interval in register_intervals:
            try:
                this_field = self.__find_field_from_interval(this_interval)

                contiguous_fields.append(this_field)
            except RuntimeError:
                # The interval must be an "unassigned" insertion so create a
                # dummy field to capture the necessary size. Duck typing at
                # work...
                contiguous_fields.append(
                    {
                        "name": "",
                        "size": this_interval.size,
                    }
                )

        return RegisterFieldsIndirection(contiguous_fields, self._FieldType)

    def __find_field_from_interval(self, interval: typing.Any) -> typing.Any:
        field_owns_interval = list()
        for name, field in self.__field_items:
            field_interval_values = list()
            for (
                source_interval,
                field_destination_interval,
            ) in field.bit_map.destination_intervals.items():
                field_interval_values.append(field_destination_interval.value)

            assert len(field_interval_values) == 1

            if interval.value == field_interval_values[0]:
                field_owns_interval.append(field)

        if len(field_owns_interval) != 1:
            raise RuntimeError("Interval not found in field destinations")

        return field_owns_interval[0]
