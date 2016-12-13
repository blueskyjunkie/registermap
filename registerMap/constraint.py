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

import math


constraintNames = [
    'fixedAddress',
    'fixedSizeMemoryUnits',
    'alignmentMemoryUnits'
]


class ConstraintError( Exception ) :
    pass


class ConstraintTable :
    """
    Express constraints to be applied to RegisterMap, Module, Register or BitField.
    """


    def __init__( self ) :
        self.__data = dict( )
        self.__applicators = {
            'alignmentMemoryUnits' : applyAddressAlignment,
            'fixedAddress' : applyFixedAddress,
            'fixedSizeMemoryUnits' : applySizeLimit
        }


    def apply( self, item ) :
        """
        Apply constraints to an item.

        :param item: The item must be one of RegisterMap, Module, Register or BitField.
        """
        for key, value in self.__data.items( ) :
            self.__applicators[ key ]( item, value )


    def __delitem__( self, key ) :
        self.__validateGetName( key )
        del self.__data[ key ]


    def __getitem__( self, item ) :
        self.__validateGetName( item )
        return self.__data[ item ]


    def __len__( self ) :
        return len( self.__data )


    def __setitem__( self, key, value ) :
        self.__validateSetName( key )
        self.__data[ key ] = value


    def __validateGetName( self, name ) :
        self.__validateName( name )

        if name not in self.__data.keys( ) :
            raise ConstraintError( 'Constraint not applied, ' + repr( name ) )


    def __validateSetName( self, name ) :
        self.__validateName( name )


    @staticmethod
    def __validateName( name ) :
        if name not in constraintNames :
            raise ConstraintError( 'Not a valid constraint, ' + repr( name ) )


def applyAddressAlignment( item, alignmentValue ) :
    validatePositiveNonZero( alignmentValue, 'Alignment' )

    newAddress = math.ceil( float( item.data[ '_address' ] ) / alignmentValue ) * alignmentValue
    item.data[ '_address' ] = newAddress


def applyFixedAddress( item, fixedAddress ) :
    validatePositive( fixedAddress, 'Fixed address' )

    if '_address' not in item.data.keys( ) :
        raise ConstraintError( 'Missing address parameter' )

    item.data[ '_address' ] = fixedAddress


def applySizeLimit( item, sizeLimit ) :
    validatePositiveNonZero( sizeLimit, 'Size limit' )

    currentSize = item.data[ '_size' ]
    if currentSize > sizeLimit :
        raise ConstraintError(
            'Size constraint exceeded, ' + repr( currentSize ) + ' exceeds limit, ' + repr( sizeLimit ) )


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
