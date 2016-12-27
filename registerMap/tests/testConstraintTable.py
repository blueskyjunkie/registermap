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

import math
import unittest

import registerMap.constraint as rmc
import registerMap.event as rme
import registerMap.memory as rmm

from registerMap.tests.mockSubscriber import MockSubscriber


class MockItem :
    """
    Mock the interfaces of RegisterMap, Module, Register, BitField that are used by constraints.
    """


    def __init__( self, initialAddress, sizeValue, memory = rmm.MemorySpace( ) ) :
        self.__memory = memory


    @property
    def memory( self ) :
        return self.__memory


class TestConstraintTable( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.memory = rmm.MemorySpace( )
        self.constraints = rmc.ConstraintTable( self.memory, self.eventService )
        self.constraints._address = 0x0
        self.constraints._size = 0

        self.eventService.subscribe( self.subscriber.notify, self.constraints )


    def testQueryEmptyConstraintTableRaises( self ) :
        for thisName in rmc.constraintNames :
            with self.assertRaisesRegex( rmc.ConstraintError, '^Constraint not applied' ) :
                self.constraints[ thisName ]


    def testInvalidConstraintNameRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Not a valid constraint' ) :
            self.constraints[ 'badName' ]


    def testAddValidConstraint( self ) :
        expectedValue = 0x10
        self.constraints[ 'fixedAddress' ] = expectedValue

        self.assertEqual( self.constraints[ 'fixedAddress' ], expectedValue )
        self.assertEqual( self.subscriber.eventValue, self.constraints )


    def testAddInvalidConstraintRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Not a valid constraint' ) :
            self.constraints[ 'badName' ] = 0x10


    def testDeleteConstraint( self ) :
        constraintName = 'fixedAddress'
        expectedValue = 0x10
        self.constraints[ constraintName ] = expectedValue

        self.assertEqual( self.constraints[ constraintName ], expectedValue )
        self.assertEqual( self.subscriber.notificationCount, 1 )

        del self.constraints[ constraintName ]
        self.assertEqual( self.subscriber.notificationCount, 2 )

        with self.assertRaisesRegex( rmc.ConstraintError, '^Constraint not applied' ) :
            self.constraints[ constraintName ]


    def testTwoConstraints( self ) :
        expectedAddress = 0x10
        self.constraints[ 'alignmentMemoryUnits' ] = 4
        self.constraints[ 'fixedAddress' ] = expectedAddress
        self.assertEqual( self.subscriber.notificationCount, 2 )

        self.assertEqual( self.constraints._address, expectedAddress )


    def testAddBadFixedAddressAgainstAlignmentRaises( self ) :
        expectedAddress = 0x1
        self.constraints[ 'alignmentMemoryUnits' ] = 4
        with self.assertRaisesRegex( rmc.ConstraintError, '^Fixed address conflicts with existing' ) :
            self.constraints[ 'fixedAddress' ] = expectedAddress


    def testAddAlignmentAgainstBadFixedAddressRaises( self ) :
        expectedAddress = 0x1
        self.constraints[ 'fixedAddress' ] = expectedAddress
        with self.assertRaisesRegex( rmc.ConstraintError, '^Alignment conflicts with existing fixed address' ) :
            self.constraints[ 'alignmentMemoryUnits' ] = 4


    def testFixedAddressOnPageRegisterRaises( self ) :
        self.memory.pageSize = 128
        numberMemoryUnits = math.ceil( float( self.memory.addressBits ) / self.memory.memoryUnitBits )
        pageAddresses = [ (self.memory.pageSize - x + 0x800) for x in range( 1, (numberMemoryUnits + 1) ) ]

        for address in pageAddresses :
            with self.assertRaisesRegex( rmc.ConstraintError, '^Cannot fix address to page register' ) :
                self.constraints[ 'fixedAddress' ] = address


    def testDeleteInvalidConstraintRaises( self ) :
        constraintName = 'badName'
        with self.assertRaisesRegex( rmc.ConstraintError, '^Not a valid constraint' ) :
            del self.constraints[ constraintName ]


    def testDeleteValidConstraintNoAppliedRaises( self ) :
        constraintName = 'fixedAddress'
        with self.assertRaisesRegex( rmc.ConstraintError, '^Constraint not applied' ) :
            del self.constraints[ constraintName ]


class TestApplyFixedAddress( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.memory = rmm.MemorySpace( )
        self.constraints = rmc.ConstraintTable( self.memory, self.eventService )

        self.eventService.subscribe( self.subscriber.notify, self.constraints )


    def testFixedAddressChanges( self ) :
        expectedAddress = 0x10
        self.assertNotEqual( expectedAddress, self.constraints._address )

        self.constraints[ 'fixedAddress' ] = expectedAddress

        self.assertEqual( self.constraints._address, expectedAddress )
        self.assertTrue( isinstance( self.subscriber.event, rme.AddressChange ) )


    def testNegativeRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Fixed address must be a positive integer' ) :
            self.constraints[ 'fixedAddress' ] = -1


class TestApplyAddressAlignment( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.memory = rmm.MemorySpace( )
        self.constraints = rmc.ConstraintTable( self.memory, self.eventService )
        self.constraints._address = 0x6

        self.eventService.subscribe( self.subscriber.notify, self.constraints )


    def testAddressAlignmentChange( self ) :
        alignmentValue = 4
        expectedAddress = 0x8
        self.assertTrue( (self.constraints._address < expectedAddress) )
        self.assertTrue( (self.constraints._address % alignmentValue) != 0 )

        self.constraints[ 'alignmentMemoryUnits' ] = alignmentValue

        self.assertEqual( self.constraints._address, expectedAddress )
        self.assertTrue( isinstance( self.subscriber.event, rme.AddressChange ) )


    def testAddressAlignmentNoChange( self ) :
        alignmentValue = 3
        expectedAddress = self.constraints._address
        self.assertTrue( (self.constraints._address % alignmentValue) == 0 )

        self.constraints[ 'alignmentMemoryUnits' ] = alignmentValue

        self.assertEqual( self.constraints._address, expectedAddress )


    def testZeroRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Alignment must be a positive non-zero integer' ) :
            self.constraints[ 'alignmentMemoryUnits' ] = 0


    def testNegativeRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Alignment must be a positive non-zero integer' ) :
            self.constraints[ 'alignmentMemoryUnits' ] = -1


    def testSetMisalignedAddressGetsAligned( self ) :
        self.constraints[ 'alignmentMemoryUnits' ] = 2
        self.constraints._address = 0x7

        self.assertEqual( self.constraints._address, 0x8 )


class TestApplySize( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.memory = rmm.MemorySpace( )
        self.constraints = rmc.ConstraintTable( self.memory, self.eventService )
        self.constraints._size = 6

        self.eventService.subscribe( self.subscriber.notify, self.constraints )


    def testOverSizeRaises( self ) :
        sizeLimit = 5
        with self.assertRaisesRegex( rmc.ConstraintError, '^Size constraint exceeded' ) :
            self.constraints[ 'fixedSizeMemoryUnits' ] = sizeLimit


    def testUnderSizeOk( self ) :
        sizeLimit = 6
        self.constraints[ 'fixedSizeMemoryUnits' ] = sizeLimit
        self.assertTrue( isinstance( self.subscriber.event, rme.SizeChange ) )


    def testZeroRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Size limit must be a positive non-zero integer' ) :
            self.constraints[ 'fixedSizeMemoryUnits' ] = 0


    def testNegativeRaises( self ) :
        with self.assertRaisesRegex( rmc.ConstraintError, '^Size limit must be a positive non-zero integer' ) :
            self.constraints[ 'fixedSizeMemoryUnits' ] = -1


class TestConstraintTableLen( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.memory = rmm.MemorySpace( )
        self.constraints = rmc.ConstraintTable( self.memory, self.eventService )

        self.eventService.subscribe( self.subscriber.notify, self.constraints )


    def testEmptyEqualsZero( self ) :
        self.assertEqual( len( self.constraints ), 0 )


    def testAddOneConstraintLenEqualsOne( self ) :
        self.assertEqual( len( self.constraints ), 0 )

        self.constraints[ 'fixedAddress' ] = 0x10
        self.assertEqual( len( self.constraints ), 1 )


class TestConstraintTableConstraints( unittest.TestCase ) :
    def setUp( self ) :
        self.eventService = rme.EventService( )
        self.subscriber = MockSubscriber( )
        self.memory = rmm.MemorySpace( )
        self.constraints = rmc.ConstraintTable( self.memory, self.eventService )
        self.constraints._size = 5

        self.eventService.subscribe( self.subscriber.notify, self.constraints )


    def testFixedAddress( self ) :
        expectedAddress = 0x10
        self.assertNotEqual( expectedAddress, self.constraints._address )

        self.constraints[ 'fixedAddress' ] = expectedAddress

        self.assertEqual( self.constraints._address, expectedAddress )


    def testAlignedAddress( self ) :
        alignmentValue = 4
        expectedAddress = 0x8
        self.constraints._address = 0x7

        self.constraints[ 'alignmentMemoryUnits' ] = alignmentValue

        self.assertEqual( self.constraints._address, expectedAddress )


    def testSizeLimit( self ) :
        sizeLimit = 4
        with self.assertRaisesRegex( rmc.ConstraintError, '^Size constraint exceeded' ) :
            self.constraints[ 'fixedSizeMemoryUnits' ] = sizeLimit


if __name__ == '__main__' :
    unittest.main( )
