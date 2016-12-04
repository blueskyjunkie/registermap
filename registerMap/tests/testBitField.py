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


class TestFieldDescription( unittest.TestCase ) :
    def setUp( self ) :
        self.testField = rmf.BitField( )


    def testDefaultValue( self ) :
        expectedValue = ''
        self.assertEqual( self.testField.description, expectedValue )
        self.assertEqual( self.testField.data[ 'description' ], expectedValue )


    def testDirectAssignment( self ) :
        expectedValue = 'some description'
        self.assertNotEqual( expectedValue, self.testField.description )

        self.testField.description = expectedValue

        self.assertEqual( self.testField.description, expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'some description'
        self.assertNotEqual( expectedValue, self.testField.description )

        self.testField.data[ 'description' ] = expectedValue

        self.assertEqual( self.testField.description, expectedValue )


class TestFieldName( unittest.TestCase ) :
    def setUp( self ) :
        self.testField = rmf.BitField( )


    def testDefaultValue( self ) :
        expectedValue = 'unassigned'
        self.assertEqual( self.testField.name, expectedValue )
        self.assertEqual( self.testField.data[ 'name' ], expectedValue )


    def testDirectAssignment( self ) :
        expectedValue = 'new name'
        self.assertNotEqual( expectedValue, self.testField.name )

        self.testField.name = expectedValue

        self.assertEqual( self.testField.name, expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'new name'
        self.assertNotEqual( expectedValue, self.testField.name )

        self.testField.data[ 'name' ] = expectedValue

        self.assertEqual( self.testField.name, expectedValue )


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


class TestFieldSummary( unittest.TestCase ) :
    def setUp( self ) :
        self.testField = rmf.BitField( )


    def testDefaultValue( self ) :
        expectedValue = ''
        self.assertEqual( self.testField.summary, expectedValue )
        self.assertEqual( self.testField.data[ 'summary' ], expectedValue )


    def testDirectAssignment( self ) :
        expectedValue = 'does something'
        self.assertNotEqual( expectedValue, self.testField.summary )

        self.testField.summary = expectedValue

        self.assertEqual( self.testField.summary, expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'does something'
        self.assertNotEqual( expectedValue, self.testField.summary )

        self.testField.data[ 'summary' ] = expectedValue

        self.assertEqual( self.testField.summary, expectedValue )


if __name__ == '__main__' :
    unittest.main( )
