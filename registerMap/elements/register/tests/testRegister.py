"""
Unit tests for Register
"""
#
# Copyright 2016 Russell Smiley
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
#

import collections
import logging
import unittest

import registerMap.elements.register as rmr
import registerMap.utility.observer as rmo
import registerMap.set.elementSet as rmese
import registerMap.structure.memory.space as rmm

from registerMap.elements.tests.mockObserver import MockObserver


log = logging.getLogger( __name__ )


class MockPreviousRegister :
    def __init__( self,
                  startAddress = None,
                  endAddress = None,
                  sizeMemoryUnits = None ) :
        self.sizeChangeNotifier = rmo.Observable()
        self.addressChangeNotifier = rmo.Observable()

        self.__address = startAddress
        if (endAddress is not None) and (startAddress is not None) :
            self.__endAddress = endAddress
            self.__sizeMemoryUnits = self.__endAddress - self.__address + 1
        elif (sizeMemoryUnits is not None) and (startAddress is not None) :
            self.__sizeMemoryUnits = sizeMemoryUnits
            self.__endAddress = self.__address + self.__sizeMemoryUnits - 1
        elif (sizeMemoryUnits is not None) and (endAddress is not None) :
            self.__endAddress = endAddress
            self.__sizeMemoryUnits = sizeMemoryUnits
            self.__address = self.__endAddress - self.__sizeMemoryUnits + 1
        elif (startAddress is None) and (sizeMemoryUnits is not None or endAddress is not None) :
            raise RuntimeError( 'Must specify address if specifying end address or size' )
        else :
            self.__sizeMemoryUnits = None
            self.__endAddress = None


    @property
    def address( self ) :
        return self.__address


    @address.setter
    def address( self, value ) :
        if self.__address is not None :
            addressChange = value - self.__address
            self.__address = value
            self.__endAddress += addressChange
        else :
            self.__address = value
            self.__endAddress = self.__address + self.__sizeMemoryUnits - 1

        self.addressChangeNotifier.notifyObservers()


    @property
    def endAddress( self ) :
        return self.__endAddress


    @endAddress.setter
    def endAddress( self, value ) :
        self.__endAddress = value
        # For the purpose of testing, assume that a change in end address always signals a size change.
        self.__sizeMemoryUnits = self.__endAddress - self.__address + 1
        self.sizeChangeNotifier.notifyObservers()


    @property
    def sizeMemoryUnits( self ) :
        return self.__sizeMemoryUnits


    @sizeMemoryUnits.setter
    def sizeMemoryUnits( self, value ) :
        self.__sizeMemoryUnits = value
        self.__endAddress = self.__address + self.__sizeMemoryUnits - 1
        self.sizeChangeNotifier.notifyObservers()


class TestRegisterBitFields( unittest.TestCase ) :
    def setUp( self ) :
        self.observer = MockObserver()
        self.testBitFieldSet = rmese.ElementSet()
        self.testSpace = rmm.MemorySpace()
        self.testRegister = rmr.Register( self.testSpace, self.testBitFieldSet )

        self.testRegister.sizeChangeNotifier.addObserver( self.observer )


    def testDefaultValue( self ) :
        self.assertEqual( self.testRegister[ 'bitFields' ], collections.OrderedDict() )


    def testMultipleBitFieldsAddedToArbitrarySizeWithoutConstraint( self ) :
        self.assertEqual( self.testRegister.memory.memoryUnitBits, 8 )
        self.assertEqual( len( self.testRegister[ 'bitFields' ] ), 0 )

        self.testRegister.addField( 'testField1', [ 0, 3 ], (0, 3) )
        self.testRegister.addField( 'testField2', [ 4, 10 ], (0, 6) )
        self.testRegister.addField( 'testField3', [ 11, 25 ], (0, 14) )

        self.assertEqual( self.testRegister.sizeMemoryUnits, 4 )


    def testOverlappingRegisterIntervalRaises( self ) :
        self.testRegister.addField( 'field1', [ 0, 5 ], (0, 5) )
        self.assertEqual( len( self.testRegister[ 'bitFields' ] ), 1 )

        with self.assertRaisesRegex( rmr.ConfigurationError,
                                     '^Specifed source interval overlaps existing source intervals' ) :
            self.testRegister.addField( 'field2', [ 5, 6 ], (0, 1) )


    def testOverlappingFieldIntervalRaises( self ) :
        self.testRegister.addField( 'field1', [ 0, 5 ], (0, 5) )
        self.assertEqual( len( self.testRegister[ 'bitFields' ] ), 1 )

        with self.assertRaisesRegex( rmr.ConfigurationError,
                                     '^Specifed destination interval overlaps existing destination intervals' ) :
            self.testRegister.addField( 'field1', [ 6, 7 ], (5, 6) )


