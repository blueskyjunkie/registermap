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

from registerMap.export.base import \
    TemplateBase, \
    TemplateInterface


class MemoryTemplatesBase( TemplateInterface, TemplateBase ) :

    def __init__( self, paths, configuration, registerMapName, encapsulatedMemory,
                  licenseTextLines = None,
                  suffixes = list() ) :
        paths.templatePackagePath = configuration[ 'template-package' ]

        super().__init__( paths,
                          licenseTextLines = licenseTextLines,
                          subdir = 'idiomatic',
                          suffixes = suffixes )

        self.configuration = configuration
        self.encapsulatedMemory = encapsulatedMemory
        self.memoryDirectory = os.path.join( self.paths.includeDirectory, 'memory' )
        self.registerMapName = registerMapName


    def apply( self ) :
        assert self.memoryDirectory is not None

        self.createDirectory( self.memoryDirectory )

        self.__createMemoryHeader()


    def __createMemoryHeader( self ) :
        targetSource = os.path.join( self.memoryDirectory, self.configuration[ 'memory' ] )

        template = self.environment.get_template( self.configuration[ 'memory-template' ] )
        with open( targetSource, 'w' ) as sourceFile :
            text = template.render( licenseText = self.licenseTextLines,
                                    memory = self.encapsulatedMemory,
                                    registerMapName = self.registerMapName )
            sourceFile.write( text )

            self.createdFiles.append( targetSource )
