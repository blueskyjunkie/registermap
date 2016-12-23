"""
Definition of BitRange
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

import registerMap.event as rme

from registerMap.exceptions import ConfigurationError


log = logging.getLogger( __name__ )


class BitRange :
    """
    Manage BitRange concept
    """


    def __init__( self, eventService, value = None ) :
        self.__eventService = eventService
        if value is not None :
            self.__validateValue( value )
        self.__value = value


    @property
    def maxValue( self ) :
        maxValue = pow( 2, self.numberBits ) - 1

        return maxValue


    @staticmethod
    def __calculateNumberBits( value ) :
        return max( value ) - min( value ) + 1


    @property
    def numberBits( self ) :
        if self.__value is None :
            returnValue = 0
        else :
            returnValue = max( self.__value ) - min( self.__value ) + 1
        return returnValue


    @property
    def value( self ) :
        return self.__value


    @value.setter
    def value( self, value ) :
        self.__validateValue( value )
        self.__value = value
        log.debug( 'Notifying of a bit range value change' )
        self.__eventService.notify( rme.ValueChange( self ) )


    def __eq__( self, other ) :
        if other is None :
            isEqual = self.__value is other
        elif isinstance( other, list ) :
            isEqual = self.__value == other
        elif other.__value is None :
            isEqual = self.__value is other.__value
        else :
            isEqual = self.__value == other.__value

        return isEqual


    def __ne__( self, other ) :
        return not (self == other)


    def __validateValue( self, value ) :
        errorMessage = 'Bit range must be a list of two positive integers, ' + repr( value )
        if not isinstance( value, list ) :
            raise ConfigurationError( errorMessage )

        if any( [ not isinstance( x, int ) for x in value ] ) :
            raise ConfigurationError( errorMessage )

        if any( [ True for x in value if x < 0 ] ) :
            raise ConfigurationError( errorMessage )

        if len( value ) != 2 :
            raise ConfigurationError( errorMessage )


    def __hash__( self ) :
        # Python seems to think the BitRange class is not hashable, so explicitly defining __hash__ method and returning
        # the object id fixes that.
        return id( self )
