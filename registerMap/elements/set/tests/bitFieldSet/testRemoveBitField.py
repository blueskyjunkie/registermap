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

import registerMap.elements.bitfield.bitfield as rmbf
import registerMap.elements.set.bitFieldSet as rmbs


class TestRemoveBitField( unittest.TestCase ) :
    def setUp( self ) :
        self.setUnderTest = rmbs.BitFieldSet()


    def testNonexistentBitFieldRemoveRaises( self ) :
        """
        When: a bit field is removed And: the bit field does not exist in the bit field set Then: an exception is raised
        """
        bf = rmbf.BitField()

        self.assertEqual( len( self.setUnderTest ), 0 )

        with self.assertRaisesRegex( rmbs.ConfigurationError, '^BitField does not exist in set' ) :
            self.setUnderTest.remove( bf )


    def testSingleNonGlobalBitFieldRemove( self ) :
        """
        When: a bit field is removed And: the bit field exists in the bit field set And: the bit field is defined as non-global Then: the size of the bit field set is reduced by 1
        """


        def checkInitialSet() :
            nonlocal self, expectedName

            self.assertEqual( len( self.setUnderTest ), 1 )

            bitFields = self.setUnderTest.find( expectedName )
            self.assertEqual( len( bitFields ), 1 )

            thisField = bitFields.pop()

            self.assertEqual( thisField[ 'global' ], False )


        expectedName = 'test'
        bf = rmbf.BitField()
        bf[ 'name' ] = expectedName
        bf[ 'global' ] = False

        self.setUnderTest.add( bf )

        checkInitialSet()

        self.setUnderTest.remove( bf )

        self.assertEqual( len( self.setUnderTest ), 0 )


    def testSingleGlobalBitFieldRemove( self ) :
        """
        When: a bit field is removed And: there is a single bit field in the bit field set And: the bit field is defined as non-global Then: the size of the bit field set is reduced by 1
        """


        def checkInitialSet() :
            nonlocal self, expectedName

            self.assertEqual( len( self.setUnderTest ), 1 )

            bitFields = self.setUnderTest.find( expectedName )
            self.assertEqual( len( bitFields ), 1 )

            thisField = bitFields.pop()

            self.assertEqual( thisField[ 'global' ], True )


        expectedName = 'test'
        bf = rmbf.BitField()
        bf[ 'name' ] = expectedName
        bf[ 'global' ] = True

        self.setUnderTest.add( bf )

        checkInitialSet()

        self.setUnderTest.remove( bf )

        self.assertEqual( len( self.setUnderTest ), 0 )


if __name__ == '__main__' :
    unittest.main()