class TestBitFieldsMultipleRegisters( unittest.TestCase ) :
    def setUp( self ) :
        self.testBitFieldSet = rmese.ElementSet()
        self.testSpace = rmm.MemorySpace()


    def testAddLocalBitfieldsToDifferentRegisters( self ) :
        self.assertEqual( len( self.testBitFieldSet ), 0 )

        register1 = rmr.Register( self.testSpace, self.testBitFieldSet )
        register1.addField( 'field1', [ 5, 6 ], (0, 1) )

        self.assertEqual( len( self.testBitFieldSet ), 1 )
        self.assertEqual( list( self.testBitFieldSet )[ 0 ][ 'name' ], 'field1' )

        register2 = rmr.Register( self.testSpace, self.testBitFieldSet )
        register2.addField( 'field1', [ 3, 5 ], (4, 6) )

        self.assertEqual( len( self.testBitFieldSet ), 2 )
        self.assertEqual( list( self.testBitFieldSet )[ 0 ][ 'name' ], 'field1' )
        self.assertEqual( list( self.testBitFieldSet )[ 1 ][ 'name' ], 'field1' )


    def testAddLocalBitfieldsToSameRegisters( self ) :
        self.assertEqual( len( self.testBitFieldSet ), 0 )

        register1 = rmr.Register( self.testSpace, self.testBitFieldSet )
        register1.addField( 'field1', [ 5, 6 ], (0, 1) )

        self.assertEqual( len( self.testBitFieldSet ), 1 )
        self.assertEqual( list( self.testBitFieldSet )[ 0 ][ 'name' ], 'field1' )

        register1.addField( 'field1', [ 2, 4 ], (4, 6) )

        self.assertEqual( len( self.testBitFieldSet ), 1 )
        self.assertEqual( list( self.testBitFieldSet )[ 0 ][ 'name' ], 'field1' )


    def testAddGlobalBitfieldToRegisters( self ) :
        self.assertEqual( len( self.testBitFieldSet ), 0 )

        register1 = rmr.Register( self.testSpace, self.testBitFieldSet )
        register1.addField( 'field1', [ 5, 6 ], (0, 1),
                            isGlobal = True )

        self.assertEqual( len( self.testBitFieldSet ), 1 )
        self.assertEqual( list( self.testBitFieldSet )[ 0 ][ 'name' ], 'field1' )

        register2 = rmr.Register( self.testSpace, self.testBitFieldSet )
        register2.addField( 'field1', [ 2, 4 ], (2, 4),
                            isGlobal = True )

        # The bit field set should not have changed since the initial bitfield was defined as global.
        self.assertEqual( len( self.testBitFieldSet ), 1 )


class TestRegisterDescription( unittest.TestCase ) :
    def setUp( self ) :
        self.observer = MockObserver()
        self.testBitFieldSet = rmese.ElementSet()
        self.testSpace = rmm.MemorySpace()
        self.testRegister = rmr.Register( self.testSpace, self.testBitFieldSet )

        self.testRegister.sizeChangeNotifier.addObserver( self.observer )


    def testDefaultValue( self ) :
        expectedValue = ''
        self.assertEqual( self.testRegister[ 'description' ], expectedValue )


    def testDataAssignmet( self ) :
        expectedValue = 'register description'

        self.assertNotEqual( expectedValue, self.testRegister[ 'description' ] )

        self.testRegister[ 'description' ] = expectedValue

        self.assertEqual( self.testRegister[ 'description' ], expectedValue )
        self.assertEqual( self.observer.updateCount, 0 )


