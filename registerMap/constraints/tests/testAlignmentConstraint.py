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


class TestAlignmentMemoryUnits( unittest.TestCase ) :
    def setUp( self ) :
        self.constraint = rmc.AlignmentMemoryUnits( )


    def testName( self ) :
        self.assertEqual( self.constraint.name, rmc.AlignmentMemoryUnits.name )


def doNoneConstraintAsserts( self, methodUnderTest ) :
    with self.assertRaises( AssertionError ) :
        methodUnderTest( 0xa )


def doNonIntValueRaises( self, methodUnderTest ) :
    with self.assertRaises( AssertionError ) :
        methodUnderTest( '0xa' )


def doNegativeValueRaises( self, methodUnderTest ) :
    with self.assertRaises( AssertionError ) :
        methodUnderTest( '-12' )


class TestAlignmentMemoryUnitsCalculation( unittest.TestCase ) :
    def setUp( self ) :
        self.constraint = rmc.AlignmentMemoryUnits( )


    def testNoneConstraintAsserts( self ) :
        doNoneConstraintAsserts( self, self.constraint.calculate )


    def testNonIntValueRaises( self ) :
        doNonIntValueRaises( self, self.constraint.calculate )


    def testNegativeValueRaises( self ) :
        doNegativeValueRaises( self, self.constraint.calculate )


    def testAlignAddress( self ) :
        expectedAddress = 0xc
        self.constraint.alignmentConstraint = 4

        actualAddress = self.constraint.calculate( 0xa )

        self.assertEqual( actualAddress, expectedAddress )


class TestAlignmentMemoryUnitsValidation( unittest.TestCase ) :
    def setUp( self ) :
        self.constraint = rmc.AlignmentMemoryUnits( )


    def testNoneConstraintAsserts( self ) :
        doNoneConstraintAsserts( self, self.constraint.validate )


    def testNonIntValueRaises( self ) :
        doNonIntValueRaises( self, self.constraint.validate )


    def testNegativeValueRaises( self ) :
        doNegativeValueRaises( self, self.constraint.validate )


class TestAlignmentMemoryUnitsValueProperty( unittest.TestCase ) :
    def setUp( self ) :
        self.constraint = rmc.AlignmentMemoryUnits( )


    def testGetProperty( self ) :
        expectedValue = 14
        self.constraint.alignmentConstraint = expectedValue

        actualValue = self.constraint.value

        self.assertEqual( actualValue, expectedValue )


    def testSetProperty( self ) :
        self.constraint.alignmentConstraint = 10
        self.assertEqual( self.constraint.value, self.constraint.alignmentConstraint )

        expectedValue = 14
        self.constraint.value = expectedValue

        self.assertEqual( self.constraint.alignmentConstraint, expectedValue )


if __name__ == '__main__' :
    unittest.main( )
