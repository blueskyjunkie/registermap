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

import collections
import unittest

import registerMap.memory as rmm
import registerMap.register as rmr


class TestRegisterBitFields( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testDefaultValue( self ) :
        self.assertEqual( self.testRegister.data[ 'bitFields' ], collections.OrderedDict( ) )


    def testAddBitField( self ) :
        expectedName = 'bitFieldName'
        expectedBitRange = [ 0, 4 ]
        self.assertEqual( len( self.testRegister.data[ 'bitFields' ] ), 0 )

        self.testRegister.addBitField( expectedName, expectedBitRange )

        self.assertEqual( len( self.testRegister.data[ 'bitFields' ] ), 1 )
        self.assertEqual( self.testRegister.data[ 'bitFields' ][ expectedName ].data[ 'name' ], expectedName )
        self.assertEqual( self.testRegister.data[ 'bitFields' ][ expectedName ].data[ 'bitRange' ], expectedBitRange )


    def testMultipleBitFields( self ) :
        self.assertEqual( self.testRegister.memory.memoryUnitBits, 8 )

        expectedFieldParameters = { 'field1' : [ 0, 2 ],
                                    'field2' : [ 3, 6 ],
                                    'field3' : [ 7, 7 ] }

        for name, bitRange in expectedFieldParameters.items( ) :
            self.testRegister.addBitField( name, bitRange )

        self.assertEqual( len( self.testRegister.data[ 'bitFields' ] ), len( expectedFieldParameters ) )

        for name, bitRange in expectedFieldParameters.items( ) :
            self.assertEqual( self.testRegister.data[ 'bitFields' ][ name ].data[ 'name' ],
                              name )
            self.assertEqual( self.testRegister.data[ 'bitFields' ][ name ].data[ 'bitRange' ],
                              bitRange )


    def testAddDuplicateNameRaises( self ) :
        expectedName = 'bitFieldName'
        expectedBitRange = [ 0, 4 ]
        self.testRegister.addBitField( expectedName, expectedBitRange )

        self.assertEqual( len( self.testRegister.data[ 'bitFields' ] ), 1 )
        self.assertEqual( self.testRegister.data[ 'bitFields' ][ expectedName ].data[ 'name' ], expectedName )
        self.assertEqual( self.testRegister.data[ 'bitFields' ][ expectedName ].data[ 'bitRange' ], expectedBitRange )

        with self.assertRaisesRegex( rmr.ConfigurationError, '^Created bit field names must be unique' ) :
            self.testRegister.addBitField( expectedName, [ 5, 7 ] )


    def testMultipleBitFieldsAddedToArbitrarySizeWithoutConstraint( self ) :
        self.assertEqual( self.testRegister.memory.memoryUnitBits, 8 )
        self.assertEqual( len( self.testRegister.data[ 'bitFields' ] ), 0 )

        self.testRegister.addBitField( 'testField1', [ 0, 3 ] )
        self.testRegister.addBitField( 'testField2', [ 4, 10 ] )
        self.testRegister.addBitField( 'testField3', [ 11, 25 ] )

        self.assertEqual( self.testRegister.size, 4 )


    def testOverlappingBitRangeRaises( self ) :
        self.testRegister.addBitField( 'field1', [ 0, 5 ] )
        self.assertEqual( len( self.testRegister.data[ 'bitFields' ] ), 1 )

        with self.assertRaisesRegex( rmr.ConfigurationError, '^Cannot have overlapping bit fields' ) :
            self.testRegister.addBitField( 'field2', [ 5, 6 ] )


class TestRegisterConstraints( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testFixedAddress( self ) :
        expectedValue = 0x10

        self.assertNotEqual( self.testRegister.address, expectedValue )

        self.testRegister.data[ 'constraints' ][ 'fixedAddress' ] = expectedValue

        self.assertEqual( self.testRegister.address, expectedValue )


    def testAlignedAddress( self ) :
        self.testRegister.data[ 'constraints' ]._address = 0x1
        expectedValue = 0x2

        self.assertNotEqual( self.testRegister.address, expectedValue )

        self.testRegister.data[ 'constraints' ][ 'alignmentMemoryUnits' ] = 2

        self.assertEqual( self.testRegister.address, expectedValue )


    def testFixedSizeExceededAddBitfieldRaises( self ) :
        self.assertEqual( self.testSpace.memoryUnitBits, 8 )

        self.testRegister.data[ 'constraints' ][ 'fixedSizeMemoryUnits' ] = 1
        self.testRegister.addBitField( 'f1', [ 0, 6 ] )
        with self.assertRaisesRegex( rmr.ConstraintError, '^Size constraint exceeded' ) :
            self.testRegister.addBitField( 'f2', [ 8, 10 ] )


class TestRegisterSize( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testCorrectSizeForBitFieldsAdded( self ) :
        self.assertEqual( self.testSpace.memoryUnitBits, 8 )

        self.testRegister.addBitField( 'f1', [ 0, 7 ] )
        self.testRegister.addBitField( 'f2', [ 8, 10 ] )

        self.assertEqual( self.testRegister.size, 2 )


class TestRegisterDescription( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testDefaultValue( self ) :
        expectedValue = ''
        self.assertEqual( self.testRegister.data[ 'description' ], expectedValue )


    def testDataAssignmet( self ) :
        expectedValue = 'register description'

        self.assertNotEqual( expectedValue, self.testRegister.data[ 'description' ] )

        self.testRegister.data[ 'description' ] = expectedValue

        self.assertEqual( self.testRegister.data[ 'description' ], expectedValue )


class TestRegisterMode( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testDefaultValue( self ) :
        expectedValue = 'rw'
        self.assertEqual( self.testRegister.data[ 'mode' ], expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'ro'
        self.assertNotEqual( expectedValue, self.testRegister.data[ 'mode' ] )

        self.testRegister.data[ 'mode' ] = expectedValue

        self.assertEqual( self.testRegister.data[ 'mode' ], expectedValue )


    def testInvalidValueRaises( self ) :
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Invalid value' ) :
            self.testRegister.data[ 'mode' ] = 'r'


class TestRegisterName( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testDefaultValue( self ) :
        self.assertIsNone( self.testRegister.data[ 'name' ] )


    def testDataAssignment( self ) :
        expectedValue = 'register name'
        self.assertNotEqual( expectedValue, self.testRegister.data[ 'name' ] )

        self.testRegister.data[ 'name' ] = expectedValue

        self.assertEqual( self.testRegister.data[ 'name' ], expectedValue )


class TestRegisterPublic( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testDefaultValue( self ) :
        expectedValue = True
        self.assertEqual( self.testRegister.data[ 'public' ], expectedValue )


    def testDataAssignment( self ) :
        self.assertTrue( self.testRegister.data[ 'public' ] )

        self.testRegister.data[ 'public' ] = False

        self.assertFalse( self.testRegister.data[ 'public' ] )


    def testNonBoolRaises( self ) :
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Public must be specified as boolean' ) :
            self.testRegister.data[ 'public' ] = 'true'


class TestRegisterSummary( unittest.TestCase ) :
    def setUp( self ) :
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace )


    def testDefaultValue( self ) :
        expectedValue = ''
        self.assertEqual( self.testRegister.data[ 'summary' ], expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'register summary'
        self.assertNotEqual( expectedValue, self.testRegister.data[ 'summary' ] )

        self.testRegister.data[ 'summary' ] = expectedValue

        self.assertEqual( self.testRegister.data[ 'summary' ], expectedValue )


if __name__ == '__main__' :
    unittest.main( )
