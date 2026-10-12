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

"""Define memory configuration properties relating to register map export."""

import abc
import typing


class MemoryBase(metaclass=abc.ABCMeta):
    """
    Representation of MemorySpace for output using jinja2.
    """

    def __init__(self, memory_element: typing.Any, memory_size: int) -> None:
        super().__init__()

        self._element = memory_element

        self.__memory_size = memory_size

    @property
    def base_address(self) -> str:
        """
        The base address of the memory space.
        """
        return hex(self._element.base_address)

    @property
    def memory_unit_bits(self) -> int:
        """
        The number of bits per memory unit.
        """
        return self._element.memory_unit_bits

    @property
    def size(self) -> int:
        """
        The number of memory units in the memory space.
        """
        return self.__memory_size

    @property
    def memory_unit_bytes(self) -> int:
        """
        The number of bytes in one memory unit, as configured for the register
        map.

        Requires ``memory_unit_bits`` to be a positive multiple of 8, which
        ``exporter.main`` enforces for c, c++, rust and svd.
        """
        return int(self.memory_unit_bits / 8)

    @property
    @abc.abstractmethod
    def size_type(self) -> str:
        """
        The language specific type to declare for the memory units.
        """
        pass
