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


class BitfieldParameter( object ) :
    def __init__( self, value = None ) :
        self.validate( value )
        self.__value = value


    @property
    def value( self ) :
        return self.__value


    @value.setter
    def value( self, v ) :
        self.validate( v )
        self.__value = v


class BooleanParameter( BitfieldParameter ) :
    def __init__( self, value = True ) :
        super().__init__( value )


    @staticmethod
    def validate( value ) :
        if not isinstance( value, bool ) :
            raise ConfigurationError( 'Must be specified as boolean' )


class IntParameter( BitfieldParameter ) :
    def __init__( self, value = 0 ) :
        super().__init__( value )


    @staticmethod
    def validate( value ) :
        if not isinstance( value, int ) :
            raise ConfigurationError( 'Must be an int, not {0}'.format( value ) )


class PositiveIntParameter( BitfieldParameter ) :
    def __init__( self, value = 0 ) :
        super().__init__( value )


    @staticmethod
    def validate( value ) :
        IntParameter.validate( value )

        if value < 0 :
            raise ConfigurationError( 'Must be a positive int, not {0}'.format( value ) )


class StringParameter( BitfieldParameter ) :
    def __init__( self, value = True ) :
        super().__init__( value )


    @staticmethod
    def validate( value ) :
        if not isinstance( value, str ) :
            raise ConfigurationError( 'Must be a string, not {0}'.format( type( value ) ) )
