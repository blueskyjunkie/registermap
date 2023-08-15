#
# Copyright 2017 Russell Smiley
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

import typing

from ...core.memory import AddressableElementInterface
from ...core.observable import Observable
from ...core.observer import SizeChangeObserver
from ...exceptions import ConfigurationError
from .configuration import MemoryConfiguration

SizeValue = typing.NewType("SizeValue", int)


class BitsMemoryElement(Observable):
    """A "collection of bits" memory element.

    The `BitsMemoryElement` is `Observable` so that the user can receive
    notification of a size change if needed.
    """

    def __init__(self, sizeBits: SizeValue = None):
        super().__init__()

        self.__sizeObserver = SizeChangeObserver(self)

        self.__sizeBits = SizeValue(sizeBits)

    @property
    def sizeBits(self) -> SizeValue:
        """
        Number of bits spanned by the element.
        """
        return self.__sizeBits

    @sizeBits.setter
    def sizeBits(self, v: SizeValue):
        self.__sizeBits = v
        self.notifyObservers()

    def __setattr__(self, key, value):
        """
        Create a "set only" property for ``sizeBitsNoNotify``.

        :param key:
        :param value:
        """
        if key == "sizeBitsNoNotify":
            # assign the bits and don't notify
            self.__sizeBits = value
        else:
            super().__setattr__(key, value)


class MemoryUnitMemoryElement(BitsMemoryElement):
    def __init__(
        self, memory_unit_bits: SizeValue, size_memory_units: SizeValue = None
    ):
        sizeBits = None
        if size_memory_units is not None:
            sizeBits = size_memory_units * memory_unit_bits

        super().__init__(sizeBits=sizeBits)

        self.__memory_unit_bits = memory_unit_bits

    @BitsMemoryElement.sizeBits.setter
    def sizeBits(self, v: SizeValue):
        """
        Overload the BitMemoryElement sizeBits property setter to check that the assigned bits are an integer
        multiple of the memory unit bits.

        :param v:

        :return:
        """
        if (v % self.__memory_unit_bits) != 0:
            raise RuntimeError(
                "Cannot assign bits a non integer multiple of memory units, {0}".format(
                    v
                )
            )

        BitsMemoryElement.sizeBits.fset(self, v)

    @property
    def size_memory_units(self) -> SizeValue:
        """
        Number of memory units spanned by the element.
        """
        if self.sizeBits is not None:
            assert (self.sizeBits % self.__memory_unit_bits) == 0

            value = SizeValue(int(self.sizeBits / self.__memory_unit_bits))
        else:
            value = self.sizeBits

        return value

    @size_memory_units.setter
    def size_memory_units(self, v: SizeValue):
        self.sizeBits = v * self.__memory_unit_bits

    def __setattr__(self, key, value):
        if key == "size_memory_unitsNoNotify":
            pass

        super().__setattr__(key, value)


AddressValue = typing.NewType("AddressValue", int)


