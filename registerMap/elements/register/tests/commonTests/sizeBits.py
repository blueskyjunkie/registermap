#
# Copyright 2018 Russell Smiley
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

from registerMap.elements.tests.mockObserver import MockObserver
from registerMap.exceptions import ConstraintError
from registerMap.set import SetCollection
from registerMap.structure.memory.space import MemorySpace


class CommonSizeBitsTests :
    class TestRegisterSizeBits( unittest.TestCase ) :
        # The tests will fail unless a test case loader correctly fulfills this value.
        RegisterType = None


        def setUp( self ) :
            self.observer = MockObserver()
            self.setCollection = SetCollection()
            self.testSpace = MemorySpace()
            self.testRegister = self.RegisterType( self.testSpace, self.setCollection )

            self.testRegister.sizeChangeNotifier.addObserver( self.observer )


        def testCorrectSizeForFieldsAdded( self ) :
            self.assertEqual( 0, self.observer.updateCount )

            memoryUnitsSizeBits = self.testSpace.memoryUnitBits

            self.testRegister.addField( 'f1', [ 0, 7 ], (0, 7) )
            self.assertEqual( memoryUnitsSizeBits, self.testRegister.sizeBits )

            self.testRegister.addField( 'f2', [ 8, 10 ], (0, 2) )
            self.assertEqual( (2 * memoryUnitsSizeBits), self.testRegister.sizeBits )


    class TestRegisterSize( unittest.TestCase ) :
        # The tests will fail unless a test case loader correctly fulfills this value.
        RegisterType = None


        def setUp( self ) :
            self.observer = MockObserver()
            self.setCollection = SetCollection()
            self.testSpace = MemorySpace()
            self.testRegister = self.RegisterType( self.testSpace, self.setCollection )

            self.testRegister.sizeChangeNotifier.addObserver( self.observer )


        def testDefaultValue( self ) :
            # A register with no bit fields must allocate one memory unit for itself.
            self.assertEqual( 1, self.testRegister.sizeMemoryUnits )


        def testCorrectSizeForBitFieldsAdded1( self ) :
            # Adding two intervals to a register increases the register size:
            #  - from different fields
            #  - the second register interval exceeds the existing register size
            self.assertEqual( 8, self.testSpace.memoryUnitBits )
            self.assertEqual( 0, self.observer.updateCount )

            self.testRegister.addField( 'f1', [ 0, 7 ], (0, 7) )
            self.assertEqual( 1, self.testRegister.sizeMemoryUnits )
            # No notifications because the field addition didn't change the register size.
            self.assertEqual( 0, self.observer.updateCount )

            self.testRegister.addField( 'f2', [ 8, 10 ], (0, 2) )
            self.assertEqual( 2, self.testRegister.sizeMemoryUnits )
            self.assertEqual( 1, self.observer.updateCount )
            self.assertEqual( 8, self.testRegister[ 'fields' ][ 'f1' ][ 'size' ] )
            self.assertEqual( 3, self.testRegister[ 'fields' ][ 'f2' ][ 'size' ] )


        def testCorrectSizeForBitFieldsAdded2( self ) :
            # Adding two intervals to a register increases the register size:
            #  - from different fields
            #  - the first register interval does not exceed the register size, but the second interval does
            self.assertEqual( 8, self.testSpace.memoryUnitBits )
            self.assertEqual( 0, self.observer.updateCount )

            self.testRegister.addField( 'f1', [ 0, 3 ], (0, 3) )
            self.assertEqual( 1, self.testRegister.sizeMemoryUnits )
            self.assertEqual( 0, self.observer.updateCount )

            self.testRegister.addField( 'f2', [ 8, 10 ], (0, 2) )
            self.assertEqual( 2, self.testRegister.sizeMemoryUnits )
            self.assertEqual( 1, self.observer.updateCount )
            self.assertEqual( 4, self.testRegister[ 'fields' ][ 'f1' ][ 'size' ] )
            self.assertEqual( 3, self.testRegister[ 'fields' ][ 'f2' ][ 'size' ] )


        def testCorrectSizeForBitFieldsAdded3( self ) :
            # Adding two intervals to a register does not increase the register size:
            #  - from the same field
            #  - the extent of the new register intervals is less than the size of the register
            #  - the extent of the second field interval changes the size of the field
            #  - the FieldSet does not change size
            self.assertEqual( self.testSpace.memoryUnitBits, 8 )
            self.assertEqual( self.observer.updateCount, 0 )

            self.testRegister.addField( 'f1', [ 0, 3 ], (0, 3) )
            self.assertEqual( 1, self.testRegister.sizeMemoryUnits )
            self.assertEqual( 4, self.testRegister[ 'fields' ][ 'f1' ][ 'size' ] )
            # No notifications because the field addition didn't change the register size.
            self.assertEqual( 0, self.observer.updateCount )
            self.testRegister.addField( 'f1', [ 6, 7 ], (5, 6) )

            self.assertEqual( 1, self.testRegister.sizeMemoryUnits )
            self.assertEqual( 0, self.observer.updateCount )
            self.assertEqual( 7, self.testRegister[ 'fields' ][ 'f1' ][ 'size' ] )
            self.assertEqual( 1, len( self.setCollection.fieldSet ) )
            self.assertEqual( 2, len( self.testRegister.bitMap.sourceIntervals ) )


        def testFixedSizeExceededAddBitfieldRaises( self ) :
            self.assertEqual( 8, self.testSpace.memoryUnitBits )

            self.testRegister[ 'constraints' ][ 'fixedSizeMemoryUnits' ] = 1
            self.testRegister.addField( 'f1', [ 0, 6 ], [ 0, 6 ] )
            with self.assertRaisesRegex( ConstraintError, '^Fixed size exceeded' ) :
                self.testRegister.addField( 'f2', [ 8, 10 ], (0, 2) )


        def testFixedSizeConstraintReportsAsSize( self ) :
            self.assertEqual( 8, self.testSpace.memoryUnitBits )

            expectedSize = 2
            updateCountBeforeAddField = self.observer.updateCount

            self.testRegister[ 'constraints' ][ 'fixedSizeMemoryUnits' ] = expectedSize

            self.assertEqual( self.testRegister.sizeMemoryUnits, expectedSize )
            self.assertEqual( (updateCountBeforeAddField + 1), self.observer.updateCount )


        def testSingleFieldSpansMultipleBytes( self ) :
            self.assertEqual( 8, self.testSpace.memoryUnitBits )

            expectedSize = 2
            updateCountBeforeAddField = self.observer.updateCount

            self.testRegister.addField( 'f1', [ 0, 10 ] )

            self.assertEqual( self.testRegister.sizeMemoryUnits, expectedSize )
            self.assertEqual( (updateCountBeforeAddField + 1), self.observer.updateCount )
