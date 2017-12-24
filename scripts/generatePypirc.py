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
import logging
import os
import sys


log = logging.getLogger( __name__ )


def parseArguments( commandArguments ) :
    parser = argparse.ArgumentParser()

    parser.add_argument( 'username',
                         type = str,
                         help = 'Username of account to access PyPi repository' )
    parser.add_argument( 'password',
                         type = str,
                         help = 'Password of account to access PyPi repository' )
    parser.add_argument( '--test',
                         action = 'store_true',
                         default = False,
                         help = 'enable the PyPi test repository' )
    parser.add_argument( '--file',
                         default = '~/.pypirc',
                         type = str,
                         help = 'File to store PyPi credentials' )

    userArguments = parser.parse_args( commandArguments )

    return userArguments


def constructLines( isTest, username, password ) :
    lines = [
        '[server-login]',
    ]

    # Put the repository line immediately after the [server-login] line.
    if isTest :
        log.info( 'Uploading to test repository' )
        lines.append( 'repository:https://test.pypi.org/legacy/' )
    else :
        log.info( 'Uploading to official repository' )

    lines.append('username:{0}'.format( username ))
    lines.append('password:{0}'.format( password ))

    lines.append( '' )

    return lines


def constructFilename( userFilename ) :
    assert userFilename is not None

    resolvedFile = os.path.expanduser( userFilename )

    log.info( 'pypirc file: {0}'.format( resolvedFile ) )

    return resolvedFile


def main( userArguments ) :
    lines = constructLines( userArguments.test,
                            userArguments.username,
                            userArguments.password )

    filename = constructFilename( userArguments.file )

    with open( filename, 'w' ) as thisFile :
        for thisLine in lines :
            thisFile.write( '{0}\n'.format( thisLine ) )


if __name__ == '__main__' :
    userArguments = parseArguments( sys.argv[ 1 : ] )
    main( userArguments )
