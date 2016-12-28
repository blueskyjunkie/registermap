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

import registerMap.event as rme
import registerMap.memory as rmm
import registerMap.register as rmr

from registerMap.tests.mockSubscriber import MockSubscriber


log = logging.getLogger( __name__ )


class MockPreviousRegister :
    def __init__( self, eventService,
                  endAddress = None ) :
        self.__endAddress = endAddress
        self.__eventService = eventService


    @property
    def endAddress( self ) :
        return self.__endAddress


    @endAddress.setter
    def endAddress( self, value ) :
        self.__endAddress = value
        self.__eventService.notify( rme.SizeChange( self ) )


class TestRegisterAddress( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.previousRegister = MockPreviousRegister( self.eventService,
                                                      endAddress = 0x10 )
        self.subscriber = MockSubscriber( )
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace, self.eventService )

        self.testRegister.previousRegister = self.previousRegister

        self.eventService.subscribe( self.subscriber.notify, self.testRegister[ 'constraints' ] )


    def testDefaultValue( self ) :
        testRegister = rmr.Register( self.testSpace, self.eventService )
        self.assertIsNone( testRegister.address )


    def testFixedAddress( self ) :
        expectedValue = 0x15

        self.assertGreater( expectedValue, self.previousRegister.endAddress )

        self.assertNotEqual( self.testRegister.address, expectedValue )

        self.testRegister[ 'constraints' ][ 'fixedAddress' ] = expectedValue

        self.assertEqual( self.testRegister.address, expectedValue )
        self.assertEqual( self.subscriber.eventValue, self.testRegister[ 'constraints' ] )


    def testAlignedAddress( self ) :
        alignmentValue = 2
        expectedValue = self.previousRegister.endAddress + 2

        self.assertEqual( (expectedValue % alignmentValue), 0 )
        self.assertLess( self.testRegister.address, expectedValue )

        self.testRegister[ 'constraints' ][ 'alignmentMemoryUnits' ] = alignmentValue

        self.assertEqual( self.testRegister.address, expectedValue )
        self.assertEqual( self.subscriber.eventValue, self.testRegister[ 'constraints' ] )


class TestRegisterBitFields( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace, self.eventService )

        self.eventService.subscribe( self.subscriber.notify, self.testRegister )


    def testDefaultValue( self ) :
        self.assertEqual( self.testRegister[ 'bitFields' ], collections.OrderedDict( ) )


    def testAddBitField( self ) :
        expectedName = 'bitFieldName'
        expectedBitRange = [ 0, 4 ]
        self.assertEqual( len( self.testRegister[ 'bitFields' ] ), 0 )

        returnValue = self.testRegister.addBitField( expectedName, expectedBitRange )

        self.assertEqual( len( self.testRegister[ 'bitFields' ] ), 1 )
        self.assertEqual( self.testRegister[ 'bitFields' ][ expectedName ][ 'name' ], expectedName )
        self.assertEqual( self.testRegister[ 'bitFields' ][ expectedName ][ 'bitRange' ], expectedBitRange )

        self.assertEqual( self.subscriber.eventValue, self.testRegister )

        # addBitField returns the created BitField object
        self.assertEqual( returnValue, self.testRegister[ 'bitFields' ][ expectedName ] )


    def testMultipleBitFields( self ) :
        self.assertEqual( self.testRegister.memory.memoryUnitBits, 8 )

        expectedFieldParameters = { 'field1' : [ 0, 2 ],
                                    'field2' : [ 3, 6 ],
                                    'field3' : [ 7, 7 ] }

        for name, bitRange in expectedFieldParameters.items( ) :
            self.testRegister.addBitField( name, bitRange )

        self.assertEqual( len( self.testRegister[ 'bitFields' ] ), len( expectedFieldParameters ) )

        for name, bitRange in expectedFieldParameters.items( ) :
            self.assertEqual( self.testRegister[ 'bitFields' ][ name ][ 'name' ],
                              name )
            self.assertEqual( self.testRegister[ 'bitFields' ][ name ][ 'bitRange' ],
                              bitRange )


    def testAddDuplicateNameRaises( self ) :
        expectedName = 'bitFieldName'
        expectedBitRange = [ 0, 4 ]
        self.testRegister.addBitField( expectedName, expectedBitRange )

        self.assertEqual( len( self.testRegister[ 'bitFields' ] ), 1 )
        self.assertEqual( self.testRegister[ 'bitFields' ][ expectedName ][ 'name' ], expectedName )
        self.assertEqual( self.testRegister[ 'bitFields' ][ expectedName ][ 'bitRange' ], expectedBitRange )

        with self.assertRaisesRegex( rmr.ConfigurationError, '^Created bit field names must be unique' ) :
            self.testRegister.addBitField( expectedName, [ 5, 7 ] )


    def testMultipleBitFieldsAddedToArbitrarySizeWithoutConstraint( self ) :
        self.assertEqual( self.testRegister.memory.memoryUnitBits, 8 )
        self.assertEqual( len( self.testRegister[ 'bitFields' ] ), 0 )

        self.testRegister.addBitField( 'testField1', [ 0, 3 ] )
        self.testRegister.addBitField( 'testField2', [ 4, 10 ] )
        self.testRegister.addBitField( 'testField3', [ 11, 25 ] )

        self.assertEqual( self.testRegister.sizeMemoryUnits, 4 )


    def testOverlappingBitRangeRaises( self ) :
        self.testRegister.addBitField( 'field1', [ 0, 5 ] )
        self.assertEqual( len( self.testRegister[ 'bitFields' ] ), 1 )

        with self.assertRaisesRegex( rmr.ConfigurationError, '^Cannot have overlapping bit fields' ) :
            self.testRegister.addBitField( 'field2', [ 5, 6 ] )


