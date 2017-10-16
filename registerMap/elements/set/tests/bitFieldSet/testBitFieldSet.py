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
import registerMap.elements.set.bitFieldSet as rmesb

from registerMap.elements.set.tests.elementSet import testElementSet as rmstes


class TestConstructBitset( unittest.TestCase ) :
    def testDefaultConstructor( self ) :
        b = rmesb.BitFieldSet()

        self.assertEqual( len( b ), 0 )


class TestSetAdd( rmstes.TestElementSetAdd ) :
    def getTestType( self ) :
        return rmesb.BitFieldSet


    def generateElement( self,
                         name = None ) :
        f = rmbf.BitField()

        return f


class TestSetDiscard( rmstes.TestElementSetDiscard ) :
    def getTestType( self ) :
        return rmesb.BitFieldSet


    def generateElement( self,
                         name = None ) :
        f = rmbf.BitField()

        return f


class TestSetSingleElement( rmstes.TestElementSetSingleElement ) :
    def getTestType( self ) :
        return rmesb.BitFieldSet


    def generateElement( self,
                         name = None ) :
        f = rmbf.BitField()
        f[ 'name' ] = name

        return f


class TestSetMultipleElements( rmstes.TestElementSetMultipleElements ) :
    def getTestType( self ) :
        return rmesb.BitFieldSet


    def generateElement( self,
                         name = None ) :
        f = rmbf.BitField()
        f[ 'name' ] = name

        return f


if __name__ == '__main__' :
    unittest.main()
