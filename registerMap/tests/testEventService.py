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

import unittest

import registerMap.event as rme


class TestEventService( unittest.TestCase ) :
    class MockSubscriber :
        def __init__( self ) :
            self.notified = False


        def update( self, event ) :
            self.notified = True


    class MockNotifier :
        def __init__( self ) :
            pass


    def setUp( self ) :
        self.testService = rme.EventService( )


    def testAddSubscriber( self ) :
        notifier = TestEventService.MockNotifier( )
        subscriber = TestEventService.MockSubscriber( )
        self.assertFalse( subscriber.notified )

        self.testService.subscribe( subscriber.update, notifier )

        self.testService.notify( rme.ValueChange( notifier ) )

        self.assertTrue( subscriber.notified )


    def testAddTwoSubscribers( self ) :
        notifier = TestEventService.MockNotifier( )
        subscriber1 = TestEventService.MockSubscriber( )
        subscriber2 = TestEventService.MockSubscriber( )

        self.assertFalse( subscriber1.notified )
        self.assertFalse( subscriber2.notified )

        self.testService.subscribe( subscriber1.update, notifier )
        self.testService.subscribe( subscriber2.update, notifier )

        self.testService.notify( rme.ValueChange( notifier ) )

        self.assertTrue( subscriber1.notified )
        self.assertTrue( subscriber2.notified )


    def testAddTwoNotifiers( self ) :
        subscriber1 = TestEventService.MockSubscriber( )
        subscriber2 = TestEventService.MockSubscriber( )

        self.assertFalse( subscriber1.notified )
        self.assertFalse( subscriber2.notified )

        notifier1 = TestEventService.MockNotifier( )
        notifier2 = TestEventService.MockNotifier( )

        self.testService.subscribe( subscriber1.update, notifier1 )
        self.testService.subscribe( subscriber2.update, notifier2 )

        self.testService.notify( rme.ValueChange( notifier1 ) )

        self.assertTrue( subscriber1.notified )
        self.assertFalse( subscriber2.notified )

        self.testService.notify( rme.ValueChange( notifier2 ) )

        self.assertTrue( subscriber1.notified )
        self.assertTrue( subscriber2.notified )

    def testNotifyNotAddedNotifierDoesNothing(self):
        notifier = TestEventService.MockNotifier( )
        subscriber = TestEventService.MockSubscriber( )
        self.assertFalse( subscriber.notified )

        self.testService.notify( rme.ValueChange( notifier ) )

        self.assertFalse( subscriber.notified )


if __name__ == '__main__' :
    unittest.main( )