class TestRegisterSize( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace, self.eventService )

        self.eventService.subscribe( self.subscriber.notify, self.testRegister )


    def testDefaultValue( self ) :
        # A register with no bit fields must allocate one memory unit for itself.
        self.assertEqual( self.testRegister.sizeMemoryUnits, 1 )


    def testCorrectSizeForBitFieldsAdded( self ) :
        self.assertEqual( self.testSpace.memoryUnitBits, 8 )

        self.testRegister.addBitField( 'f1', [ 0, 7 ] )
        self.testRegister.addBitField( 'f2', [ 8, 10 ] )

        self.assertEqual( self.testRegister.sizeMemoryUnits, 2 )

        self.assertEqual( self.subscriber.eventValue, self.testRegister )


    def testCorrectSizeForNonContiguousBitFieldsAdded( self ) :
        self.assertEqual( self.testSpace.memoryUnitBits, 8 )

        self.testRegister.addBitField( 'f1', [ 0, 3 ] )
        self.testRegister.addBitField( 'f2', [ 9, 10 ] )

        self.assertEqual( self.testRegister.sizeMemoryUnits, 2 )

        self.assertEqual( self.subscriber.eventValue, self.testRegister )


    def testFixedSizeExceededAddBitfieldRaises( self ) :
        self.assertEqual( self.testSpace.memoryUnitBits, 8 )

        self.testRegister[ 'constraints' ][ 'fixedSizeMemoryUnits' ] = 1
        self.testRegister.addBitField( 'f1', [ 0, 6 ] )
        with self.assertRaisesRegex( rmr.ConstraintError, '^Fixed size exceeded' ) :
            self.testRegister.addBitField( 'f2', [ 8, 10 ] )


    def testChangedBitFieldRangeOverSizeRaises( self ) :
        self.assertEqual( self.testSpace.memoryUnitBits, 8 )
        self.testRegister[ 'constraints' ][ 'fixedSizeMemoryUnits' ] = 1
        self.testRegister.addBitField( 'f1', [ 0, 6 ] )

        with self.assertRaisesRegex( rmr.ConstraintError, '^Fixed size exceeded' ) :
            self.testRegister[ 'bitFields' ][ 'f1' ][ 'bitRange' ].value = [ 0, 10 ]


    def testFixedSizeConstraintReportsAsSize( self ) :
        self.assertEqual( self.testSpace.memoryUnitBits, 8 )

        expectedSize = 2
        self.testRegister[ 'constraints' ][ 'fixedSizeMemoryUnits' ] = expectedSize
        self.testRegister.addBitField( 'f1', [ 0, 6 ] )

        self.assertEqual( self.testRegister.sizeMemoryUnits, expectedSize )


    def testFixedSizeConstraintReportsAsSize( self ) :
        self.assertEqual( self.testSpace.memoryUnitBits, 8 )

        self.testRegister[ 'constraints' ][ 'fixedSizeMemoryUnits' ] = 2
        self.testRegister.addBitField( 'f1', [ 0, 6 ] )

        self.assertEqual( self.testRegister.sizeMemoryUnits, 2 )