class AddressableMemoryElement(AddressableElementInterface):
    """
    Basic address properties of a memory element. The assumption is that an addressable memory element prefers to
    express size in terms of memory units rather than bits.

    For the purpose of enabling the separation of instances from the element object (say, `Register` and
    `RegisterInstance`) the MemoryElement to use for size related calculations can be supplied in the constructor.

    `AddressableMemoryElement` composites `MemoryElement` so that memory element instances such as `RegisterInstance`
    can refer to an independent object for size.
    """

    __DEFAULT_SIZE_MEMORY_UNITS = 1

    def __init__(
        self,
        memoryConfiguration: MemoryConfiguration,
        start_address: AddressValue = None,
        end_address: AddressValue = None,
        size_memory_units: SizeValue = None,
        sizeObject: typing.Type[BitsMemoryElement] = None,
    ):

        super().__init__()

        self.memoryConfiguration = memoryConfiguration

        if (end_address is not None) and (size_memory_units is not None):
            raise ConfigurationError(
                "Cannot specify both end_address and size_memory_units, {0}, {1}".format(
                    end_address, size_memory_units
                )
            )

        self.__sizeObserver = SizeChangeObserver(self)

        if sizeObject is not None:
            self.__size = sizeObject
        elif size_memory_units is not None:
            sizeBits = self.__calculateSizeBits(size_memory_units)
            self.__size = BitsMemoryElement(sizeBits)
        else:
            sizeBits = self.__calculateSizeBits(
                self.__DEFAULT_SIZE_MEMORY_UNITS
            )
            self.__size = BitsMemoryElement(sizeBits)

        self.__size.addObserver(self.__sizeObserver)

        self.__start_address = start_address
        if start_address is None:
            self.__end_address = None
        else:
            assert start_address is not None

            # Assume the start address is numerical
            # If a sizeObject is specified, assume that it's size is valid.
            if end_address is not None:
                self.__evaluateSizeFromEndAddressChange(end_address)
            elif size_memory_units is not None:
                self.__evaluateEndAddressFromSizeChange(size_memory_units)
            elif sizeObject is None:
                self.__end_address = self.__start_address

    def __evaluateEndAddressFromSizeChange(self, newSizeMemoryUnits: SizeValue):
        """
        Adjust end address assuming the start address is constant.

        :param newSizeMemoryUnits:
        """
        if newSizeMemoryUnits is None:
            self.__end_address = None
        elif self.__start_address is not None:
            self.__end_address = self.__start_address + newSizeMemoryUnits - 1

        self.__updateSizeBits(newSizeMemoryUnits)

    def __updateSizeBits(self, newSizeMemoryUnits: SizeValue):
        if newSizeMemoryUnits is not None:
            self.__size.sizeBitsNoNotify = (
                newSizeMemoryUnits * self.memoryConfiguration.memory_unit_bits
            )
        else:
            self.__size.sizeBitsNoNotify = None

    def __evaluateEndAddressFromStartAddressChange(
        self, newAddress: AddressValue
    ):
        """
        Adjust end address assuming the size is constant.

        :param newAddress:
        """
        if newAddress is None:
            self.__end_address = None
        elif self.__size.sizeBits is not None:
            self.__end_address = newAddress + self.size_memory_units - 1

        self.__start_address = newAddress

    def __evaluateStartAddressFromSizeChange(
        self, newSizeMemoryUnits: SizeValue
    ):
        """
        Adjust start address assuming the end address is constant.

        :param newSizeMemoryUnits:
        """
        if newSizeMemoryUnits is None:
            self.__start_address = None
        elif self.__end_address is not None:
            self.__start_address = self.__end_address - newSizeMemoryUnits + 1

        self.__updateSizeBits(newSizeMemoryUnits)

    def __evaluateStartAddressFromEndAddressChange(
        self, newAddress: AddressValue
    ):
        """
        Adjust start address assuming the size is constant.

        :param newAddress:
        """
        if newAddress is None:
            self.__end_address = None
        elif self.__size.sizeBits is not None:
            self.__start_address = newAddress - self.size_memory_units + 1

        self.__end_address = newAddress

    def __evaluateSizeFromStartAddressChange(self, newAddress: AddressValue):
        """
        Adjust size assuming the end address is constant.

        :param newAddress:
        """
        if newAddress is None:
            self.__start_address = None
        elif self.__end_address is not None:
            self.__updateSizeBits(
                SizeValue(self.__end_address - newAddress + 1)
            )

        self.__start_address = newAddress

    def __evaluateSizeFromEndAddressChange(self, newAddress: AddressValue):
        """
        Adjust size assuming the start address is constant.

        :param newAddress:
        """
        if newAddress is None:
            self.__start_address = None
        elif self.__start_address is not None:
            self.__updateSizeBits(newAddress - self.__start_address + 1)

        self.__end_address = newAddress

    @property
    def offset(self):
        """
        Address offset relative to the memory space base address.
        """
        if self.__start_address is None:
            offset = None
        else:
            offset = (
                self.__start_address - self.memoryConfiguration.base_address
            )

        return offset

    def __calculateSizeBits(self, size_memory_units: SizeValue) -> SizeValue:
        sizeBits = None
        if size_memory_units is not None:
            sizeBits = (
                size_memory_units * self.memoryConfiguration.memory_unit_bits
            )

        return sizeBits

    @property
    def size_memory_units(self) -> SizeValue:
        if self.__size.sizeBits is None:
            value = None
        else:
            assert isinstance(self.__size.sizeBits, int)
            assert (
                self.__size.sizeBits % self.memoryConfiguration.memory_unit_bits
            ) == 0

            value = SizeValue(
                int(
                    self.__size.sizeBits
                    / self.memoryConfiguration.memory_unit_bits
                )
            )

        return value

    @size_memory_units.setter
    def size_memory_units(self, value: SizeValue):
        # Assume the start address is fixed and adjust the end address.
        self.__evaluateEndAddressFromSizeChange(value)

    @property
    def start_address(self) -> AddressValue:
        """
        The start address of the element, corresponding to the lowest numerical value of the addresses spanned by the
        element.
        """
        return self.__start_address

    @start_address.setter
    def start_address(self, value: AddressValue):
        # Assume the size is fixed and adjust the end address.
        self.__evaluateEndAddressFromStartAddressChange(value)

    @property
    def end_address(self) -> AddressValue:
        """
        The end address of the element, corresponding to the highest numerical value of the addresses spanned by the
        element.
        """
        return self.__end_address

    @end_address.setter
    def end_address(self, value: AddressValue):
        if self.__start_address is None:
            raise ConfigurationError(
                "Must define start address before attempting to define end address"
            )
        else:
            # Assume the start address is fixed and adjust the size.
            self.__evaluateSizeFromEndAddressChange(value)

    def reviewSizeChange(self):
        if self.__size.sizeBits is not None:
            assert (
                self.__size.sizeBits % self.memoryConfiguration.memory_unit_bits
            ) == 0

        self.__evaluateEndAddressFromSizeChange(self.size_memory_units)
