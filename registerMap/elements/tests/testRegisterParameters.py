#
# Copyright 2017 Russell Smiley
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

import registerMap.elements.bitfield as rmb
import registerMap.elements.memory as rmm
import registerMap.elements.register as rmr


class TestParameter( unittest.TestCase ) :
    def testInitialization( self ) :
        expectedName = 'someName'
        expectedValue = 31415
        p = rmr.Parameter( expectedName, expectedValue )

        self.assertEqual( p.name, expectedName )
        self.assertEqual( p.value, expectedValue )


    def testToYamlData( self ) :
        expectedName = 'someName'
        expectedValue = 31415
        p = rmr.Parameter( expectedName, expectedValue )

        expectedYamlData = { expectedName : expectedValue }
        actualYamlData = p.to_yamlData( )

        self.assertEqual( actualYamlData, expectedYamlData )


    def testFromGoodYamlData( self ) :
        expectedName = 'someName'
        expectedValue = 31415
        yamlData = { expectedName : expectedValue }

        actualParameter = rmr.Parameter.from_yamlData( yamlData, expectedName )

        self.assertEqual( actualParameter.name, expectedName )
        self.assertEqual( actualParameter.value, expectedValue )


    def testFromBadYamlDataRaises( self ) :
        expectedName = 'someName'
        expectedValue = 31415
        yamlData = { 'badname' : expectedValue }

        with self.assertRaisesRegex( rmr.ParseError, '^Parameter is not in yaml data' ) :
            rmr.Parameter.from_yamlData( yamlData, expectedName )


    def testOptionalFromYamlDataNoRaise( self ) :
        expectedName = 'someName'
        expectedValue = 31415
        yamlData = { 'othername' : expectedValue }

        actualParameter = rmr.Parameter.from_yamlData( yamlData, expectedName,
                                                       optional = True )

        self.assertEqual( actualParameter.name, expectedName )
        self.assertIsNone( actualParameter.value )


class TestBitFieldsParameter( unittest.TestCase ) :
    def testInitialization( self ) :
        p = rmr.BitFieldsParameter( )

        self.assertEqual( p.name, 'bitFields' )
        self.assertTrue( isinstance( p.value, rmr.collections.OrderedDict ) )


    def testEmptyBitFieldsToYamlData( self ) :
        p = rmr.BitFieldsParameter( )

        expectedYamlData = { 'bitFields' : list( ) }
        actualYamlData = p.to_yamlData( )

        self.assertEqual( actualYamlData, expectedYamlData )


    def testSingleBitFieldToYamlData( self ) :
        p = rmr.BitFieldsParameter( )
        p.value[ 'f1' ] = self.createBitField( 'f1', [ 3, 5 ] )

        expectedYamlData = { 'bitFields' : [
            p.value[ 'f1' ].to_yamlData( )
        ] }
        actualYamlData = p.to_yamlData( )

        self.assertEqual( actualYamlData, expectedYamlData )


    def testMultipleBitFieldToYamlData( self ) :
        p = rmr.BitFieldsParameter( )
        p.value[ 'f1' ] = self.createBitField( 'f1', [ 3, 5 ] )
        p.value[ 'f2' ] = self.createBitField( 'f2', [ 6, 6 ] )

        expectedYamlData = { 'bitFields' : [
            p.value[ 'f1' ].to_yamlData( ),
            p.value[ 'f2' ].to_yamlData( )
        ] }
        actualYamlData = p.to_yamlData( )

        self.assertEqual( actualYamlData, expectedYamlData )


    def createBitField( self, name, bitRange ) :
        b = rmb.BitField( )
        b[ 'name' ] = name
        b[ 'bitRange' ].value = bitRange

        return b


    def testFromGoodYamlData( self ) :
        p = rmr.BitFieldsParameter( )
        p.value[ 'f1' ] = self.createBitField( 'f1', [ 3, 5 ] )
        p.value[ 'f2' ] = self.createBitField( 'f2', [ 6, 6 ] )

        yamlData = p.to_yamlData( )
        gp = rmr.BitFieldsParameter.from_yamlData( yamlData )

        self.assertEqual( gp.value[ 'f1' ][ 'name' ], 'f1' )
        self.assertEqual( gp.value[ 'f1' ][ 'bitRange' ].value, [ 3, 5 ] )
        self.assertEqual( gp.value[ 'f2' ][ 'name' ], 'f2' )
        self.assertEqual( gp.value[ 'f2' ][ 'bitRange' ].value, [ 6, 6 ] )


    def testOptionalYamlData( self ) :
        yamlData = { 'mode' : 'ro' }
        gp = rmr.BitFieldsParameter.from_yamlData( yamlData,
                                                   optional = True )


