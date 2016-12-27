"""
Definition of constraints on register map artifacts.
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

import logging
import math

import registerMap.event as rme

from registerMap.exceptions import ConstraintError


log = logging.getLogger( __name__ )

constraintNames = [
    'fixedAddress',
    'fixedSizeMemoryUnits',
    'alignmentMemoryUnits'
]


class ConstraintTable :
    """
    Express constraints to be applied to RegisterMap, Module, Register or BitField.
    """
    __executionOrder = [ 'fixedAddress',
                         'alignmentMemoryUnits',
                         'fixedSizeMemoryUnits' ]


    def __init__( self, memory, eventService ) :
        self.__address = None
        self.__eventService = eventService
        self.__memory = memory
        self.__size = 0
        self.__applicators = {
            'alignmentMemoryUnits' : self.__applyAddressAlignment,
            'fixedAddress' : self.__applyFixedAddress,
            'fixedSizeMemoryUnits' : self.__applySizeLimit
        }
        self.__constraints = dict( )
        self.__validaters = {
            'alignmentMemoryUnits' : self.__validateAlignment,
            'fixedAddress' : self.__validateFixedAddress,
            'fixedSizeMemoryUnits' : self.__validateFixedSize
        }
        self.__notifiers = {
            'alignmentMemoryUnits' : self.__notifyAddressChange,
            'fixedAddress' : self.__notifyAddressChange,
            'fixedSizeMemoryUnits' : self.__notifySizeChange
        }


    def __delitem__( self, key ) :
        log.debug( 'Deleting constraint, ' + repr( key ) )
        self.__validateGetName( key )
        del self.__constraints[ key ]
        self.__notifiers[ key ]( )


    def __getitem__( self, item ) :
        self.__validateGetName( item )
        return self.__constraints[ item ]


    def __len__( self ) :
        return len( self.__constraints )


    def __setitem__( self, key, value ) :
        log.debug( 'Setting constraint value, ' + repr( key ) + ', ' + repr( value ) )
        self.__validateSetName( key, value )
        self.__constraints[ key ] = value
        self.__applicators[ key ]( self.__constraints[ key ] )
        self.__notifiers[ key ]( )


    def __validateGetName( self, name ) :
        self.__validateName( name )

        if name not in self.__constraints.keys( ) :
            raise ConstraintError( 'Constraint not applied, ' + repr( name ) )


    def __validateSetName( self, name, value ) :
        self.__validateName( name )
        self.__validaters[ name ]( value )


    def __notifyAddressChange( self ) :
        log.debug( 'Notifying on constraint address change' )
        self.__eventService.notify( rme.AddressChange( self ) )


    def __notifySizeChange( self ) :
        log.debug( 'Notifying on constraint size change' )
        self.__eventService.notify( rme.SizeChange( self ) )


    @staticmethod
    def __validateName( name ) :
        if name not in constraintNames :
            raise ConstraintError( 'Not a valid constraint, ' + repr( name ) )


    @property
    def _address( self ) :
        return self.__address


    @_address.setter
    def _address( self, value ) :
        self.__address = value
        self.__applyConstraints( )


    def __applyConstraints( self ) :
        for name, value in self.__constraints.items( ) :
            self.__applicators[ name ]( value )


    @property
    def _size( self ) :
        return self.__size


    @_size.setter
    def _size( self, value ) :
        validatePositive( value, 'Size ' )
        self.__size = value
        self.__applyConstraints( )


    def __validateFixedAddress( self, address ) :
        if 'alignmentMemoryUnits' in self.__constraints.keys( ) :
            alignedValue = calculateAddressAlignment( address, self.__constraints[ 'alignmentMemoryUnits' ] )
            if address != alignedValue :
                raise ConstraintError( 'Fixed address conflicts with existing, fixedValue '
                                       + repr( address )
                                       + ' aligns to '
                                       + repr( alignedValue ) )

        if self.__memory.pageSize is not None :
            pageRegisterNumberMemoryUnits = math.ceil(
                float( self.__memory.addressBits ) / self.__memory.memoryUnitBits )
            addressPageBase = math.floor(
                float( address ) / self.__memory.pageSize ) * self.__memory.pageSize
            normalizedAddress = address % self.__memory.pageSize
            normalizedPageRegisterAddresses = [ (self.__memory.pageSize - x) for x in
                                                range( 1, (pageRegisterNumberMemoryUnits + 1) ) ]
            pageRegisterAddresses = [ (addressPageBase + x) for x in normalizedPageRegisterAddresses ]
            if normalizedAddress in normalizedPageRegisterAddresses :
                raise ConstraintError( 'Cannot fix address to page register, '
                                       + repr( address )
                                       + ' is in '
                                       + repr( pageRegisterAddresses ) )


    def __validateFixedSize( self, value ) :
        pass


    def __validateAlignment( self, alignmentValue ) :
        if 'fixedAddress' in self.__constraints.keys( ) :
            address = self.__constraints[ 'fixedAddress' ]
            alignedValue = calculateAddressAlignment( address, alignmentValue )
            if address != alignedValue :
                raise ConstraintError( 'Alignment conflicts with existing fixed address, fixedValue '
                                       + repr( address )
                                       + ' aligns to '
                                       + repr( alignedValue ) )


    def __applyAddressAlignment( self, alignmentValue ) :
        validatePositiveNonZero( alignmentValue, 'Alignment' )

        currentAddress = self.__address
        newAddress = calculateAddressAlignment( currentAddress, alignmentValue )

        self.__address = newAddress


    def __applyFixedAddress( self, fixedAddress ) :
        validatePositive( fixedAddress, 'Fixed address' )

        self.__address = fixedAddress


    def __applySizeLimit( self, sizeLimit ) :
        validatePositiveNonZero( sizeLimit, 'Size limit' )

        currentSize = self.__size
        if currentSize > sizeLimit :
            raise ConstraintError(
                'Size constraint exceeded, ' + repr( currentSize ) + ' exceeds limit, ' + repr( sizeLimit ) )


def calculateAddressAlignment( currentAddress, alignmentValue ) :
    newAddress = math.ceil( float( currentAddress ) / alignmentValue ) * alignmentValue

    return newAddress


def validatePositive( value, idText ) :
    """
    Test a value for positive integer, raising an exception if false.

    :param value: The value to be tested
    :param idText: Short text identifying the class of value for the exception
    """
    if (not isinstance( value, int )) \
            or (value < 0) :
        raise ConstraintError( idText + ' must be a positive integer' )


def validatePositiveNonZero( value, idText ) :
    """
    Test a value for positive, non-zero integer, raising an exception if false.

    :param value: The value to be tested
    :param idText: Short text identifying the class of value for the exception
    """
    if (not isinstance( value, int )) \
            or (value < 1) :
        raise ConstraintError( idText + ' must be a positive non-zero integer' )
