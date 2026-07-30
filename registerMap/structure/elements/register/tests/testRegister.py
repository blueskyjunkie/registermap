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

import logging
import unittest.mock

from registerMap.structure.set import SetCollection
from registerMap.structure.memory import MemoryConfiguration

from ..register import Register

from .commonTests import \
    copyCommonClasses


log = logging.getLogger( __name__ )


# Bind renamed copies of the common Register/RegisterInstance mixin test
# cases into this module's namespace so that standard class-based test
# discovery (pytest, unittest) finds and runs them directly. Previously this
# was done via the load_tests protocol, which nosetests didn't actually
# honour (it only ran load_tests itself as a single no-op test), so none of
# these common test cases were ever actually being executed.
for _commonTestCase in copyCommonClasses( Register.__name__ ) :
    _commonTestCase.RegisterType = Register
    globals()[ _commonTestCase.__name__ ] = _commonTestCase
del _commonTestCase


class TestFieldParametersProperty( unittest.TestCase ) :

    def setUp( self ) :
        self.mock_memoryConfiguration = MemoryConfiguration()
        self.mock_set = SetCollection()

        self.elementUnderTest = Register( self.mock_memoryConfiguration, self.mock_set )


    def testDefaultCoreParametersProperty( self ) :
        expectedValue = {
            'constraints': self.elementUnderTest['constraints'],
            'description' : '',
            'fields':self.elementUnderTest['fields'],
            'global' : True,
            'mode':'rw',
            'name' : None,
            'public': True,
            'summary' : '',
        }

        actualValue = self.elementUnderTest.coreParameters

        self.assertEqual( expectedValue, actualValue )


    def testDefaultUserParametersProperty( self ) :
        expectedValue = dict()

        actualValue = self.elementUnderTest.userParameters

        self.assertEqual( expectedValue, actualValue )


    def testUserParametersProperty( self ) :
        expectedValue = {
            'someValue' : 123,
        }

        self.elementUnderTest[ 'someValue' ] = 123

        actualValue = self.elementUnderTest.userParameters

        self.assertEqual( expectedValue, actualValue )
