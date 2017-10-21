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

import registerMap.elements.register as rmr
import registerMap.set.elementSet as rmese
import registerMap.structure.memory.space as rmm

from registerMap.elements.tests.mockObserver import MockObserver


class TestRegisterSizeBits( unittest.TestCase ) :
    def setUp( self ) :
        self.observer = MockObserver()
        self.testFieldSet = rmese.ElementSet()
        self.testSpace = rmm.MemorySpace()
        self.testRegister = rmr.Register( self.testSpace, self.testFieldSet )

        self.testRegister.sizeChangeNotifier.addObserver( self.observer )


    def testCorrectSizeForFieldsAdded( self ) :
        self.assertEqual( self.observer.updateCount, 0 )

        memoryUnitsSizeBits = self.testSpace.memoryUnitBits

        self.testRegister.addBitField( 'f1', [ 0, 7 ] )
        self.assertEqual( self.testRegister.sizeBits, memoryUnitsSizeBits )

        self.testRegister.addBitField( 'f2', [ 8, 10 ] )
        self.assertEqual( self.testRegister.sizeBits, (2 * memoryUnitsSizeBits) )


if __name__ == '__main__' :
    unittest.main()
