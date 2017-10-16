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


class TestAddBitField( unittest.TestCase ) :
    def setUp( self ) :
        self.setUnderTest = rmbs.BitFieldSet()


    def testAddSingleBitFieldOkay( self ) :
        """
        When: a first bit field with the default name is added Then: the size of the bit field set is 1
        """
        b = rmbf.BitField()
        b[ 'global' ] = False

        self.assertEqual( len( self.setUnderTest ), 0 )

        self.setUnderTest.add( b )

        self.assertEqual( len( self.setUnderTest ), 1 )


    def testAddNonGlobalBitFieldsOkay( self ) :
        """
        When: a second bit field is added And: the new bit field has the same name as the first bit field And: the new bit field is defined as non-global And: the first bit field is defined as non-global Then: the size of the bit field set is 2
        """
        b1 = rmbf.BitField()
        b2 = rmbf.BitField()

        self.assertEqual( len( self.setUnderTest ), 0 )

        self.setUnderTest.add( b1 )
        self.setUnderTest.add( b2 )

        self.assertEqual( len( self.setUnderTest ), 2 )


    def testAddGlobalBitFieldsRaises( self ) :
        """
        When: a second bit field is added And: the new bit field has the same name as the first bit field And: the new bit field is defined as global And: the first bit field is defined as global Then: an exception is raised
        """
        b1 = rmbf.BitField()
        b1[ 'global' ] = True

        b2 = rmbf.BitField()
        b2[ 'global' ] = True

        self.assertEqual( len( self.setUnderTest ), 0 )

        self.setUnderTest.add( b1 )

        with self.assertRaisesRegex( rmbs.ConfigurationError, '^Only one global bit field of a name can exist' ) :
            self.setUnderTest.add( b2 )


    def testAddGlobalBitFieldNonGlobalBitFieldOkay( self ) :
        """
        When: a second bit field is added And: the new bit field has the same name as the first bit field And: the new bit field is defined as global And: the first bit field is defined as non-global Then: the size of the bit field set is 2
        """
        b1 = rmbf.BitField()
        b1[ 'global' ] = False

        b2 = rmbf.BitField()
        b2[ 'global' ] = True

        self.assertEqual( len( self.setUnderTest ), 0 )

        self.setUnderTest.add( b1 )
        self.setUnderTest.add( b2 )

        self.assertEqual( len( self.setUnderTest ), 2 )


    def testAddNonGlobalBitFieldGlobalBitFieldOkay( self ) :
        """
        When: a second bit field is added And: the new bit field has the same name as the first bit field And: the new bit field is defined as non-global And: the first bit field is defined as global Then: the size of the bit field set is 2
        """
        b1 = rmbf.BitField()
        b1[ 'global' ] = True

        b2 = rmbf.BitField()
        b2[ 'global' ] = False

        self.assertEqual( len( self.setUnderTest ), 0 )

        self.setUnderTest.add( b1 )
        self.setUnderTest.add( b2 )

        self.assertEqual( len( self.setUnderTest ), 2 )


class TestBitFieldSetMultipleElements( unittest.TestCase ) :
    def setUp( self ) :
        self.setUnderTest = rmbs.BitFieldSet()

        self.numberUniqueElements = 4
        for i in range( 0, self.numberUniqueElements ) :
            f = rmbf.BitField()
            f[ 'name' ] = repr( i )

            self.setUnderTest.add( f )

        self.numberRepeatedElements = 3
        for i in range( 0, self.numberRepeatedElements ) :
            f = rmbf.BitField()
            f[ 'name' ] = 'a'

            self.setUnderTest.add( f )


    def testFindMultipleItems( self ) :
        # Look for the items known to be in the set.
        actualItemsFound = self.setUnderTest.find( 'a' )

        self.assertEqual( len( self.setUnderTest ), (self.numberRepeatedElements + self.numberUniqueElements) )
        self.assertEqual( len( actualItemsFound ), self.numberRepeatedElements )


if __name__ == '__main__' :
    unittest.main()
