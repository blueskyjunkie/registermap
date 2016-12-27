"""
Definition of events for register map and its elements.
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


log = logging.getLogger( __name__ )


class EventService :
    def __init__( self ) :
        self.__subscriptions = dict( )


    def notify( self, event ) :
        log.debug( 'Notifying of event, ' + repr( self ) + ', for ' + repr( event.notifier ) )
        if event.notifier in self.__subscriptions :
            for subscriber in self.__subscriptions[ event.notifier ] :
                subscriber( event )
        else :
            log.debug( 'Notifier not found in subscriptions. No notifications sent. ' + repr( event.notifier ) )


    def subscribe( self, subscriber, notifier ) :
        log.debug( 'Subscribing to events, ' + repr( self ) + ', from ' + repr( notifier ) )
        if notifier in self.__subscriptions.keys( ) :
            self.__subscriptions[ notifier ].append( subscriber )
            log.debug( 'Changed subscription, ' + repr( self.__subscriptions ) )
        else :
            self.__subscriptions[ notifier ] = list( )
            self.__subscriptions[ notifier ].append( subscriber )
            log.debug( 'New subscription, ' + repr( self.__subscriptions ) )


class Event :
    """
    Abstract class of an event in the register map.
    """


    @abc.abstractproperty
    def notifier( self ) :
        """
        Get the object that is notifying that an event occurred to it.

        :return: The notifying object.
        """
        pass


class SizeChange( Event ) :
    """
    A size change event.

    Typically used by BitField, Register and Module to notify their respective owners that their size has changed and
    review of respective sizes may be necessary.
    """


    def __init__( self, notifier ) :
        self.__notifier = notifier


    @property
    def notifier( self ) :
        return self.__notifier


class AddressChange( Event ) :
    """
    An address change event.

    Typically used by BitField, Register and Module to notify their respective owners that their address has changed and
    review of respective addresses and sizes may be necessary.
    """


    def __init__( self, notifier ) :
        self.__notifier = notifier


    @property
    def notifier( self ) :
        return self.__notifier
