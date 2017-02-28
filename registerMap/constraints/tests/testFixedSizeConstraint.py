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


    def testNoneConstraintAsserts( self ) :
        with self.assertRaises( AssertionError ) :
            self.constraint.calculate( 14 )


    def testNonIntValuRaises( self ) :
        with self.assertRaises( AssertionError ) :
            self.constraint.calculate( '12' )


    def testConstraintCalculation( self ) :
        expectedSize = 12

        self.constraint.sizeConstraint = expectedSize

        actualSize = self.constraint.calculate( 14 )

        self.assertEqual( actualSize, expectedSize )


if __name__ == '__main__' :
    unittest.main( )
