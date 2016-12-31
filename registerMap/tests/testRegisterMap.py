"""
Unit tests for RegisterMap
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

import unittest

import registerMap.registerMap as rmp

from registerMap.elements.tests.mockObserver import MockObserver


class TestDefaultModuleInstantiation( unittest.TestCase ) :
    def setUp( self ) :
        self.thisMap = rmp.RegisterMap( )


    def testDefaultValues( self ) :
        self.assertIsNone( self.thisMap.spanMemoryUnits )
        self.assertEqual( self.thisMap.assignedMemoryUnits, 0 )


class TestBaseAddress( unittest.TestCase ) :
    def setUp( self ) :
        self.thisMap = rmp.RegisterMap( )


    def testDefaultBaseAddress( self ) :
        expectedBaseAddress = 0
        actualBaseAddress = self.thisMap.memory.baseAddress

        self.assertTrue( isinstance( actualBaseAddress, int ) )
        self.assertEqual( actualBaseAddress, expectedBaseAddress )


    def testSetBaseAddressGoodValue( self ) :
        expectedBaseAddress = 25

        # Don't test with the default value
        self.assertNotEqual( expectedBaseAddress, self.thisMap.memory.baseAddress )

        self.thisMap.memory.baseAddress = expectedBaseAddress
        actualBaseAddress = self.thisMap.memory.baseAddress

        self.assertEqual( actualBaseAddress, expectedBaseAddress )


class TestMemoryAddress( unittest.TestCase ) :
    def setUp( self ) :
        self.thisMap = rmp.RegisterMap( )


    def testDefaultMemoryAddressBits( self ) :
        expectedMemoryAddressBits = 32
        actualMemoryAddressBits = self.thisMap.memory.addressBits

        self.assertTrue( isinstance( actualMemoryAddressBits, int ) )
        self.assertEqual( actualMemoryAddressBits, expectedMemoryAddressBits )


    def testSetGoodValue( self ) :
        expectedMemoryAddressBits = 20

        self.assertNotEqual( expectedMemoryAddressBits, self.thisMap.memory.addressBits )

        self.thisMap.memory.addressBits = expectedMemoryAddressBits
        actualMemoryAddressBits = self.thisMap.memory.addressBits

        self.assertEqual( actualMemoryAddressBits, expectedMemoryAddressBits )


class TestMemoryUnit( unittest.TestCase ) :
    def setUp( self ) :
        self.thisMap = rmp.RegisterMap( )


    def testDefaultMemoryUnitBits( self ) :
        expectedMemoryUnitBits = 8
        actualMemoryUnitBits = self.thisMap.memory.memoryUnitBits

        self.assertTrue( isinstance( actualMemoryUnitBits, int ) )
        self.assertEqual( actualMemoryUnitBits, expectedMemoryUnitBits )


class TestPageSize( unittest.TestCase ) :
    def setUp( self ) :
        self.thisMap = rmp.RegisterMap( )


    def testDefaultPageSize( self ) :
        actualPageSize = self.thisMap.memory.pageSize

        self.assertIsNone( actualPageSize )


    def testPageSizeAssignment( self ) :
        expectedPageSize = 128

        self.assertNotEqual( expectedPageSize, self.thisMap.memory.pageSize )

        self.thisMap.memory.pageSize = expectedPageSize
        actualPageSize = self.thisMap.memory.pageSize

        self.assertEqual( actualPageSize, expectedPageSize )


class TestRegisterMapModules( unittest.TestCase ) :
    def setUp( self ) :
        self.thisMap = rmp.RegisterMap( )


    def testDefaultModules( self ) :
        self.assertTrue( isinstance( self.thisMap[ 'modules' ], dict ) )
        self.assertEqual( len( self.thisMap[ 'modules' ] ), 0 )


if __name__ == '__main__' :
    unittest.main( )
