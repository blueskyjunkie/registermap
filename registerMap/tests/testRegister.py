"""
Unit tests for Register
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

import registerMap.bitfield as rmb
import registerMap.memory as rmm
import registerMap.register as rmr


class TestRegisterAlignment( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testDefaultValue( self ) :
        expectedValue = 1
        self.assertEqual( self.testRegister.alignment, expectedValue )
        self.assertEqual( self.testRegister.data[ 'alignment' ], expectedValue )


    def testDirectAssignment( self ) :
        expectedValue = 4
        self.assertNotEqual( expectedValue, self.testRegister.alignment )

        self.testRegister.alignment = expectedValue

        self.assertEqual( self.testRegister.alignment, expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 4
        self.assertNotEqual( expectedValue, self.testRegister.alignment )

        self.testRegister.data[ 'alignment' ] = expectedValue

        self.assertEqual( self.testRegister.alignment, expectedValue )


    def testNonIntRaises( self ) :
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Alignment must be a positive non-zero integer' ) :
            self.testRegister.data[ 'alignment' ] = '5'


    def testNegativeIntegerRaises( self ) :
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Alignment must be a positive non-zero integer' ) :
            self.testRegister.data[ 'alignment' ] = -5


class TestRegisterBitFields( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testDefaultValue( self ) :
        self.assertEqual( self.testRegister.bitFields, [ ] )
        self.assertEqual( self.testRegister.data[ 'bitFields' ], [ ] )


    def testAddBitField( self ) :
        expectedName = 'bitFieldName'
        expectedBitRange = [ 0, 4 ]
        self.assertEqual( len( self.testRegister.bitFields ), 0 )

        self.testRegister.addBitField( expectedName, expectedBitRange )

        self.assertEqual( len( self.testRegister.bitFields ), 1 )
        self.assertEqual( self.testRegister.bitFields[ 0 ].name, expectedName )
        self.assertEqual( self.testRegister.bitFields[ 0 ].bitRange, expectedBitRange )


    def testMultipleBitFields( self ) :
        self.assertEqual( self.testRegister.memory.memoryUnitBits, 8 )

        expectedFieldParameters = [ ('field1', [ 0, 2 ]),
                                    ('field2', [ 3, 6 ]),
                                    ('field3', [ 7, 7 ]) ]

        for parameter in expectedFieldParameters :
            self.testRegister.addBitField( parameter[ 0 ], parameter[ 1 ] )

        self.assertEqual( len( self.testRegister.bitFields ), len( expectedFieldParameters ) )

        for index in range( 0, len( expectedFieldParameters ) ) :
            self.assertEqual( self.testRegister.bitFields[ index ].name, expectedFieldParameters[ index ][ 0 ] )
            self.assertEqual( self.testRegister.bitFields[ index ].bitRange, expectedFieldParameters[ index ][ 1 ] )


    def testAddDuplicateNameRaises( self ) :
        expectedName = 'bitFieldName'
        expectedBitRange = [ 0, 4 ]
        self.testRegister.addBitField( expectedName, expectedBitRange )

        self.assertEqual( len( self.testRegister.bitFields ), 1 )
        self.assertEqual( self.testRegister.bitFields[ 0 ].name, expectedName )
        self.assertEqual( self.testRegister.bitFields[ 0 ].bitRange, expectedBitRange )

        with self.assertRaisesRegex( rmr.ConfigurationError, '^Created bit field names must be unique' ) :
            self.testRegister.addBitField( expectedName, [ 5, 7 ] )


    def testOneBitRangeExceedsMemoryUnitRaises( self ) :
        self.assertEqual( self.testRegister.memory.memoryUnitBits, 8 )

        with self.assertRaisesRegex( rmr.ConfigurationError, '^Requested field size exceeds memory unit' ) :
            self.testRegister.addBitField( 'testField', [ 0, 10 ] )


    def testMultipleBitFieldExceedsMemoryUnitRaises( self ) :
        self.assertEqual( self.testRegister.memory.memoryUnitBits, 8 )
        self.assertEqual( len( self.testRegister.bitFields ), 0 )

        self.testRegister.addBitField( 'testField1', [ 0, 3 ] )
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Total field size exceeds memory unit' ) :
            self.testRegister.addBitField( 'testField2', [ 4, 10 ] )


    def testOverlappingBitRangeRaises( self ) :
        self.testRegister.addBitField( 'field1', [ 0, 5 ] )
        self.assertEqual( len( self.testRegister.bitFields ), 1 )

        with self.assertRaisesRegex( rmr.ConfigurationError, '^Cannot have overlapping bit fields' ) :
            self.testRegister.addBitField( 'field2', [ 5, 6 ] )


class TestRegisterDescription( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testDefaultValue( self ) :
        expectedValue = ''
        self.assertEqual( self.testRegister.description, expectedValue )
        self.assertEqual( self.testRegister.data[ 'description' ], expectedValue )


    def testDirectAssignment( self ) :
        expectedValue = 'register description'

        self.assertNotEqual( expectedValue, self.testRegister.description )

        self.testRegister.description = expectedValue

        self.assertEqual( self.testRegister.description, expectedValue )


    def testDataAssignmet( self ) :
        expectedValue = 'register description'

        self.assertNotEqual( expectedValue, self.testRegister.description )

        self.testRegister.data[ 'description' ] = expectedValue

        self.assertEqual( self.testRegister.description, expectedValue )


class TestRegisterMode( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testDefaultValue( self ) :
        expectedValue = 'rw'
        self.assertEqual( self.testRegister.mode, expectedValue )
        self.assertEqual( self.testRegister.data[ 'mode' ], expectedValue )


    def testDirectAssignment( self ) :
        expectedValue = 'ro'
        self.assertNotEqual( expectedValue, self.testRegister.mode )

        self.testRegister.mode = expectedValue

        self.assertEqual( self.testRegister.mode, expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'ro'
        self.assertNotEqual( expectedValue, self.testRegister.mode )

        self.testRegister.data[ 'mode' ] = expectedValue

        self.assertEqual( self.testRegister.mode, expectedValue )


    def testInvalidValueRaises( self ) :
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Invalid value' ) :
            self.testRegister.mode = 'r'


class TestRegisterName( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testDefaultValue( self ) :
        self.assertIsNone( self.testRegister.name )
        self.assertIsNone( self.testRegister.data[ 'name' ] )


    def testDirectAssignment( self ) :
        expectedValue = 'register name'
        self.assertNotEqual( expectedValue, self.testRegister.name )

        self.testRegister.name = expectedValue

        self.assertEqual( self.testRegister.name, expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'register name'
        self.assertNotEqual( expectedValue, self.testRegister.name )

        self.testRegister.data[ 'name' ] = expectedValue

        self.assertEqual( self.testRegister.name, expectedValue )


class TestRegisterPublic( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testDefaultValue( self ) :
        expectedValue = True
        self.assertEqual( self.testRegister.public, expectedValue )
        self.assertEqual( self.testRegister.data[ 'public' ], expectedValue )


    def testDirectAssignment( self ) :
        self.assertTrue( self.testRegister.public )

        self.testRegister.public = False

        self.assertFalse( self.testRegister.public )


    def testDataAssignment( self ) :
        self.assertTrue( self.testRegister.public )

        self.testRegister.data[ 'public' ] = False

        self.assertFalse( self.testRegister.public )


    def testNonBoolRaises( self ) :
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Public must be specified as boolean' ) :
            self.testRegister.public = 'true'


class TestRegisterSummary( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testDefaultValue( self ) :
        expectedValue = ''
        self.assertEqual( self.testRegister.summary, expectedValue )
        self.assertEqual( self.testRegister.data[ 'summary' ], expectedValue )


    def testDirectAssignment( self ) :
        expectedValue = 'register summary'
        self.assertNotEqual( expectedValue, self.testRegister.summary )

        self.testRegister.summary = expectedValue

        self.assertEqual( self.testRegister.summary, expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'register summary'
        self.assertNotEqual( expectedValue, self.testRegister.summary )

        self.testRegister.data[ 'summary' ] = expectedValue

        self.assertEqual( self.testRegister.summary, expectedValue )


if __name__ == '__main__' :
    unittest.main( )
