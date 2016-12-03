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


class TestBaseAddress( unittest.TestCase ) :
    def setUp( self ) :
        self.thisMap = rmp.RegisterMap( )


    def testDefaultBaseAddress( self ) :
        expectedBaseAddress = 0
        actualBaseAddress = self.thisMap.baseAddress

        self.assertTrue( isinstance( actualBaseAddress, int ) )
        self.assertEqual( actualBaseAddress, expectedBaseAddress )


    def testSetBaseAddressGoodValue( self ) :
        expectedBaseAddress = 25

        # Don't test with the default value
        self.assertNotEqual( expectedBaseAddress, self.thisMap.baseAddress )

        self.thisMap.baseAddress = expectedBaseAddress
        actualBaseAddress = self.thisMap.baseAddress

        self.assertEqual( actualBaseAddress, expectedBaseAddress )


    def testNonIntRaises( self ) :
        expectedBaseAddress = '25'

        with self.assertRaisesRegex( rmp.ConfigurationError, '^Base address must be specified as integer' ) :
            self.thisMap.baseAddress = expectedBaseAddress


    def testBaseAddressGreaterThanMemoryAddressBitsRaises( self ) :
        self.thisMap.memoryAddressBits = 4

        expectedBaseAddress = 20

        with self.assertRaisesRegex( rmp.ConfigurationError,
                                     '^Base address must be less than maximum addressable memory' ) :
            self.thisMap.baseAddress = expectedBaseAddress


class TestMaximumAddressableMemory( unittest.TestCase ) :
    def setUp( self ) :
        self.thisMap = rmp.RegisterMap( )


    def testDefaultMaximumAddressableMemory( self ) :
        expectedMaximumAddressableMemory = pow( 2, self.thisMap.memoryAddressBits )
        actualMaximumAddressableMemory = self.thisMap.maximumMemoryAddress
        self.assertEqual( actualMaximumAddressableMemory, expectedMaximumAddressableMemory )


class TestMemoryAddress( unittest.TestCase ) :
    def setUp( self ) :
        self.thisMap = rmp.RegisterMap( )


    def testDefaultMemoryAddressBits( self ) :
        expectedMemoryAddressBits = 32
        actualMemoryAddressBits = self.thisMap.memoryAddressBits

        self.assertTrue( isinstance( actualMemoryAddressBits, int ) )
        self.assertEqual( actualMemoryAddressBits, expectedMemoryAddressBits )


    def testSetGoodValue( self ) :
        expectedMemoryAddressBits = 20

        self.assertNotEqual( expectedMemoryAddressBits, self.thisMap.memoryAddressBits )

        self.thisMap.memoryAddressBits = expectedMemoryAddressBits
        actualMemoryAddressBits = self.thisMap.memoryAddressBits

        self.assertEqual( actualMemoryAddressBits, expectedMemoryAddressBits )


    def testNonIntRaises( self ) :
        expectedMemoryAddressBits = '20'

        with self.assertRaisesRegex( rmp.ConfigurationError, '^Memory address bits must be specified as integer' ) :
            self.thisMap.memoryAddressBits = expectedMemoryAddressBits


    def testSetMemoryAddressBitsLessThanBaseAddressRaises( self ) :
        self.thisMap.baseAddress = 20
        expectedMemoryAddressBits = 4

        with self.assertRaisesRegex( rmp.ConfigurationError,
                                     '^Addressable memory must be greater than the base address' ) :
            self.thisMap.memoryAddressBits = expectedMemoryAddressBits


class TestMemoryUnit( unittest.TestCase ) :
    def setUp( self ) :
        self.thisMap = rmp.RegisterMap( )


    def testDefaultMemoryUnitBits( self ) :
        expectedMemoryUnitBits = 8
        actualMemoryUnitBits = self.thisMap.memoryUnitBits

        self.assertTrue( isinstance( actualMemoryUnitBits, int ) )
        self.assertEqual( actualMemoryUnitBits, expectedMemoryUnitBits )


class TestPageSize( unittest.TestCase ) :
    def setUp( self ) :
        self.thisMap = rmp.RegisterMap( )


    def testDefaultPageSize( self ) :
        actualPageSize = self.thisMap.pageSize

        self.assertIsNone( actualPageSize )


    def testPageSizeAssignment( self ) :
        expectedPageSize = 128

        self.assertNotEqual( expectedPageSize, self.thisMap.pageSize )

        self.thisMap.pageSize = expectedPageSize
        actualPageSize = self.thisMap.pageSize

        self.assertEqual( actualPageSize, expectedPageSize )


    def testNonIntRaises( self ) :
        with self.assertRaisesRegex( rmp.ConfigurationError, '^Page size must be specified as integer' ) :
            self.thisMap.pageSize = '5'


    def testNoneOkay( self ) :
        self.thisMap.pageSize = None

        self.assertIsNone( self.thisMap.pageSize )


    def testPageSizeLessThanMemoryAddressRaises( self ) :
        expectedPageSize = 3

        self.assertEqual( self.thisMap.memoryUnitBits, 8 )
        self.assertEqual( self.thisMap.memoryAddressBits, 32 )

        with self.assertRaisesRegex( rmp.ConfigurationError, '^Bad page size' ) :
            self.thisMap.pageSize = expectedPageSize


class TestRegisterMapModules( unittest.TestCase ) :
    def setUp( self ) :
        self.thisMap = rmp.RegisterMap( )


    def testDefaultModules( self ) :
        self.assertTrue( isinstance( self.thisMap.modules, dict ) )
        self.assertEqual( len( self.thisMap.modules ), 0 )


if __name__ == '__main__' :
    unittest.main( )
