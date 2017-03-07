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

import abc
import logging
import math

from registerMap.exceptions import ConstraintError, ParseError


log = logging.getLogger( __name__ )


class AbstractConstraint( metaclass = abc.ABCMeta ) :
    @abc.abstractmethod
    def calculate( self, value ) :
        pass


    @abc.abstractmethod
    def validate( self, value ) :
        pass


class AlignmentMemoryUnits( AbstractConstraint ) :
    name = 'alignmentMemoryUnits'


    def __init__( self ) :
        super( ).__init__( )

        self.alignmentConstraint = None


    def calculate( self, value ) :
        self.validate( value )

        modifiedValue = int( math.ceil( float( value ) / self.alignmentConstraint ) * self.alignmentConstraint )
        return modifiedValue


    def validate( self, value ) :
        assert isinstance( self.alignmentConstraint, int )
        assert isinstance( value, int )

        validatePositiveNonZero( value, 'Alignment' )


class FixedAddress( AbstractConstraint ) :
    name = 'fixedAddress'


    def __init__( self, memorySpace ) :
        super( ).__init__( )

        self.addressConstraint = None

        self.__memory = memorySpace


    def calculate( self, value ) :
        self.validate( value )

        modifiedValue = self.addressConstraint
        return modifiedValue


    def validate( self, value ) :
        assert isinstance( self.addressConstraint, int )
        assert isinstance( value, int )

        if self.__memory.pageSize is not None :
            if self.__memory.isPageRegister( self.addressConstraint ) :
                raise ConstraintError( 'Cannot constrain address to page register' )

        validatePositive( value, 'Fixed address' )


class FixedSizeMemoryUnits( AbstractConstraint ) :
    name = 'fixedSizeMemoryUnits'


    def __init__( self ) :
        super( ).__init__( )

        self.sizeConstraint = None


    def calculate( self, value ) :
        self.validate( value )

        modifiedValue = self.sizeConstraint
        return modifiedValue


    def validate( self, value ) :
        assert isinstance( self.sizeConstraint, int )
        assert isinstance( value, int )

        validatePositiveNonZero( self.sizeConstraint, 'Fixed size constraint' )
        validatePositiveNonZero( value, 'Fixed size' )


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
