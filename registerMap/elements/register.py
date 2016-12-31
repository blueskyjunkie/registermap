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

import registerMap.elements.bitfield as rmf
import registerMap.elements.constraint as rmc
import registerMap.elements.element as rml
import registerMap.utility.observer as rmo

# This is not used in this file, but should be retained to make BitRange accessible in this namespace
# to reduce imports for the user.
from registerMap.elements.bitfield import BitRange, BitField
from registerMap.exceptions import ConfigurationError, ConstraintError


log = logging.getLogger( __name__ )


class Register :
    validModes = [ 'ro', 'rw', 'wo', 'w1c', 'w0c' ]

    __defaultSize = 1


    class SizeChangeObserver( rmo.Observer ) :
        def __init__( self, owner ) :
            self.__owner = owner


        def update( self, observable, arguments ) :
            self.__owner.reviewSizeChange( )


    class AddressChangeObserver( rmo.Observer ) :
        def __init__( self, owner ) :
            self.__owner = owner


        def update( self, observable, arguments ) :
            self.__owner.reviewAddressChange( )


    def __init__( self, memorySpace ) :
        self.addressChangeNotifier = rmo.Observable( )
        self.sizeChangeNotifier = rmo.Observable( )

        self.__addressObserver = Register.AddressChangeObserver( self )
        self.__element = rml.MemoryElement( )
        self.__memory = memorySpace
        self.__previousRegister = None
        self.__sizeObserver = Register.SizeChangeObserver( self )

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

        self.__element.sizeMemoryUnits = 1

        self.__data[ 'constraints' ].addressChangeNotifier.addObserver( self.__addressObserver )
        self.__data[ 'constraints' ].sizeChangeNotifier.addObserver( self.__sizeObserver )


    def __validateBitFields( self, value ) :
        pass


    def __validateMode( self, value ) :
        if value not in self.validModes :
            raise ConfigurationError(
                'Invalid value, ' + repr( value ) + ' valid value are, ' + repr( self.validModes ) )


    def __validatePublic( self, value ) :
        if not isinstance( value, bool ) :
            raise ConfigurationError( 'Public must be specified as boolean' )


    def reviewSizeChange( self ) :
        newSize = self.__calculateSize( )
        if newSize != self.__element.sizeMemoryUnits :
            self.__element.sizeMemoryUnits = newSize
            self.sizeChangeNotifier.notifyObservers( )


    def reviewAddressChange( self ) :
        newStartAddress = self.__calculateStartAddress( )
        if newStartAddress != self.__element.startAddress :
            self.__element.startAddress = newStartAddress
            self.addressChangeNotifier.notifyObservers( )


    @property
    def address( self ) :
        """
        The first memory unit (the smallest numerical address value) used by the register.
        """
        return self.__element.startAddress


    @property
    def endAddress( self ) :
        """
        The last memory unit (the largest numerical address value) used by the register.
        """
        return self.__element.endAddress


    @property
    def memory( self ) :
        return self.__memory


    @property
    def previousRegister( self ) :
        """
        The previous register from which to derive the address of the current register.
        """
        return self.__previousRegister


    @previousRegister.setter
    def previousRegister( self, previousRegister ) :
        self.__previousRegister = previousRegister
        self.__previousRegister.sizeChangeNotifier.addObserver( self.__addressObserver )
        self.__previousRegister.addressChangeNotifier.addObserver( self.__addressObserver )

        # An address or size change in the previous register can affect the address of the current register, but the
        # previous register should have no effect on the size of the current register which is determined by
        # constraints and bit fields.
        self.reviewAddressChange( )


    @property
    def sizeMemoryUnits( self ) :
        """
        The integer number of memory units used by the register.
        """
        return self.__element.sizeMemoryUnits


    def addBitField( self, name, bitRangeList ) :
        """
        :param name: Name of new bit field. Must be unique to the register the field is a member of, except special
        names 'reserved' and 'unassigned'.
        :param bitRange: Range of bits allocated to the new bit field.
        :return:
        """
        log.debug( "Add bit field, " + repr( name ) + ', ' + repr( bitRangeList ) )
        field = rmf.BitField( )

        field[ 'name' ] = name
        field[ 'bitRange' ].value = bitRangeList
        self.__validateBitField( name, field[ 'bitRange' ] )

        self.__data[ 'bitFields' ][ field[ 'name' ] ] = field

        log.debug( 'Subscribing to bit field changes, '
                   + repr( self.__data[ 'bitFields' ][ field[ 'name' ] ] )
                   + ', for '
                   + repr( self ) )
        self.__data[ 'bitFields' ][ field[ 'name' ] ].sizeChangeNotifier.addObserver( self.__sizeObserver )
        log.debug( 'Notifying on field change in register' )
        self.reviewSizeChange( )

        return self.__data[ 'bitFields' ][ field[ 'name' ] ]


    def __calculateStartAddress( self ) :
        if (self.__previousRegister is not None) and (self.__previousRegister.endAddress is not None) :
            initialAddress = self.__previousRegister.endAddress + 1
        else :
            initialAddress = None

        newAddress = self.__data[ 'constraints' ].applyAddressConstraints( initialAddress )
        return newAddress


    def __calculateSize( self ) :
        allBits = [ ]
        for thisField in self.__data[ 'bitFields' ].values( ) :
            if thisField[ 'bitRange' ].value is not None :
                allBits += thisField[ 'bitRange' ].value
        if len( allBits ) == 0 :
            size = self.__defaultSize
        else :
            size = math.ceil( max( allBits ) / self.__memory.memoryUnitBits )

        finalSize = self.__data[ 'constraints' ].applySizeConstraints( size )

        return finalSize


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
        # Assume that any change events in bit fields or constraints will be taken care of using registered observers
        # of the relevant objects.
