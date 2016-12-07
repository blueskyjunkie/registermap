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


class TestBitRange( unittest.TestCase ) :
    def setUp( self ) :
        self.testBitRange = rmbr.BitRange( )


    def testDefaultValue( self ) :
        self.assertEqual( self.testBitRange, None )


    def testConstructedValue( self ) :
        expectedValue = [ 3, 6 ]
        r = rmbr.BitRange( expectedValue )
        self.assertEqual( r.value, expectedValue )


    def testBadConstructedValueRaises( self ) :
        expectedValue = '[3, 6]'
        with self.assertRaisesRegex( rmbr.ConfigurationError, '^Bit range must be a list of two positive integers' ) :
            rmbr.BitRange( expectedValue )


    def testValueAssignment( self ) :
        expectedValue = [ 0, 8 ]

        self.testBitRange.value = expectedValue

        self.assertTrue( isinstance( self.testBitRange, rmbr.BitRange ) )
        self.assertEqual( self.testBitRange, expectedValue )


    def testCalculateNumberBits( self ) :
        expectedValue = 5
        self.testBitRange.value = [ 2, 6 ]
        self.assertEqual( self.testBitRange.numberBits, expectedValue )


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


if __name__ == '__main__' :
    unittest.main( )
