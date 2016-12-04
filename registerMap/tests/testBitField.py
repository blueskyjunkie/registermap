"""
Test BitField.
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

import unittest

import registerMap.bitfield as rmf


class TestFieldBitRange( unittest.TestCase ) :
    def setUp( self ) :
        self.testField = rmf.BitField( )


    def testDefaultValue( self ) :
        self.assertIsNone( self.testField.bitRange )
        self.assertIsNone( self.testField.data[ 'bitRange' ] )


    def testDirectAssignment( self ) :
        expectedValue = [ 4, 7 ]
        self.assertNotEqual( expectedValue, self.testField.bitRange )

        self.testField.bitRange = expectedValue
        actualValue = self.testField.bitRange

        self.assertEqual( actualValue, expectedValue )


    def testDataAssignment( self ) :
        expectedValue = [ 4, 7 ]
        self.assertNotEqual( expectedValue, self.testField.bitRange )

        self.testField.data[ 'bitRange' ] = expectedValue
        actualValue = self.testField.bitRange

        self.assertEqual( actualValue, expectedValue )


    def testNonListRaises( self ) :
        with self.assertRaisesRegex( rmf.ConfigurationError, '^Bit range must be a list of integers of length two' ) :
            self.testField.data[ 'bitRange' ] = '[2,3]'


    def testWrongLengthRaises( self ) :
        with self.assertRaisesRegex( rmf.ConfigurationError, '^Bit range must be a list of integers of length two' ) :
            self.testField.data[ 'bitRange' ] = [ 4 ]


    def testResetValueLessThanNewBitRangeRaises( self ) :
        self.testField.bitRange = [ 0, 8 ]
        self.testField.resetValue = 10
        with self.assertRaisesRegex( rmf.ConfigurationError, '^Reset value cannot exceed number of bits of field' ) :
            self.testField.data[ 'bitRange' ] = [ 5, 6 ]


class TestFieldPublic( unittest.TestCase ) :
    def setUp( self ) :
        self.testField = rmf.BitField( )


    def testDefaultValue( self ) :
        expectedValue = True
        self.assertEqual( self.testField.public, expectedValue )
        self.assertEqual( self.testField.data[ 'public' ], expectedValue )


    def testDirectAssignment( self ) :
        self.assertTrue( self.testField.public )

        self.testField.public = False

        self.assertFalse( self.testField.public )


    def testDataAssignment( self ) :
        self.assertTrue( self.testField.public )

        self.testField.data[ 'public' ] = False

        self.assertFalse( self.testField.public )


    def testNonBoolRaises( self ) :
        with self.assertRaisesRegex( rmf.ConfigurationError, '^Public must be specified as boolean' ) :
            self.testField.public = 'true'


class TestFieldResetValue( unittest.TestCase ) :
    def setUp( self ) :
        self.testField = rmf.BitField( )


    def testDefaultValue( self ) :
        self.assertEqual( self.testField.resetValue, 0 )
        self.assertEqual( self.testField.data[ 'resetValue' ], 0 )


    def testDirectAssignment( self ) :
        expectedValue = 0xd
        self.testField.bitRange = [ 0, 8 ]
        self.assertNotEqual( expectedValue, self.testField.data[ 'resetValue' ] )

        self.testField.resetValue = expectedValue
        actualValue = self.testField.data[ 'resetValue' ]

        self.assertEqual( actualValue, expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 0xd
        self.testField.bitRange = [ 0, 8 ]
        self.assertNotEqual( expectedValue, self.testField.data[ 'resetValue' ] )

        self.testField.data[ 'resetValue' ] = expectedValue
        actualValue = self.testField.data[ 'resetValue' ]

        self.assertEqual( actualValue, expectedValue )


    def testNonIntRaises( self ) :
        with self.assertRaisesRegex( rmf.ConfigurationError,
                                     '^Reset value must be specified as non-negative integer' ) :
            self.testField.resetValue = '5'


    def testNegativeIntRaises( self ) :
        with self.assertRaisesRegex( rmf.ConfigurationError,
                                     '^Reset value must be specified as non-negative integer' ) :
            self.testField.resetValue = -5


    def testResetValueGreaterThanBitRangeRaises( self ) :
        self.testField.bitRange = [ 5, 6 ]
        with self.assertRaisesRegex( rmf.ConfigurationError,
                                     '^Reset value cannot exceed number of bits of field' ) :
            self.testField.resetValue = 8


    def testResetValueAssignBitRangeUndefinedRaises( self ) :
        self.assertIsNone( self.testField.bitRange )
        with self.assertRaisesRegex( rmf.ConfigurationError, '^Bit range not defined' ) :
            self.testField.resetValue = 8


if __name__ == '__main__' :
    unittest.main( )
