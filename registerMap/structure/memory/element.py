#
# Copyright 2017 Russell Smiley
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

from registerMap.exceptions import ConfigurationError

from .interface import AddressableElementInterface


class Size :
    def __init__( self ) :
        self.value = None


class AddressableMemoryElement( AddressableElementInterface ) :
    """
    Basic address and size properties of a memory element.
    """
    __DEFAULT_SIZE = 1


    def __init__( self, memory,
                  startAddress = None,
                  endAddress = None,
                  sizeMemoryUnits = None ) :
        self.__memory = memory
        self.__startAddress = startAddress
        self.__sizeMemoryUnits = Size()

        if (endAddress is not None) and (sizeMemoryUnits is not None) :
            raise ConfigurationError(
                'Cannot specify both endAddress and sizeMemoryUnits, {0}, {1}'.format(
                    endAddress, sizeMemoryUnits ) )

        if startAddress is None :
            self.__endAddress = None
            self.__sizeMemoryUnits.value = self.__DEFAULT_SIZE
        else :
            # Assume the start address is numerical
            if endAddress is not None :
                self.__endAddress = endAddress
                self.__sizeMemoryUnits.value = self.__endAddress - self.startAddress + 1
            elif sizeMemoryUnits is not None :
                self.__sizeMemoryUnits.value = sizeMemoryUnits
                self.__endAddress = self.startAddress + self.__sizeMemoryUnits.value - 1
            else :
                # both endAddress and sizeMemoryUnits must be None
                self.__endAddress = self.__startAddress
                self.__sizeMemoryUnits.value = self.__DEFAULT_SIZE


    @property
    def offset( self ) :
        """
        Address offset relative to the memory space base address.
        """
        if self.__startAddress is None :
            offset = None
        else :
            offset = self.__startAddress - self.__memory.baseAddress

        return offset


    @property
    def startAddress( self ) :
        """
        The start address of the element, corresponding to the lowest numerical value of the addresses spanned by the element.
        """
        return self.__startAddress


    @startAddress.setter
    def startAddress( self, value ) :
        if value is None :
            self.__endAddress = value
        elif (self.__startAddress is None) and (self.__sizeMemoryUnits.value == 0) :
            # endAddress is implicitly None
            self.__endAddress = value
            self.__sizeMemoryUnits.value = self.__DEFAULT_SIZE
        elif (self.__startAddress is None) \
                and (self.__sizeMemoryUnits.value is not None) \
                and (self.__sizeMemoryUnits.value != 0) :
            # endAddress is implicitly None
            # sizeMemoryUnits is not None
            self.__endAddress = value + self.__sizeMemoryUnits.value - 1
        elif self.__endAddress is not None :
            # endAddress is numeric and be adjusted according to the startAddress change.
            # sizeMemoryUnits is unaffected.
            addressChange = value - self.__startAddress
            self.__endAddress += addressChange
        # else:
        # Since both endAddress and sizeMemoryUnits are None, we can only assign startAddress for use later when
        # endAddress or sizeMemoryUnits are known.
        self.__startAddress = value


    @property
    def endAddress( self ) :
        """
        The end address of the element, corresponding to the highest numerical value of the addresses spanned by the element.
        """
        return self.__endAddress


    @endAddress.setter
    def endAddress( self, value ) :
        if self.__startAddress is None :
            raise ConfigurationError( 'Must define start address before attempting to define end address' )
        else :
            self.__endAddress = value
            self.__sizeMemoryUnits.value = self.__endAddress - self.__startAddress + 1


    @property
    def size( self ) :
        """
        Access the Size object stored in the memory element.
        """
        return self.__sizeMemoryUnits


    @property
    def sizeMemoryUnits( self ) :
        """
        Number of memory units spanned by the element.
        """
        return self.__sizeMemoryUnits.value


    @sizeMemoryUnits.setter
    def sizeMemoryUnits( self, value ) :
        self.__sizeMemoryUnits.value = value
        if (self.__startAddress is not None) \
                and (self.__sizeMemoryUnits.value is not None) :
            self.__endAddress = self.__startAddress + self.__sizeMemoryUnits.value - 1
        elif self.__sizeMemoryUnits.value is None :
            self.__endAddress = None