class TestRegisterDescription( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace, self.eventService )

        self.eventService.subscribe( self.subscriber.notify, self.testRegister )


    def testDefaultValue( self ) :
        expectedValue = ''
        self.assertEqual( self.testRegister[ 'description' ], expectedValue )


    def testDataAssignmet( self ) :
        expectedValue = 'register description'

        self.assertNotEqual( expectedValue, self.testRegister[ 'description' ] )

        self.testRegister[ 'description' ] = expectedValue

        self.assertEqual( self.testRegister[ 'description' ], expectedValue )

        self.assertEqual( self.subscriber.eventValue, self.testRegister )


class TestRegisterMode( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace, self.eventService )

        self.eventService.subscribe( self.subscriber.notify, self.testRegister )


    def testDefaultValue( self ) :
        expectedValue = 'rw'
        self.assertEqual( self.testRegister[ 'mode' ], expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'ro'
        self.assertNotEqual( expectedValue, self.testRegister[ 'mode' ] )

        self.testRegister[ 'mode' ] = expectedValue

        self.assertEqual( self.testRegister[ 'mode' ], expectedValue )

        self.assertEqual( self.subscriber.eventValue, self.testRegister )


    def testInvalidValueRaises( self ) :
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Invalid value' ) :
            self.testRegister[ 'mode' ] = 'r'


class TestRegisterName( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace, self.eventService )

        self.eventService.subscribe( self.subscriber.notify, self.testRegister )


    def testDefaultValue( self ) :
        self.assertIsNone( self.testRegister[ 'name' ] )


    def testDataAssignment( self ) :
        expectedValue = 'register name'
        self.assertNotEqual( expectedValue, self.testRegister[ 'name' ] )

        self.testRegister[ 'name' ] = expectedValue

        self.assertEqual( self.testRegister[ 'name' ], expectedValue )

        self.assertEqual( self.subscriber.eventValue, self.testRegister )


class TestRegisterPreviousRegister( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace, self.eventService )

        self.eventService.subscribe( self.subscriber.notify, self.testRegister )


    def testDefaultValue( self ) :
        self.assertIsNone( self.testRegister.previousRegister )


    def testPreviousRegisterAssign( self ) :
        expectedValue = 0x10
        self.testRegister.previousRegister = MockPreviousRegister( self.eventService,
                                                                   endAddress = (expectedValue - 1) )

        self.assertEqual( self.testRegister.address, expectedValue )


    def testUnassignedPreviousRegisterNoneAddress( self ) :
        fixedAddress = 0x10
        self.testRegister[ 'constraints' ][ 'fixedAddress' ] = fixedAddress

        self.assertEqual( self.testRegister.address, fixedAddress )


    def testUnassignedEndAddress( self ) :
        self.testRegister.previousRegister = MockPreviousRegister( self.eventService )

        actualAddress = self.testRegister.address
        self.assertIsNone( actualAddress )


    def testAssignPreviousRegisterEndAddress( self ) :
        self.testRegister.previousRegister = MockPreviousRegister( self.eventService )

        self.assertIsNone( self.testRegister.address )

        expectedAddress = 0x10
        self.testRegister.previousRegister.endAddress = expectedAddress - 1

        actualAddress = self.testRegister.address
        self.assertEqual( actualAddress, expectedAddress )


class TestRegisterPublic( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace, self.eventService )

        self.eventService.subscribe( self.subscriber.notify, self.testRegister )


    def testDefaultValue( self ) :
        expectedValue = True
        self.assertEqual( self.testRegister[ 'public' ], expectedValue )

        self.eventService.subscribe( self.subscriber.notify, self.testRegister )


    def testDataAssignment( self ) :
        self.assertTrue( self.testRegister[ 'public' ] )

        self.testRegister[ 'public' ] = False

        self.assertFalse( self.testRegister[ 'public' ] )
        self.assertEqual( self.subscriber.eventValue, self.testRegister )


    def testNonBoolRaises( self ) :
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Public must be specified as boolean' ) :
            self.testRegister[ 'public' ] = 'true'


class TestRegisterSummary( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.testSpace = rmm.MemorySpace( )
        self.testRegister = rmr.Register( self.testSpace, self.eventService )

        self.eventService.subscribe( self.subscriber.notify, self.testRegister )


    def testDefaultValue( self ) :
        expectedValue = ''
        self.assertEqual( self.testRegister[ 'summary' ], expectedValue )


    def testDataAssignment( self ) :
        expectedValue = 'register summary'
        self.assertNotEqual( expectedValue, self.testRegister[ 'summary' ] )

        self.testRegister[ 'summary' ] = expectedValue

        self.assertEqual( self.testRegister[ 'summary' ], expectedValue )

        self.assertEqual( self.subscriber.eventValue, self.testRegister )


if __name__ == '__main__' :
    unittest.main( )
