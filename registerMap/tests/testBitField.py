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
import registerMap.bitRange as rmbr


class TestFieldBitRange( unittest.TestCase ) :
    def setUp( self ) :
        self.testField = rmf.BitField( )


    def testDefaultValue( self ) :
        self.assertIsNone( self.testField.data[ 'bitRange' ].value )


    def testDataAssignment( self ) :
        expectedValue = rmbr.BitRange( [ 4, 7 ] )
        self.assertNotEqual( expectedValue, self.testField.data[ 'bitRange' ] )

        self.testField.data[ 'bitRange' ] = expectedValue
        actualValue = self.testField.data[ 'bitRange' ]

        self.assertEqual( actualValue, expectedValue )


class TestFieldDescription( unittest.TestCase ) :
    def setUp( self ) :
        self.testField = rmf.BitField( )


    def testDefaultValue( self ) :
        expectedValue = ''
        self.assertEqual( self.testField.data[ 'description' ], expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'some description'
        self.assertNotEqual( expectedValue, self.testField.data[ 'description' ] )

        self.testField.data[ 'description' ] = expectedValue

        self.assertEqual( self.testField.data[ 'description' ], expectedValue )


class TestFieldName( unittest.TestCase ) :
    def setUp( self ) :
        self.testField = rmf.BitField( )


    def testDefaultValue( self ) :
        expectedValue = 'unassigned'
        self.assertEqual( self.testField.data[ 'name' ], expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'new name'
        self.assertNotEqual( expectedValue, self.testField.data[ 'name' ] )

        self.testField.data[ 'name' ] = expectedValue

        self.assertEqual( self.testField.data[ 'name' ], expectedValue )


class TestFieldPublic( unittest.TestCase ) :
    def setUp( self ) :
        self.testField = rmf.BitField( )


    def testDefaultValue( self ) :
        expectedValue = True
        self.assertEqual( self.testField.data[ 'public' ], expectedValue )


    def testDataAssignment( self ) :
        self.assertTrue( self.testField.data[ 'public' ] )

        self.testField.data[ 'public' ] = False

        self.assertFalse( self.testField.data[ 'public' ] )


    def testNonBoolRaises( self ) :
        with self.assertRaisesRegex( rmf.ConfigurationError, '^Public must be specified as boolean' ) :
            self.testField.data[ 'public' ] = 'true'


class TestFieldResetValue( unittest.TestCase ) :
    def setUp( self ) :
        self.testField = rmf.BitField( )


    def testDefaultValue( self ) :
        self.assertEqual( self.testField.data[ 'resetValue' ], 0 )


    def testDataAssignment( self ) :
        expectedValue = 0xd
        self.testField.data[ 'bitRange' ] = rmbr.BitRange( [ 0, 8 ] )
        self.assertNotEqual( expectedValue, self.testField.data[ 'resetValue' ] )

        self.testField.data[ 'resetValue' ] = expectedValue
        actualValue = self.testField.data[ 'resetValue' ]

        self.assertEqual( actualValue, expectedValue )


    def testNonIntRaises( self ) :
        with self.assertRaisesRegex( rmf.ConfigurationError,
                                     '^Reset value must be specified as non-negative integer' ) :
            self.testField.data[ 'resetValue' ] = '5'


    def testNegativeIntRaises( self ) :
        with self.assertRaisesRegex( rmf.ConfigurationError,
                                     '^Reset value must be specified as non-negative integer' ) :
            self.testField.data[ 'resetValue' ] = -5


    def testResetValueGreaterThanBitRangeRaises( self ) :
        self.testField.data[ 'bitRange' ] = rmbr.BitRange( [ 5, 6 ] )
        with self.assertRaisesRegex( rmf.ConfigurationError,
                                     '^Reset value cannot exceed number of bits of field' ) :
            self.testField.data[ 'resetValue' ] = 8


    def testResetValueAssignBitRangeUndefinedRaises( self ) :
        self.assertEqual( self.testField.data[ 'bitRange' ], None )
        with self.assertRaisesRegex( rmf.ConfigurationError, '^Bit range not defined' ) :
            self.testField.data[ 'resetValue' ] = 8


class TestFieldSummary( unittest.TestCase ) :
    def setUp( self ) :
        self.testField = rmf.BitField( )


    def testDefaultValue( self ) :
        expectedValue = ''
        self.assertEqual( self.testField.data[ 'summary' ], expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'does something'
        self.assertNotEqual( expectedValue, self.testField.data[ 'summary' ] )

        self.testField.data[ 'summary' ] = expectedValue

        self.assertEqual( self.testField.data[ 'summary' ], expectedValue )


if __name__ == '__main__' :
    unittest.main( )
