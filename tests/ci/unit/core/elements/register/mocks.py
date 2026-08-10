#
# Copyright 2018 Russell Smiley
#
# This file is part of registerMap.
#
# registerMap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registerMap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
#
from registermap.core._observable import Observable


class MockPreviousRegister:
    def __init__(
        self, start_address=None, end_address=None, size_memory_units=None
    ):
        self.size_change_notifier = Observable()
        self.address_change_notifier = Observable()

        self.__address = start_address
        if (end_address is not None) and (start_address is not None):
            self.__end_address = end_address
            self.__size_memory_units = self.__end_address - self.__address + 1
        elif (size_memory_units is not None) and (start_address is not None):
            self.__size_memory_units = size_memory_units
            self.__end_address = self.__address + self.__size_memory_units - 1
        elif (size_memory_units is not None) and (end_address is not None):
            self.__end_address = end_address
            self.__size_memory_units = size_memory_units
            self.__address = self.__end_address - self.__size_memory_units + 1
        elif (start_address is None) and (
            size_memory_units is not None or end_address is not None
        ):
            raise RuntimeError(
                "Must specify address if specifying end address or size"
            )
        else:
            self.__size_memory_units = None
            self.__end_address = None

    @property
    def address(self):
        return self.__address

    @address.setter
    def address(self, value):
        if self.__address is not None:
            addressChange = value - self.__address
            self.__address = value
            self.__end_address += addressChange
        else:
            self.__address = value
            self.__end_address = self.__address + self.__size_memory_units - 1

        self.address_change_notifier.notify_observers()

    @property
    def end_address(self):
        return self.__end_address

    @end_address.setter
    def end_address(self, value):
        self.__end_address = value
        # For the purpose of testing, assume that a change in end address always
        # signals a size change.
        self.__size_memory_units = self.__end_address - self.__address + 1
        self.size_change_notifier.notify_observers()

    @property
    def size_memory_units(self):
        return self.__size_memory_units

    @size_memory_units.setter
    def size_memory_units(self, value):
        self.__size_memory_units = value
        self.__end_address = self.__address + self.__size_memory_units - 1
        self.size_change_notifier.notify_observers()
