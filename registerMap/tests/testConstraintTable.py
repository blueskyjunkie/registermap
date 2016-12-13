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

import registerMap.constraint as rmc
import registerMap.memory as rmm


class TestConstraintTable( unittest.TestCase ) :
    def setUp( self ) :
        self.testConstraintTable = rmc.ConstraintTable( )


    def testQueryEmptyConstraintTableRaises( self ) :
        for thisName in rmc.constraintNames :
            with self.assertRaisesRegex( rmc.ConstraintError, '^Constraint not applied' ) :
                self.testConstraintTable[ thisName ]


    def testInvalidConstraintNameRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Not a valid constraint' ) :
            self.testConstraintTable[ 'badName' ]


    def testAddValidConstraint( self ) :
        expectedValue = 0x10
        self.testConstraintTable[ 'fixedAddress' ] = expectedValue

        self.assertEqual( self.testConstraintTable[ 'fixedAddress' ], expectedValue )


    def testAddInvalidConstraintRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Not a valid constraint' ) :
            self.testConstraintTable[ 'badName' ] = 0x10


    def testDeleteConstraint( self ) :
        constraintName = 'fixedAddress'
        expectedValue = 0x10
        self.testConstraintTable[ constraintName ] = expectedValue

        self.assertEqual( self.testConstraintTable[ constraintName ], expectedValue )

        del self.testConstraintTable[ constraintName ]

        with self.assertRaisesRegex( rmc.ConstraintError, '^Constraint not applied' ) :
            self.testConstraintTable[ constraintName ]


    def testDeleteInvalidConstraintRaises( self ) :
        constraintName = 'badName'
        with self.assertRaisesRegex( rmc.ConstraintError, '^Not a valid constraint' ) :
            del self.testConstraintTable[ constraintName ]


    def testDeleteValidConstraintNoAppliedRaises( self ) :
        constraintName = 'fixedAddress'
        with self.assertRaisesRegex( rmc.ConstraintError, '^Constraint not applied' ) :
            del self.testConstraintTable[ constraintName ]


class MockItem :
    """
    Mock the interfaces of RegisterMap, Module, Register, BitField that are used by constraints.
    """


    def __init__( self, initialValue, sizeValue, memory = rmm.MemorySpace( ) ) :
        self.__memory = memory
        self.__data = {
            '_address' : initialValue,
            '_size' : sizeValue
        }


    @property
    def address( self ) :
        return self.__data[ '_address' ]


    @address.setter
    def address( self, value ) :
        self.__data[ '_address' ] = value


    @property
    def data( self ) :
        return self.__data


    @property
    def memory( self ) :
        return self.__memory


class TestApplyFixedAddress( unittest.TestCase ) :
    def setUp( self ) :
        self.mockItem = MockItem( 0x0, 5 )


    def testDirectFixedAddressChanges( self ) :
        expectedAddress = 0x10
        self.assertNotEqual( expectedAddress, self.mockItem.address )

        rmc.applyFixedAddress( self.mockItem, expectedAddress )

        self.assertEqual( self.mockItem.address, expectedAddress )


    def testMissingAddressParameterRaises( self ) :
        class MockMissingAddress :
            def __init__( self ) :
                self.__data = dict( )


            @property
            def data( self ) :
                return self.__data


        with self.assertRaisesRegex( rmc.ConstraintError, '^Missing address parameter' ) :
            rmc.applyFixedAddress( MockMissingAddress( ), 0x10 )


    def testNegativeRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Fixed address must be a positive integer' ) :
            rmc.applyFixedAddress( self.mockItem, -1 )


class TestApplyAddressAlignment( unittest.TestCase ) :
    def setUp( self ) :
        self.mockItem = MockItem( 0x6, 5 )


    def testAddressAlignmentChange( self ) :
        alignmentValue = 4
        expectedAddress = 0x8
        self.assertTrue( (self.mockItem.address < expectedAddress) )
        self.assertTrue( (self.mockItem.address % alignmentValue) != 0 )

        rmc.applyAddressAlignment( self.mockItem, alignmentValue )

        self.assertEqual( self.mockItem.address, expectedAddress )


    def testAddressAlignmentNoChange( self ) :
        alignmentValue = 3
        expectedAddress = self.mockItem.address
        self.assertTrue( (self.mockItem.address % alignmentValue) == 0 )

        rmc.applyAddressAlignment( self.mockItem, alignmentValue )

        self.assertEqual( self.mockItem.address, expectedAddress )


    def testZeroRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Alignment must be a positive non-zero integer' ) :
            rmc.applyAddressAlignment( self.mockItem, 0 )


    def testNegativeRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Alignment must be a positive non-zero integer' ) :
            rmc.applyAddressAlignment( self.mockItem, -1 )


class TestApplySize( unittest.TestCase ) :
    def setUp( self ) :
        self.mockItem = MockItem( 0x6, 6 )


    def testOverSizeRaises( self ) :
        sizeLimit = 5
        with self.assertRaisesRegex( rmc.ConstraintError, '^Size constraint exceeded' ) :
            rmc.applySizeLimit( self.mockItem, sizeLimit )


    def testUnderSizeOk( self ) :
        sizeLimit = 6
        rmc.applySizeLimit( self.mockItem, sizeLimit )


    def testZeroRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Size limit must be a positive non-zero integer' ) :
            rmc.applySizeLimit( self.mockItem, 0 )


    def testNegativeRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Size limit must be a positive non-zero integer' ) :
            rmc.applySizeLimit( self.mockItem, -1 )


class TestConstraintTableLen( unittest.TestCase ) :
    def setUp( self ) :
        self.constraints = rmc.ConstraintTable( )
        self.mockItem = MockItem( 0x0, 5 )


    def testEmptyEqualsZero( self ) :
        self.assertEqual( len( self.constraints ), 0 )


    def testAddOneConstraintLenEqualsOne( self ) :
        self.assertEqual( len( self.constraints ), 0 )

        self.constraints[ 'fixedAddress' ] = 0x10
        self.assertEqual( len( self.constraints ), 1 )


class TestConstraintTableConstraints( unittest.TestCase ) :
    def setUp( self ) :
        self.constraints = rmc.ConstraintTable( )
        self.mockItem = MockItem( 0x0, 5 )


    def testFixedAddress( self ) :
        expectedAddress = 0x10
        self.assertNotEqual( expectedAddress, self.mockItem.address )

        self.constraints[ 'fixedAddress' ] = expectedAddress

        self.constraints.apply( self.mockItem )
        self.assertEqual( self.mockItem.address, expectedAddress )


    def testAlignedAddress( self ) :
        alignmentValue = 4
        expectedAddress = 0x8
        self.mockItem.address = 0x7

        self.constraints[ 'alignmentMemoryUnits' ] = alignmentValue

        self.constraints.apply( self.mockItem )
        self.assertEqual( self.mockItem.address, expectedAddress )


    def testSizeLimit( self ) :
        sizeLimit = 4
        self.constraints[ 'fixedSizeMemoryUnits' ] = sizeLimit
        with self.assertRaisesRegex( rmc.ConstraintError, '^Size constraint exceeded' ) :
            self.constraints.apply( self.mockItem )


if __name__ == '__main__' :
    unittest.main( )
