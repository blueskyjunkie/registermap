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

import registerMap.constraints.constraints as rmc
import registerMap.elements.memory as rmm


class TestFixedAddress( unittest.TestCase ) :
    def setUp( self ) :
        self.memory = rmm.MemorySpace( )

        self.constraint = rmc.FixedAddress( self.memory )


    def testName( self ) :
        self.assertEqual( self.constraint.name, rmc.FixedAddress.name )


    def testNoneConstraintAsserts( self ) :
        with self.assertRaises( AssertionError ) :
            self.constraint.calculate( 0x14 )


    def testNonIntValueAsserts( self ) :
        with self.assertRaises( AssertionError ) :
            self.constraint.calculate( '0x14' )


class TestFixedAddressCalculation( unittest.TestCase ) :
    def setUp( self ) :
        self.memory = rmm.MemorySpace( )

        self.constraint = rmc.FixedAddress( self.memory )


    def testConstraintCalculation( self ) :
        expectedAddress = 0x12

        self.constraint.addressConstraint = expectedAddress

        actualAddress = self.constraint.calculate( 0x14 )

        self.assertEqual( actualAddress, expectedAddress )


class TestFixedAddressValidation( unittest.TestCase ) :
    def setUp( self ) :
        self.memory = rmm.MemorySpace( )

        self.constraint = rmc.FixedAddress( self.memory )


    def testNoPageRegisterPasses( self ) :
        # No page register means any address should pass
        self.constraint.addressConstraint = 0x12
        self.constraint.validate( 0x14 )


    def testFixedAddressOnPageRegisterRaises( self ) :
        self.constraint.addressConstraint = 0x12
        self.memory.pageSize = 0x13

        self.assertTrue( self.memory.isPageRegister( self.constraint.addressConstraint ) )

        with self.assertRaisesRegex( rmc.ConstraintError, '^Cannot constrain address to page register' ) :
            # This is a fixed address constraint, so any address can be passed for validation, this test is evaluating
            # value of self.constraint.addressConstraint
            self.constraint.validate( 0x14 )


    def testFixedAddressNotOnPageRegisterPasses( self ) :
        self.assertEqual( self.memory.addressBits, 32 )

        self.memory.pageSize = 0x13
        self.constraint.addressConstraint = self.memory.pageSize - 4 - 1

        self.assertFalse( self.memory.isPageRegister( self.constraint.addressConstraint ) )

        self.constraint.validate( 0x12 )


class TestFixedAddressMemoryUnitsValueProperty( unittest.TestCase ) :
    def setUp( self ) :
        self.memory = rmm.MemorySpace( )

        self.constraint = rmc.FixedAddress( self.memory )


    def testGetProperty( self ) :
        expectedValue = 14
        self.constraint.addressConstraint = expectedValue

        actualValue = self.constraint.value

        self.assertEqual( actualValue, expectedValue )


    def testSetProperty( self ) :
        self.constraint.addressConstraint = 10
        self.assertEqual( self.constraint.value, self.constraint.addressConstraint )

        expectedValue = 14
        self.constraint.value = expectedValue

        self.assertEqual( self.constraint.addressConstraint, expectedValue )


if __name__ == '__main__' :
    unittest.main( )