class TestConstraintsParameter( unittest.TestCase ) :
    def setUp( self ) :
        self.testMemory = rmm.MemorySpace( )


    def testInitialization( self ) :
        p = rmr.ConstraintsParameter( self.testMemory )

        self.assertEqual( p.name, 'constraints' )
        self.assertTrue( isinstance( p.value, rmr.rmc.ConstraintTable ) )


    def testToYamlData( self ) :
        p = rmr.ConstraintsParameter( self.testMemory )

        p.value[ 'fixedAddress' ] = 0x10
        p.value[ 'fixedSizeMemoryUnits' ] = 5
        p.value[ 'alignmentMemoryUnits' ] = 2
        expectedYamlData = { 'constraints' : { 'fixedAddress' : 0x10,
                                               'fixedSizeMemoryUnits' : 5,
                                               'alignmentMemoryUnits' : 2 } }
        actualYamlData = p.to_yamlData( )

        self.assertEqual( actualYamlData, expectedYamlData )


    def testFromGoodYamlData( self ) :
        p = rmr.ConstraintsParameter( self.testMemory )

        p.value[ 'fixedAddress' ] = 0x10
        p.value[ 'fixedSizeMemoryUnits' ] = 5
        p.value[ 'alignmentMemoryUnits' ] = 2

        yamlData = p.to_yamlData( )
        generatedParameter = rmr.ConstraintsParameter.from_yamlData( yamlData, self.testMemory )

        self.assertEqual( p.value[ 'fixedAddress' ], generatedParameter.value[ 'fixedAddress' ] )
        self.assertEqual( p.value[ 'fixedSizeMemoryUnits' ], generatedParameter.value[ 'fixedSizeMemoryUnits' ] )
        self.assertEqual( p.value[ 'alignmentMemoryUnits' ], generatedParameter.value[ 'alignmentMemoryUnits' ] )


    def testGoodDataWithOtherParameter( self ) :
        p = rmr.ConstraintsParameter( self.testMemory )

        p.value[ 'fixedAddress' ] = 0x10
        p.value[ 'fixedSizeMemoryUnits' ] = 5
        p.value[ 'alignmentMemoryUnits' ] = 2

        yamlData = p.to_yamlData( )
        yamlData[ 'mode' ] = 'ro'
        generatedParameter = rmr.ConstraintsParameter.from_yamlData( yamlData, self.testMemory )

        self.assertEqual( p.value[ 'fixedAddress' ], generatedParameter.value[ 'fixedAddress' ] )
        self.assertEqual( p.value[ 'fixedSizeMemoryUnits' ], generatedParameter.value[ 'fixedSizeMemoryUnits' ] )
        self.assertEqual( p.value[ 'alignmentMemoryUnits' ], generatedParameter.value[ 'alignmentMemoryUnits' ] )


    def testBadYamlDataRaises( self ) :
        yamlData = { 'mode' : 'ro' }

        with self.assertRaisesRegex( rmr.ParseError, '^Yaml data does not specify constraints' ) :
            rmr.ConstraintsParameter.from_yamlData( yamlData, self.testMemory )


    def testOptionalYamlData( self ) :
        yamlData = { 'mode' : 'ro' }
        generatedParameter = rmr.ConstraintsParameter.from_yamlData( yamlData, self.testMemory,
                                                                     optional = True )
        self.assertEqual( len( generatedParameter.value ), 0 )


