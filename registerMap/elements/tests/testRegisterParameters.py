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

import registerMap.elements.memory as rmm
import registerMap.elements.register as rmr


class TestParameter( unittest.TestCase ) :
    def testInitialization( self ) :
        expectedName = 'someName'
        expectedValue = 31415
        p = rmr.Parameter( expectedName, expectedValue )

        self.assertEqual( p.name, expectedName )
        self.assertEqual( p.value, expectedValue )


class TestBitFieldsParameter( unittest.TestCase ) :
    def testInitialization( self ) :
        p = rmr.BitFieldsParameter( )

        self.assertEqual( p.name, 'bitFields' )
        self.assertTrue( isinstance( p.value, rmr.collections.OrderedDict ) )


class TestConstraintsParameter( unittest.TestCase ) :
    def testInitialization( self ) :
        p = rmr.ConstraintsParameter( rmm.MemorySpace( ) )

        self.assertEqual( p.name, 'constraints' )
        self.assertTrue( isinstance( p.value, rmr.rmc.ConstraintTable ) )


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


if __name__ == '__main__' :
    unittest.main( )
