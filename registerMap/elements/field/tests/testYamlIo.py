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

import logging
import unittest

import registerMap.elements.field as rmf
from registerMap.elements.tests.mockObserver import MockObserver


log = logging.getLogger( __name__ )


class TestLoadSave( unittest.TestCase ) :
    def setUp( self ) :
        self.observer = MockObserver()
        self.testField = rmf.Field()

        self.testField.sizeChangeNotifier.addObserver( self.observer )


    def testEncodeDecode( self ) :
        self.testField[ 'description' ] = 'some description'
        self.testField[ 'name' ] = 'f1'
        self.testField[ 'public' ] = False
        self.testField[ 'size' ] = 8
        self.testField[ 'resetValue' ] = 0x5a
        self.testField[ 'summary' ] = 'a summary'

        encodedYamlData = self.testField.to_yamlData()
        log.debug( 'Encoded yaml data: ' + repr( encodedYamlData ) )
        decodedData = rmf.Field.from_yamlData( encodedYamlData )

        self.assertEqual( decodedData[ 'description' ], self.testField[ 'description' ] )
        self.assertEqual( decodedData[ 'name' ], self.testField[ 'name' ] )
        self.assertEqual( decodedData[ 'public' ], self.testField[ 'public' ] )
        self.assertEqual( decodedData[ 'resetValue' ], self.testField[ 'resetValue' ] )
        self.assertEqual( decodedData[ 'summary' ], self.testField[ 'summary' ] )


    def testOptionalDescription( self ) :
        self.testField[ 'name' ] = 'f1'
        self.testField[ 'public' ] = False
        self.testField[ 'size' ] = 8
        self.testField[ 'resetValue' ] = 0x5a
        self.testField[ 'summary' ] = 'a summary'

        encodedYamlData = self.testField.to_yamlData()
        log.debug( 'Encoded yaml data: ' + repr( encodedYamlData ) )
        decodedData = rmf.Field.from_yamlData( encodedYamlData )

        self.assertEqual( decodedData[ 'description' ], '' )


    def testOptionalSummary( self ) :
        self.testField[ 'description' ] = 'some description'
        self.testField[ 'name' ] = 'f1'
        self.testField[ 'public' ] = False
        self.testField[ 'size' ] = 8
        self.testField[ 'resetValue' ] = 0x5a

        encodedYamlData = self.testField.to_yamlData()
        log.debug( 'Encoded yaml data: ' + repr( encodedYamlData ) )
        decodedData = rmf.Field.from_yamlData( encodedYamlData )

        self.assertEqual( decodedData[ 'description' ], self.testField[ 'description' ] )
        self.assertEqual( decodedData[ 'name' ], self.testField[ 'name' ] )
        self.assertEqual( decodedData[ 'public' ], self.testField[ 'public' ] )
        self.assertEqual( decodedData[ 'resetValue' ], self.testField[ 'resetValue' ] )
        self.assertEqual( decodedData[ 'summary' ], '' )


if __name__ == '__main__' :
    unittest.main()
