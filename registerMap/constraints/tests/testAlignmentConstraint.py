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


    def testNoneConstraintAsserts( self ) :
        with self.assertRaises( AssertionError ) :
            self.constraint.calculate( 0xa )


    def testNonIntValuRaises( self ) :
        with self.assertRaises( AssertionError ) :
            self.constraint.calculate( '0xa' )


    def testAlignAddress( self ) :
        expectedAddress = 0xc
        self.constraint.alignmentConstraint = 4

        actualAddress = self.constraint.calculate( 0xa )

        self.assertEqual( actualAddress, expectedAddress )


if __name__ == '__main__' :
    unittest.main( )
