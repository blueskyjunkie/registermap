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

import registerMap.bitRange as rmbr
import registerMap.event as rme

from registerMap.tests.mockSubscriber import MockSubscriber


class TestBitRange( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.testBitRange = rmbr.BitRange( self.eventService )

        self.eventService.subscribe( self.subscriber.notify, self.testBitRange )


    def testDefaultValue( self ) :
        self.assertEqual( self.testBitRange, None )


    def testConstructedValue( self ) :
        expectedValue = [ 3, 6 ]
        r = rmbr.BitRange( self.eventService,
                           value = expectedValue )
        self.assertEqual( r.value, expectedValue )


    def testBadConstructedValueRaises( self ) :
        expectedValue = '[3, 6]'
        with self.assertRaisesRegex( rmbr.ConfigurationError, '^Bit range must be a list of two positive integers' ) :
            rmbr.BitRange( self.eventService,
                           value = expectedValue )


    def testValueAssignment( self ) :
        expectedValue = [ 0, 8 ]

        self.testBitRange.value = expectedValue

        self.assertTrue( isinstance( self.testBitRange, rmbr.BitRange ) )
        self.assertEqual( self.testBitRange, expectedValue )
        self.assertEqual( self.subscriber.eventValue, self.testBitRange )


    def testMaxValue( self ) :
        expectedValue = 7
        self.testBitRange.value = [ 2, 4 ]
        self.assertEqual( self.testBitRange.maxValue, expectedValue )


    def testNonListRaises( self ) :
        with self.assertRaisesRegex( rmbr.ConfigurationError, '^Bit range must be a list of two positive integers' ) :
            self.testBitRange.value = '5'


    def testListNonIntRaises( self ) :
        with self.assertRaisesRegex( rmbr.ConfigurationError, '^Bit range must be a list of two positive integers' ) :
            self.testBitRange.value = [ 5, '6' ]


    def testNegativeValuesRaises( self ) :
        with self.assertRaisesRegex( rmbr.ConfigurationError, '^Bit range must be a list of two positive integers' ) :
            self.testBitRange.value = [ 5, -7 ]


    def testWrongLengthRaises( self ) :
        with self.assertRaisesRegex( rmbr.ConfigurationError, '^Bit range must be a list of two positive integers' ) :
            self.testBitRange.value = [ 5 ]


class TestNumberBits( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.testBitRange = rmbr.BitRange( self.eventService )


    def testCalculateNumberBits( self ) :
        expectedValue = 5
        self.testBitRange.value = [ 2, 6 ]
        self.assertEqual( self.testBitRange.numberBits, expectedValue )


    def testNumberBitsNoneValueIsZero( self ) :
        self.assertEqual( self.testBitRange.numberBits, 0 )


class TestEqualOperator( unittest.TestCase ) :
    def setUp( self ) :
        self.expectedValue = [ 3, 7 ]
        self.eventService = rme.EventService( )
        self.testBitRange = rmbr.BitRange( self.eventService,
                                           value = self.expectedValue )


    def testList( self ) :
        self.assertTrue( self.testBitRange == self.expectedValue )


    def testNone( self ) :
        self.assertFalse( self.testBitRange == None )


    def testBitRange( self ) :
        self.assertTrue( self.testBitRange == rmbr.BitRange( self.eventService,
                                                             value = self.expectedValue ) )
        self.assertFalse( self.testBitRange == rmbr.BitRange( self.eventService,
                                                              value = [ 0, 4 ] ) )


class TestNotEqualOperator( unittest.TestCase ) :
    def setUp( self ) :
        self.expectedValue = [ 3, 7 ]
        self.eventService = rme.EventService( )
        self.testBitRange = rmbr.BitRange( self.eventService,
                                           value = self.expectedValue )


    def testList( self ) :
        self.assertTrue( self.testBitRange != [ 0, 4 ] )


    def testNone( self ) :
        self.assertTrue( self.testBitRange != None )


    def testBitRange( self ) :
        self.assertFalse( self.testBitRange != rmbr.BitRange( self.eventService,
                                                              value = self.expectedValue ) )
        self.assertTrue( self.testBitRange != rmbr.BitRange( self.eventService,
                                                             value = [ 0, 4 ] ) )


if __name__ == '__main__' :
    unittest.main( )
