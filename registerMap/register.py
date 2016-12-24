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
import logging
import math

import registerMap.bitfield as rmf
import registerMap.constraint as rmc
import registerMap.event as rme

# This is not used in this file, but should be retained to make BitRange accessible in this namespace
# to reduce imports for the user.
from registerMap.bitfield import BitRange, BitField
from registerMap.exceptions import ConfigurationError, ConstraintError


log = logging.getLogger( __name__ )


class Register :
    validModes = [ 'ro', 'rw', 'wo', 'w1c', 'w0c' ]

    __defaultSize = 1


    def __init__( self, memorySpace, eventService ) :
        self.__eventService = eventService
        self.__memory = memorySpace

        self.__data = {
            'bitFields' : collections.OrderedDict( ),
            'constraints' : rmc.ConstraintTable( self.__memory, self.__eventService ),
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

        self.__data[ 'constraints' ]._size = self.__defaultSize

        self.__eventService.subscribe( self.__reviewConstraintChange, self.__data[ 'constraints' ] )


    def __validateBitFields( self, value ) :
        pass


    def __validateMode( self, value ) :
        if value not in self.validModes :
            raise ConfigurationError(
                'Invalid value, ' + repr( value ) + ' valid value are, ' + repr( self.validModes ) )


    def __validatePublic( self, value ) :
        if not isinstance( value, bool ) :
            raise ConfigurationError( 'Public must be specified as boolean' )


    def __reviewConstraintChange( self, event ) :
        newSize = self.__calculateSize( )
        sizeLimitExceeded = False
        try :
            sizeLimit = self.__data[ 'constraints' ][ 'fixedSizeMemoryUnits' ]
            if newSize > sizeLimit :
                sizeLimitExceeded = True
        except ConstraintError as e :
            pass
        if sizeLimitExceeded :
            raise ConstraintError( 'Size constraint exceeded' )
        self.__data[ 'constraints' ]._size = newSize
        self.__eventService.notify( rme.ValueChange( self ) )


    @property
    def address( self ) :
        return self.__data[ 'constraints' ]._address


    @property
    def memory( self ) :
        return self.__memory


    @property
    def sizeMemoryUnits( self ) :
        return self.__data[ 'constraints' ]._size


    def addBitField( self, name, bitRangeList ) :
        """
        :param name: Name of new bit field. Must be unique to the register the field is a member of, except special
        names 'reserved' and 'unassigned'.
        :param bitRange: Range of bits allocated to the new bit field.
        :return:
        """
        log.debug( "Add bit field, " + repr( name ) + ', ' + repr( bitRangeList ) )
        field = rmf.BitField( self.__eventService )

        field[ 'name' ] = name
        field[ 'bitRange' ].value = bitRangeList
        self.__validateBitField( name, field[ 'bitRange' ] )

        self.__data[ 'bitFields' ][ field[ 'name' ] ] = field

        newSize = self.__calculateSize( )
        self.__data[ 'constraints' ]._size = newSize
        log.debug( 'Subscribing to bit field changes, '
                   + repr( self.__data[ 'bitFields' ][ field[ 'name' ] ] )
                   + ', for '
                   + repr( self ) )
        self.__eventService.subscribe( self.__reviewConstraintChange, self.__data[ 'bitFields' ][ field[ 'name' ] ] )
        log.debug( 'Notifying on field chanage in register' )
        self.__eventService.notify( rme.ValueChange( self ) )

        return self.__data[ 'bitFields' ][ field[ 'name' ] ]


    def __calculateSize( self ) :
        allBits = [ ]
        for thisField in self.__data[ 'bitFields' ].values( ) :
            if thisField[ 'bitRange' ].value is not None :
                allBits += thisField[ 'bitRange' ].value
        if len( allBits ) == 0 :
            size = self.__defaultSize
        else :
            size = math.ceil( max( allBits ) / self.__memory.memoryUnitBits )

        return size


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
            if (rangeValue is not None) \
                    and ((inClosedInterval( min( rangeValue ), field[ 'bitRange' ].value ))
                         or (inClosedInterval( max( rangeValue ), field[ 'bitRange' ].value ))) :
                overlap = True

        return overlap


    def bitFieldExists( self, name ) :
        bitFieldInData = name in self.__data[ 'bitFields' ]

        return bitFieldInData


    def __getitem__( self, item ) :
        return self.__data[ item ]


    def __setitem__( self, key, value ) :
        try :
            self.__validationMethods[ key ]( value )
        except KeyError :
            # key is not in self.__validationMethods so just apply the user specified key without validation
            pass

        self.__data[ key ] = value
        self.__eventService.notify( rme.ValueChange( self ) )
