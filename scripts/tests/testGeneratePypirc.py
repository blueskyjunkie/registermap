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

import argparse
import os
import unittest

from ..generatePypirc import \
    constructFilename, \
    constructLines, \
    parseArguments


class TestConstructLines( unittest.TestCase ) :
    def setUp( self ) :
        self.password = 'password'
        self.username = 'testusername'


    def testTestRepo( self ) :
        isTest = True

        expectedLines = [
            '[server-login]',
            'repository:https://test.pypi.org/legacy/',
            'username:{0}'.format( self.username ),
            'password:{0}'.format( self.password ),
            '',
        ]

        actualLines = constructLines( isTest, self.username, self.password )

        self.assertEqual( expectedLines, actualLines )


    def testOfficialRepo( self ) :
        isTest = False

        expectedLines = [
            '[server-login]',
            'username:{0}'.format( self.username ),
            'password:{0}'.format( self.password ),
            '',
        ]

        actualLines = constructLines( isTest, self.username, self.password )

        self.assertEqual( expectedLines, actualLines )


class TestConstructFilename( unittest.TestCase ) :
    def testUserFile( self ) :
        expectedFile = 'some/path'

        actualFile = constructFilename( expectedFile )

        self.assertEqual( expectedFile, actualFile )


    def testExpandedUserDir( self ) :
        userDir = '~/.pypirc'
        expectedFile = os.path.expanduser( userDir )

        actualFile = constructFilename( userDir )

        self.assertEqual( expectedFile, actualFile )


class TestParseArguments( unittest.TestCase ) :
    def setUp( self ) :
        self.defaultFile = '~/.pypirc'
        self.password = 'test-password'
        self.username = 'test-username'


    def testUsernamePassword( self ) :
        arguments = [ self.username, self.password ]

        actualArguments = parseArguments( arguments )

        self.assertEqual( self.username, actualArguments.username )
        self.assertEqual( self.password, actualArguments.password )
        self.assertFalse( actualArguments.test )
        self.assertEqual( self.defaultFile, actualArguments.file )


    def testEnableTest( self ) :
        arguments = [ '--test', self.username, self.password ]

        actualArguments = parseArguments( arguments )

        self.assertEqual( self.username, actualArguments.username )
        self.assertEqual( self.password, actualArguments.password )
        self.assertTrue( actualArguments.test )
        self.assertEqual( self.defaultFile, actualArguments.file )


    def testFile( self ) :
        expectedFilename = 'some/file'
        arguments = [ '--file', '{0}'.format( expectedFilename ), self.username, self.password ]

        actualArguments = parseArguments( arguments )

        self.assertEqual( self.username, actualArguments.username )
        self.assertEqual( self.password, actualArguments.password )
        self.assertFalse( actualArguments.test )
        self.assertEqual( expectedFilename, actualArguments.file )


if __name__ == '__main__' :
    unittest.main()