class TestModeParameter( unittest.TestCase ) :
    def testInitialization( self ) :
        expectedName = 'mode'
        expectedValue = 'rw'
        p = rmr.ModeParameter( expectedValue )

        self.assertEqual( p.name, expectedName )
        self.assertEqual( p.value, expectedValue )


    def testInitializationBadValueRaises( self ) :
        badValue = 'badValue'
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Invalid value' ) :
            rmr.ModeParameter( badValue )


    def testGoodValueInitializationNoRaise( self ) :
        for value in rmr.ModeParameter.validModes :
            rmr.ModeParameter( value )


    def testValidateBadValueRaises( self ) :
        p = rmr.ModeParameter( 'rw' )

        badValue = 'badValue'
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Invalid value' ) :
            p.validate( badValue )


    def testToYamlData( self ) :
        expectedValue = 'ro'
        p = rmr.ModeParameter( expectedValue )

        expectedYamlData = { 'mode' : expectedValue }
        actualYamlData = p.to_yamlData( )

        self.assertEqual( actualYamlData, expectedYamlData )


    def testFromGoodYamlData( self ) :
        expectedValue = 'ro'
        yamlData = { 'mode' : expectedValue }

        p = rmr.ModeParameter.from_yamlData( yamlData )

        self.assertEqual( p.name, 'mode' )
        self.assertEqual( p.value, expectedValue )


    def testBadYamlDataRaises( self ) :
        yamlData = { 'mode' : 'badvalue' }

        with self.assertRaisesRegex( rmr.ConfigurationError, '^Invalid value' ) :
            rmr.ModeParameter.from_yamlData( yamlData )


    def testOptionalYamlData( self ) :
        yamlData = { 'public' : True }

        p = rmr.ModeParameter.from_yamlData( yamlData,
                                             optional = True )

        self.assertEqual( p.name, 'mode' )
        self.assertEqual( p.value, 'rw' )


class TestPublicParameter( unittest.TestCase ) :
    def testInitialization( self ) :
        expectedName = 'public'
        expectedValue = True
        p = rmr.PublicParameter( expectedValue )

        self.assertEqual( p.name, expectedName )
        self.assertEqual( p.value, expectedValue )


    def testInitializationBadValueRaises( self ) :
        badValue = 1
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Public must be specified as boolean' ) :
            rmr.PublicParameter( badValue )


    def testValidateBadValueRaises( self ) :
        p = rmr.PublicParameter( False )

        badValue = 1
        with self.assertRaisesRegex( rmr.ConfigurationError, '^Public must be specified as boolean' ) :
            p.validate( badValue )


    def testToYamlData( self ) :
        expectedValue = True
        p = rmr.PublicParameter( expectedValue )

        expectedYamlData = { 'public' : expectedValue }
        actualYamlData = p.to_yamlData( )

        self.assertEqual( actualYamlData, expectedYamlData )


    def testFromGoodYamlData( self ) :
        expectedValues = [ True, False ]

        for expectedValue in expectedValues :
            yamlData = { 'public' : expectedValue }

            p = rmr.PublicParameter.from_yamlData( yamlData )

            self.assertEqual( p.name, 'public' )
            self.assertEqual( p.value, expectedValue )


    def testBadYamlDataRaises( self ) :
        yamlData = { 'public' : 'true' }

        with self.assertRaisesRegex( rmr.ConfigurationError, '^Public must be specified as boolean' ) :
            rmr.PublicParameter.from_yamlData( yamlData )


    def testOptionalYamlData( self ) :
        expectedValue = True

        yamlData = { 'other' : 'somevalue' }

        p = rmr.PublicParameter.from_yamlData( yamlData,
                                               optional = True )

        self.assertEqual( p.name, 'public' )
        self.assertEqual( p.value, expectedValue )


if __name__ == '__main__' :
    unittest.main( )
