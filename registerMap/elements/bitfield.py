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

import logging

import registerMap.elements.bitRange as rmbr
import registerMap.utility.observer as rmo

# Enable users of bitField module to easily acquire access to BitRange
from registerMap.elements.bitRange import BitRange
from registerMap.exceptions import ConfigurationError


log = logging.getLogger( __name__ )


class BitField :
    """
    Representation of a bit field in a register.
    """


    class SizeChangeObserver( rmo.Observer ) :
        def __init__( self, owner ) :
            self.__owner = owner


        def update( self, observable, arguments ) :
            # Just cascade the size change
            self.__owner.sizeChangeNotifier.notifyObservers( )


    def __init__( self ) :
        """

        :param eventService: The event service used to notify subscribers of a change.
        """
        name = 'unassigned'
        self.sizeChangeNotifier = rmo.Observable( )

        bitRange = rmbr.BitRange( )
        self.__data = {
            'bitRange' : bitRange,
            'description' : '',
            'name' : name,
            'public' : True,
            'resetValue' : 0,
            'summary' : ''
        }
        self.__notifiers = {

        }
        self.__validationMethods = {
            'bitRange' : self.__validateBitRange,
            'public' : self.__validatePublic,
            'resetValue' : self.__validateResetValue
        }

        self.__sizeChangeObserver = BitField.SizeChangeObserver( self )

        log.debug( 'Subscribing to bit range changes, ' + repr( bitRange ) + ', for ' + repr( self ) )
        bitRange.sizeChangeNotifier.addObserver( self.__sizeChangeObserver )


    def __getitem__( self, item ) :
        return self.__data[ item ]


    def __setitem__( self, key, value ) :
        try :
            self.__validationMethods[ key ]( value )
        except KeyError :
            # key is not in self.__validationMethods so just apply the user specified key without validation
            pass

        self.__data[ key ] = value
        if key == 'bitRange':
            log.debug( 'Notifying on bit field value change' )
            self.sizeChangeNotifier.notifyObservers( )


    def __validateBitRange( self, value ) :
        maxValue = value.maxValue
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

        if self.__data[ 'bitRange' ].value is None :
            raise ConfigurationError( 'Bit range not defined' )

        maxValue = self.__data[ 'bitRange' ].maxValue
        if value > maxValue :
            raise ConfigurationError( 'Reset value cannot exceed number of bits of field, '
                                      + repr( maxValue ) + ' maximum, '
                                      + repr( value ) + ' specified' )
