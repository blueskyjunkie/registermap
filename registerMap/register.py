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

import collections
import math

import registerMap.bitfield as rmb
import registerMap.constraint as rmc

# This is not used in this file, but should be retained to make BitRange accessible in this namespace
# to reduce imports for the user.
from registerMap.bitRange import BitRange
from registerMap.exceptions import ConfigurationError, ConstraintError


class Register :
    def __init__( self, memorySpace ) :
        self.__data = RegisterData( memorySpace )
        self.__memory = memorySpace


    @property
    def address( self ) :
        return self.__data[ 'constraints' ]._address


    @property
    def data( self ) :
        """
        Access to register data. User may customize with additional parameters.
        """
        return self.__data


    @property
    def memory( self ) :
        return self.__memory


    @property
    def size( self ) :
        return self.__data[ 'constraints' ]._size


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

        field.data[ 'name' ] = name
        field.data[ 'bitRange' ] = bitRange

        self.__data[ 'bitFields' ][ field.data[ 'name' ] ] = field

        newSize = self.__calculateSize( )
        self.__data[ 'constraints' ]._size = newSize


    def __calculateSize( self ) :
        totalBits = 0
        for thisField in self.__data[ 'bitFields' ].values( ) :
            totalBits += thisField.data[ 'bitRange' ].numberBits

        return math.ceil( totalBits / self.__memory.memoryUnitBits )


    def __validateBitField( self, name, bitRange ) :
        if self.bitFieldExists( name ) :
            raise ConfigurationError( 'Created bit field names must be unique, ' + name )

        if self.__anyOverlap( bitRange ) :
            raise ConfigurationError( 'Cannot have overlapping bit fields' )


    def __anyOverlap( self, bitRange ) :
        def inClosedInterval( value, interval ) :
            return (value >= min( interval )) and (value <= max( interval ))


        overlap = False
        rangeValue = bitRange.value
        for field in self.__data[ 'bitFields' ].values( ) :
            if (inClosedInterval( min( rangeValue ), field.data[ 'bitRange' ].value )) \
                    or (inClosedInterval( max( rangeValue ), field.data[ 'bitRange' ].value )) :
                overlap = True

        return overlap


    def bitFieldExists( self, name ) :
        bitFieldInData = name in self.__data[ 'bitFields' ]

        return bitFieldInData


class RegisterData :
    validModes = [ 'ro', 'rw', 'wo', 'w1c', 'w0c' ]


    def __init__( self, memorySpace ) :
        self.__memory = memorySpace

        self.__data = {
            'bitFields' : collections.OrderedDict( ),
            'constraints' : rmc.ConstraintTable( self.__memory ),
            'description' : '',
            'mode' : 'rw',
            'name' : None,
            'public' : True,
            'summary' : ''
        }
        self.__validationMethods = {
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


    def __validateBitFields( self, value ) :
        pass


    def __validateMode( self, value ) :
        if value not in self.validModes :
            raise ConfigurationError(
                'Invalid value, ' + repr( value ) + ' valid value are, ' + repr( self.validModes ) )


    def __validatePublic( self, value ) :
        if not isinstance( value, bool ) :
            raise ConfigurationError( 'Public must be specified as boolean' )
