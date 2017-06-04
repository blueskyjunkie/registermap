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

import registerMap.elements.set.elementSet as rmese


class MockElement( object ) :
    def __init__( self ) :
        self.name = 'testElement'


class TestConstructElementSet( unittest.TestCase ) :
    def testDefaultConstructor( self ) :
        s = rmese.ElementSet()

        self.assertEqual( len( s ), 0 )


class TestElementSetAdd( unittest.TestCase ) :
    def setUp( self ) :
        self.testSet = rmese.ElementSet()


    def testAddElement( self ) :
        self.assertEqual( len( self.testSet ), 0 )

        self.testSet.add( MockElement() )

        self.assertEqual( len( self.testSet ), 1 )


class TestElementSetDiscard( unittest.TestCase ) :
    def setUp( self ) :
        self.element = MockElement()

        self.testSet = rmese.ElementSet()

        self.testSet.add( self.element )


    def testDiscardElement( self ) :
        self.assertEqual( len( self.testSet ), 1 )

        self.testSet.discard( self.element )

        self.assertEqual( len( self.testSet ), 0 )


    def testDiscardAbsentElement( self ) :
        self.assertEqual( len( self.testSet ), 1 )

        self.testSet.discard( MockElement() )

        # The element in the set is not the same element being discarded, so the set doesn't change.
        self.assertEqual( len( self.testSet ), 1 )


class TestElementSetRemove( unittest.TestCase ) :
    def setUp( self ) :
        self.element = MockElement()

        self.testSet = rmese.ElementSet()

        self.testSet.add( self.element )


    def testRemoveElement( self ) :
        self.assertEqual( len( self.testSet ), 1 )

        self.testSet.remove( self.element )

        self.assertEqual( len( self.testSet ), 0 )


    def testRemoveAbsentElementRaises( self ) :
        self.assertEqual( len( self.testSet ), 1 )

        with self.assertRaises( KeyError ) :
            self.testSet.remove( MockElement() )


if __name__ == '__main__' :
    unittest.main()
