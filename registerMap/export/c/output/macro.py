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

import os

from .interface import TemplateInterface
from registerMap.export.base import TemplateBase


class MacroTemplates( TemplateInterface, TemplateBase ) :

    def __init__( self, includeDirectory, sourceDirectory, registerMapName,
                  licenseTextLines = None,
                  suffixes = list() ) :
        super().__init__( includeDirectory, sourceDirectory,
                          licenseTextLines = licenseTextLines,
                          subdir = 'macro',
                          suffixes = suffixes )

        self.macroDirectory = os.path.join( self.includeDirectory, 'macro' )
        self.registerMapName = registerMapName


    def apply( self ) :
        self.createDirectory( self.macroDirectory )

        self.__createAssertHeader()
        self.__createExternHeader()


    def __createAssertHeader( self ) :
        assertHeader = os.path.join( self.macroDirectory, 'assert.h' )

        template = self.environment.get_template( 'assert_template.h' )
        with open( assertHeader, 'w' ) as headerFile :
            text = template.render( registerMapName = self.registerMapName,
                                    licenseText = self.licenseTextLines )
            headerFile.write( text )

            self.createdFiles.append( assertHeader )


    def __createExternHeader( self ) :
        externHeader = os.path.join( self.macroDirectory, 'extern.h' )

        template = self.environment.get_template( 'extern_template.h' )
        with open( externHeader, 'w' ) as headerFile :
            text = template.render( registerMapName = self.registerMapName,
                                    licenseText = self.licenseTextLines )
            headerFile.write( text )

            self.createdFiles.append( externHeader )
