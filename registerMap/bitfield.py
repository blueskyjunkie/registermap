"""
Definition of register field.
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

from registerMap.exceptions import ConfigurationError


class BitFieldData :
    def __init__( self ) :
        name = 'unassigned'
        self.__data = {
            'bitRange' : None,
            'description' : '',
            'name' : name,
            'public' : True,
            'resetValue' : 0,
            'summary' : ''
        }
        self.__validationMethods = {
            'bitRange' : self.__validateBitRange,
            'public' : self.__validatePublic,
            'resetValue' : self.__validateResetValue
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

    @classmethod
    def __calculateMaxValue( cls, value ) :
        numberBits = cls.__calculateNumberBits( value )
        maxValue = pow( 2, numberBits ) - 1

        return maxValue

    @classmethod
    def __calculateNumberBits( cls, value ) :
        return max( value ) - min( value ) + 1


    def __validateBitRange( self, value ) :
        if (not isinstance( value, list )) \
                or (len( value ) != 2) \
                or not all( [ isinstance( v, int ) for v in value ] ) \
                or any( [ True for v in value if v < 0 ] ) :
            raise ConfigurationError( 'Bit range must be a list of positive integers of length two' )

        maxValue = self.__calculateMaxValue( value )
        if self.__data[ 'resetValue' ] > maxValue :
            raise ConfigurationError( 'Reset value cannot exceed number of bits of field, '
                                      + repr( maxValue ) + ' specified maximum, '
                                      + repr( self.__data[ 'resetValue' ] ) + ' current reset value' )


    def __validatePublic( self, value ) :
        if not isinstance( value, bool ) :
            raise ConfigurationError( 'Public must be specified as boolean' )


    def __validateResetValue( self, value ) :
        if not isinstance( value, int ) or (value < 0) :
            raise ConfigurationError( 'Reset value must be specified as non-negative integer' )

        if self.__data[ 'bitRange' ] is None :
            raise ConfigurationError( 'Bit range not defined' )

        maxValue = self.__calculateMaxValue( self.__data[ 'bitRange' ] )
        if value > maxValue :
            raise ConfigurationError( 'Reset value cannot exceed number of bits of field, '
                                      + repr( maxValue ) + ' maximum, '
                                      + repr( value ) + ' specified' )


class BitField :
    def __init__( self ) :
        self.__data = BitFieldData( )


    @property
    def bitRange( self ) :
        """
        :return: Range of bit indices over which field applies (a closed interval).
        :default: None
        """
        return self.__data[ 'bitRange' ]


    @bitRange.setter
    def bitRange( self, value ) :
        self.__data[ 'bitRange' ] = value


    @property
    def data( self ) :
        """
        Access to field data. User may customize with additional data.
        """
        return self.__data


    @property
    def description( self ) :
        """
        :return: More comprehensive description of field functionality (compared to summary).
        :default: Empty string
        """
        return self.__data[ 'description' ]


    @description.setter
    def description( self, value ) :
        self.__data[ 'description' ] = value


    @property
    def name( self ) :
        """
        :return: Bit field name.
        :default: 'unassigned'
        """
        return self.__data[ 'name' ]


    @name.setter
    def name( self, value ) :
        self.__data[ 'name' ] = value


    @property
    def public( self ) :
        """
        If public is False, rename bit field as 'Reserved' and suppress descriptive data when published.

        :return: Current setting of public parameter.
        :default: True
        """
        return self.__data[ 'public' ]


    @public.setter
    def public( self, value ) :
        self.__data[ 'public' ] = value


    @property
    def resetValue( self ) :
        """
        :return: Reset value of field as unsigned integer.
        :default: 0x0
        """
        return self.__data[ 'resetValue' ]


    @resetValue.setter
    def resetValue( self, value ) :
        self.__data[ 'resetValue' ] = value


    @property
    def summary( self ) :
        """

        :return: Summary of field functionality.
        :default: Empty string
        """
        return self.__data[ 'summary' ]


    @summary.setter
    def summary( self, value ) :
        self.__data[ 'summary' ] = value
