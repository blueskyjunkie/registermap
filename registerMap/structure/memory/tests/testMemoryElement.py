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

import logging
import unittest

from ..element import MemoryElement
from ..configuration import MemoryConfiguration


log = logging.getLogger( __name__ )


class TestDefaultConstructor( unittest.TestCase ) :

    def setUp( self ) :
        self.memoryConfiguration = MemoryConfiguration()


    def testDefaultArguments( self ) :
        testElement = MemoryElement( self.memoryConfiguration )

        self.assertIsNone( testElement.sizeBits )


    def testAssignSize( self ) :
        testElement = MemoryElement( self.memoryConfiguration )

        testElement.sizeBits = 1

        self.assertEqual( 1, testElement.sizeBits )


if __name__ == '__main__' :
    unittest.main()