class TestRegisterMode( unittest.TestCase ) :
    def setUp( self ) :
        self.observer = MockObserver()
        self.testBitFieldSet = rmese.ElementSet()
        self.testSpace = rmm.MemorySpace()
        self.testRegister = rmr.Register( self.testSpace, self.testBitFieldSet )

        self.testRegister.sizeChangeNotifier.addObserver( self.observer )


    def testDefaultValue( self ) :
        expectedValue = 'rw'
        self.assertEqual( self.testRegister[ 'mode' ], expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'ro'
        self.assertNotEqual( expectedValue, self.testRegister[ 'mode' ] )

        self.testRegister[ 'mode' ] = expectedValue

        self.assertEqual( self.testRegister[ 'mode' ], expectedValue )
        self.assertEqual( self.observer.updateCount, 0 )


    def testInvalidValueRaises( self ) :
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Invalid value' ) :
            self.testRegister[ 'mode' ] = 'r'


class TestRegisterName( unittest.TestCase ) :
    def setUp( self ) :
        self.observer = MockObserver()
        self.testBitFieldSet = rmese.ElementSet()
        self.testSpace = rmm.MemorySpace()
        self.testRegister = rmr.Register( self.testSpace, self.testBitFieldSet )

        self.testRegister.sizeChangeNotifier.addObserver( self.observer )


    def testDefaultValue( self ) :
        self.assertIsNone( self.testRegister[ 'name' ] )


    def testDataAssignment( self ) :
        expectedValue = 'register name'
        self.assertNotEqual( expectedValue, self.testRegister[ 'name' ] )

        self.testRegister[ 'name' ] = expectedValue

        self.assertEqual( self.testRegister[ 'name' ], expectedValue )
        self.assertEqual( self.observer.updateCount, 0 )


class TestRegisterPublic( unittest.TestCase ) :
    def setUp( self ) :
        self.observer = MockObserver()
        self.testBitFieldSet = rmese.ElementSet()
        self.testSpace = rmm.MemorySpace()
        self.testRegister = rmr.Register( self.testSpace, self.testBitFieldSet )

        self.testRegister.sizeChangeNotifier.addObserver( self.observer )


    def testDefaultValue( self ) :
        expectedValue = True
        self.assertEqual( self.testRegister[ 'public' ], expectedValue )


    def testDataAssignment( self ) :
        self.assertTrue( self.testRegister[ 'public' ] )

        self.testRegister[ 'public' ] = False

        self.assertFalse( self.testRegister[ 'public' ] )
        self.assertEqual( self.observer.updateCount, 0 )


    def testNonBoolRaises( self ) :
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Public must be specified as boolean' ) :
            self.testRegister[ 'public' ] = 'true'


class TestRegisterSummary( unittest.TestCase ) :
    def setUp( self ) :
        self.observer = MockObserver()
        self.testBitFieldSet = rmese.ElementSet()
        self.testSpace = rmm.MemorySpace()
        self.testRegister = rmr.Register( self.testSpace, self.testBitFieldSet )

        self.testRegister.sizeChangeNotifier.addObserver( self.observer )


    def testDefaultValue( self ) :
        expectedValue = ''
        self.assertEqual( self.testRegister[ 'summary' ], expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'register summary'
        self.assertNotEqual( expectedValue, self.testRegister[ 'summary' ] )

        self.testRegister[ 'summary' ] = expectedValue

        self.assertEqual( self.testRegister[ 'summary' ], expectedValue )
        self.assertEqual( self.observer.updateCount, 0 )





if __name__ == '__main__' :
    unittest.main()
