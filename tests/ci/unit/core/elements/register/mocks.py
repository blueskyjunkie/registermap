#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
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
