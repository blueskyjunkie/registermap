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

import abc
import unittest.mock

from registerMap.set import SetCollection
from registerMap.structure.memory.space import MemorySpace

from .mocks import MockPreviousModule

from ..module import Module


class CommonModuleInterfaceTests :
    class TestModuleConstraints( unittest.TestCase,
                                 metaclass = abc.ABCMeta ) :

        @abc.abstractmethod
        def constructInstanceUnderTest( self ) :
            """
            Instantiate the module class object to be tested.

            :return: Instance of module class under test.
            """
            pass


        def setUp( self ) :
            self.mock_memory = MemorySpace()
            self.mock_setCollection = SetCollection()

            self.mock_previousElement = MockPreviousModule( endAddress = None )

            self.moduleUnderTest = self.constructInstanceUnderTest()

            self.moduleUnderTest.previousElement = self.mock_previousElement


        def testFixedAddress( self ) :
            self.mock_previousElement.endAddress = 0x10

            expectedValue = 0x15

            self.assertGreater( expectedValue, self.mock_previousElement.endAddress )
            self.assertNotEqual( expectedValue, self.moduleUnderTest.baseAddress )

            self.moduleUnderTest[ 'constraints' ][ 'fixedAddress' ] = expectedValue

            self.assertEqual( expectedValue, self.moduleUnderTest.baseAddress )


        def testAlignedAddress( self ) :
            self.mock_previousElement.endAddress = 0x10

            alignmentValue = 2
            expectedValue = self.mock_previousElement.endAddress + 2

            self.assertEqual( 0, (expectedValue % alignmentValue) )
            self.assertLess( self.moduleUnderTest.baseAddress, expectedValue )

            self.assertNotEqual( expectedValue, self.moduleUnderTest.baseAddress )

            self.moduleUnderTest[ 'constraints' ][ 'alignmentMemoryUnits' ] = alignmentValue

            self.assertEqual( expectedValue, self.moduleUnderTest.baseAddress )


        def testFixedAddressConstraintPreviousElementNone( self ) :
            """
            Fixed address constraint returns None if the previous element end address is None.
            """
            self.mock_previousElement.endAddress = None

            expectedValue = 0x500

            self.assertNotEqual( expectedValue, self.moduleUnderTest.baseAddress )

            self.moduleUnderTest[ 'constraints' ][ 'fixedAddress' ] = expectedValue

            self.assertEqual(expectedValue, self.moduleUnderTest.baseAddress )
