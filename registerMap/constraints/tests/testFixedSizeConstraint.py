#
# Copyright 2017 Russell Smiley
#
# This file is part of registerMap.
#
# registerMap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registerMap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
#

import unittest

import registerMap.constraints.constraints as rmc


class TestFixedSizeMemoryUnits( unittest.TestCase ) :
    def setUp( self ) :
        self.constraint = rmc.FixedSizeMemoryUnits( )


    def testName( self ) :
        self.assertEqual( self.constraint.name, rmc.FixedSizeMemoryUnits.name )


def doNoneConstraintAsserts( self, methodUnderTest ) :
    with self.assertRaises( AssertionError ) :
        methodUnderTest( 14 )


def doNonIntValuRaises( self, methodUnderTest ) :
    with self.assertRaises( AssertionError ) :
        methodUnderTest( '12' )


def doNegativeValueRaises( self, methodUnderTest ) :
    self.constraint.sizeConstraint = 12

    with self.assertRaisesRegex( rmc.ConstraintError, '^Fixed size must be a positive non-zero integer' ) :
        methodUnderTest( -14 )


def doNegativeConstraintRaises( self, methodUnderTest ) :
    self.constraint.sizeConstraint = -12

    with self.assertRaisesRegex( rmc.ConstraintError,
                                 '^Fixed size constraint must be a positive non-zero integer' ) :
        methodUnderTest( 14 )


class TestFixedSizeMemoryUnitsCalculation( unittest.TestCase ) :
    def setUp( self ) :
        self.constraint = rmc.FixedSizeMemoryUnits( )


    def testNoneConstraintAsserts( self ) :
        doNoneConstraintAsserts( self, self.constraint.calculate )


    def testNonIntValuRaises( self ) :
        doNonIntValuRaises( self, self.constraint.calculate )


    def testNegativeValueRaises( self ) :
        self.constraint.sizeConstraint = 12

        doNegativeValueRaises( self, self.constraint.calculate )


    def testNegativeConstraintRaises( self ) :
        self.constraint.sizeConstraint = -12

        doNegativeConstraintRaises( self, self.constraint.calculate )


    def testConstraintCalculation( self ) :
        expectedSize = 12

        self.constraint.sizeConstraint = expectedSize

        actualSize = self.constraint.calculate( 14 )

        self.assertEqual( actualSize, expectedSize )


class TestFixedSizeMemoryUnitsValidation( unittest.TestCase ) :
    def setUp( self ) :
        self.constraint = rmc.FixedSizeMemoryUnits( )


    def testNoneConstraintAsserts( self ) :
        doNoneConstraintAsserts( self, self.constraint.validate )


    def testNonIntValuRaises( self ) :
        doNonIntValuRaises( self, self.constraint.validate )


    def testNegativeValueRaises( self ) :
        self.constraint.sizeConstraint = 12

        doNegativeValueRaises( self, self.constraint.validate )


    def testNegativeConstraintRaises( self ) :
        self.constraint.sizeConstraint = -12

        doNegativeConstraintRaises( self, self.constraint.validate )


class TestFixedSizeMemoryUnitsValueProperty( unittest.TestCase ) :
    def setUp( self ) :
        self.constraint = rmc.FixedSizeMemoryUnits( )


    def testGetProperty( self ) :
        expectedValue = 14
        self.constraint.sizeConstraint = expectedValue

        actualValue = self.constraint.value

        self.assertEqual( actualValue, expectedValue )


    def testSetProperty( self ) :
        self.constraint.sizeConstraint = 10
        self.assertEqual( self.constraint.value, self.constraint.sizeConstraint )

        expectedValue = 14
        self.constraint.value = expectedValue

        self.assertEqual( self.constraint.sizeConstraint, expectedValue )


if __name__ == '__main__' :
    unittest.main( )
