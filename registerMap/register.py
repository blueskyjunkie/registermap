"""
Definition of Register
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

import registerMap.bitfield as rmb

# This is not used in this file, but should be retained to make BitRange accessible in this namespace
# to reduce imports for the user.
from registerMap.bitRange import BitRange
from registerMap.exceptions import ConfigurationError


class Register :
    def __init__( self, memorySpace ) :
        self.__data = RegisterData( memorySpace )
        self.__memory = memorySpace


    @property
    def alignment( self ) :
        """
        Align a register to a multiple of the memory unit of the register map.

        eg. If memory is addressable in bytes, then alignment could be 1, 2, 4 or more bytes, meaning 8 bit, 16 bit or
        32 bit alignment for the register.

        :return: Multiple of the memory unit.
        :default: 1
        """
        return self.__data[ 'alignment' ]


    @alignment.setter
    def alignment( self, value ) :
        self.__data[ 'alignment' ] = value


    @property
    def bitFields( self ) :
        """
        :return: Bitfields in this register.
        :default: Empty list
        """
        return self.__data[ 'bitFields' ]


    @property
    def data( self ) :
        """
        Access to register data. User may customize with additional parameters.
        """
        return self.__data


    @property
    def description( self ) :
        """
        :return: Register description.
        :default: ''
        """
        return self.__data[ 'description' ]


    @description.setter
    def description( self, value ) :
        self.__data[ 'description' ] = value


    @property
    def mode( self ) :
        """
        :return: Currently assigned register mode.
        :default: 'rw'
        """
        return self.__data[ 'mode' ]


    @property
    def memory( self ) :
        return self.__memory


    @mode.setter
    def mode( self, value ) :
        self.__data[ 'mode' ] = value


    @property
    def name( self ) :
        """
        :return: Currently assigned register name.
        :default: None
        """
        return self.__data[ 'name' ]


    @name.setter
    def name( self, value ) :
        self.__data[ 'name' ] = value


    @property
    def public( self ) :
        """
        If public is False, rename register as 'Reserved' and suppress descriptive data when published.

        :return: Current setting of public parameter.
        :default: True
        """
        return self.__data[ 'public' ]


    @public.setter
    def public( self, value ) :
        self.__data[ 'public' ] = value


    @property
    def summary( self ) :
        """
        :return: Currently assigned register summary.
        :default: ''
        """
        return self.__data[ 'summary' ]


    @summary.setter
    def summary( self, value ) :
        self.__data[ 'summary' ] = value


    def addBitField( self, name, bitRangeList ) :
        """
        :param name: Name of new bit field. Must be unique to the register the field is a member of, except special
        names 'reserved' and 'unassigned'.
        :param bitRange: Range of bits allocated to the new bit field.
        :return:
        """
        bitRange = BitRange( bitRangeList )
        self.__validateBitField( name, bitRange )

        field = rmb.BitField( )

        field.name = name
        field.bitRange = bitRange

        self.bitFields.append( field )


    def __validateBitField( self, name, bitRange ) :
        if self.bitFieldExists( name ) :
            raise ConfigurationError( 'Created bit field names must be unique, ' + name )

        if bitRange.numberBits > self.__memory.memoryUnitBits :
            raise ConfigurationError( 'Requested field size exceeds memory unit, '
                                      + str( bitRange.numberBits )
                                      + ' > '
                                      + str( self.__memory.memoryUnitBits ) )

        if self.__anyOverlap( bitRange ) :
            raise ConfigurationError( 'Cannot have overlapping bit fields' )

        if self.__sizeExceeded( bitRange ) :
            raise ConfigurationError( 'Total field size exceeds memory unit' )


    def __anyOverlap( self, bitRange ) :
        def inClosedInterval( value, interval ) :
            return (value >= min( interval )) and (value <= max( interval ))


        overlap = False
        rangeValue = bitRange.value
        for field in self.__data[ 'bitFields' ] :
            if (inClosedInterval( min( rangeValue ), field.bitRange.value )) \
                    or (inClosedInterval( max( rangeValue ), field.bitRange.value )) :
                overlap = True

        return overlap


    def __sizeExceeded( self, bitRange ) :
        totalSize = bitRange.numberBits
        for field in self.__data[ 'bitFields' ] :
            totalSize += field.bitRange.numberBits

        return totalSize > self.memory.memoryUnitBits


    def bitFieldExists( self, name ) :
        foundBitFields = [ f for f in self.bitFields if f.name == name ]

        return any( foundBitFields )


class RegisterData :
    validModes = [ 'ro', 'rw', 'wo', 'w1c', 'w0c' ]


    def __init__( self, memorySpace ) :
        self.__data = {
            'alignment' : 1,
            'bitFields' : list( ),
            'description' : '',
            'mode' : 'rw',
            'name' : None,
            'public' : True,
            'summary' : ''
        }
        self.__memorySpace = memorySpace
        self.__validationMethods = {
            'alignment' : self.__validateAlignment,
            'bitFields' : self.__validateBitFields,
            'mode' : self.__validateMode,
            'public' : self.__validatePublic,
        }


    def __getitem__( self, item ) :
        return self.__data[ item ]


    def __setitem__( self, key, value ) :
        try :
            self.__validationMethods[ key ]( value )
        except KeyError :
            # key is not in self.__validationMethods so just apply the user specified key without validation
            pass

        self.__data[ key ] = value


    def __validateAlignment( self, value ) :
        if (not isinstance( value, int )) \
                or (value < 1) :
            raise ConfigurationError( 'Alignment must be a positive non-zero integer' )


    def __validateBitFields( self, value ) :
        pass


    def __validateMode( self, value ) :
        if value not in self.validModes :
            raise ConfigurationError(
                'Invalid value, ' + repr( value ) + ' valid value are, ' + repr( self.validModes ) )


    def __validatePublic( self, value ) :
        if not isinstance( value, bool ) :
            raise ConfigurationError( 'Public must be specified as boolean' )
