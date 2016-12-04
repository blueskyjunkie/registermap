"""
Definition of RegisterMap
"""
#
# Copyright 2016 Russell Smiley
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
#

import math

from registerMap.exceptions import ConfigurationError


class RegisterMap :
    def __init__( self ) :
        self.__baseAddress = 0
        self.__memoryAddressBits = 32
        self.__memoryUnitBits = 8
        self.__modules = dict( )
        self.__pageSize = None
        self.__pageRegisterReservedUnits = None

        self.__maximumMemoryAddress = pow( 2, self.__memoryAddressBits )


    @property
    def baseAddress( self ) :
        """
        :return: The address of offset zero in the register map; the first address location.
        :default: 0x0
        """
        return self.__baseAddress


    @baseAddress.setter
    def baseAddress( self, value ) :
        if not isinstance( value, int ) :
            raise ConfigurationError( 'Base address must be specified as integer' )

        if value > self.__maximumMemoryAddress :
            raise ConfigurationError( 'Base address must be less than maximum addressable memory, '
                                      + hex( value ) + ' < ' + hex( self.__maximumMemoryAddress ) )

        self.__baseAddress = value


    @property
    def maximumMemoryAddress( self ) :
        return self.__maximumMemoryAddress


    @property
    def memoryAddressBits( self ) :
        """
        :return: The maximum number of bits for register map addresses.
        :default: 32
        """
        return self.__memoryAddressBits


    @memoryAddressBits.setter
    def memoryAddressBits( self, value ) :
        if not isinstance( value, int ) :
            raise ConfigurationError( 'Memory address bits must be specified as integer' )

        maximumMemoryAddress = pow( 2, value )
        if maximumMemoryAddress < self.__baseAddress :
            raise ConfigurationError( 'Addressable memory must be greater than the base address, '
                                      + hex( maximumMemoryAddress ) + ' < '
                                      + hex( self.__baseAddress ) )

        self.__memoryAddressBits = value
        self.__maximumMemoryAddress = maximumMemoryAddress


    @property
    def memoryUnitBits( self ) :
        """
        :return: The maximum number of bits for a register map location.
        :default: 8
        """
        return self.__memoryUnitBits


    @property
    def modules( self ) :
        return self.__modules


    @property
    def pageSize( self ) :
        """
        By default, paging is disabled and pageSize is None.

        If paging is enabled, then the last N bits of the page are reserved for page addressing, where N is equal to
        memoryAddressBits.

        :return: The maximum number of memory units in a page.
        :default: None
        """
        return self.__pageSize


    @pageSize.setter
    def pageSize( self, newPageSize ) :
        if (newPageSize is not None) and (not isinstance( newPageSize, int )) :
            raise ConfigurationError( 'Page size must be specified as integer' )
        elif newPageSize is None :
            self.__pageSize = None
            self.__pageRegisterReservedUnits = None
        else :
            # Must be an integer
            pageRegisterReservedUnits = math.ceil( float( self.__memoryAddressBits ) / self.__memoryUnitBits )
            if (newPageSize - pageRegisterReservedUnits) < 0 :
                raise ConfigurationError( 'Bad page size, ' + repr( newPageSize ) )

            self.__pageSize = newPageSize
            self.__pageRegisterReservedUnits = pageRegisterReservedUnits
