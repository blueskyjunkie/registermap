#
# Copyright 2018 Russell Smiley
#
# This file is part of registermap.
#
# registermap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registermap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#

import os

from ....export.base import \
    TemplateBase, \
    TemplateInterface


class RegisterMapTemplatesBase( TemplateInterface, TemplateBase ) :

    def __init__( self, paths, configuration, encapsulatedRegisterMap,
                  licenseTextLines = None,
                  suffixes = list() ) :
        super().__init__( paths,
                          licenseTextLines = licenseTextLines,
                          subdir = 'idiomatic',
                          suffixes = suffixes )

        self.configuration = configuration
        self.encapsulatedRegisterMap = encapsulatedRegisterMap


    def apply( self ) :
        self.__createRegisterMapHeader( self.encapsulatedRegisterMap )
        self.__createRegisterMapSource( self.encapsulatedRegisterMap, self.encapsulatedRegisterMap.memory )


    def __createRegisterMapHeader( self, registermap ) :
        registermapHeader = os.path.join(self.paths.include_directory, self.configuration['registermap'])

        template = self.environment.get_template( self.configuration[ 'header-template' ] )
        with open( registermapHeader, 'w' ) as headerFile :
            text = template.render( licenseText = self.licenseTextLines,
                                    prefixPath = self.paths.includePrefix,
                                    registermap = registermap )
            headerFile.write( text )

            self.createdFiles.append( registermapHeader )


    def __createRegisterMapSource( self, registermap, memory ) :
        registermapSource = os.path.join(self.paths.source_directory,
                                          '{0}.{1}'.format(
                                              registermap.name,
                                              self.configuration[ 'source-suffix' ] ))

        template = self.environment.get_template( self.configuration[ 'source-template' ] )
        with open( registermapSource, 'w' ) as sourceFile :
            text = template.render( licenseText = self.licenseTextLines,
                                    memory = memory,
                                    prefixPath = self.paths.includePrefix,
                                    registermap = registermap )
            sourceFile.write( text )
            self.createdFiles.append( registermapSource )
