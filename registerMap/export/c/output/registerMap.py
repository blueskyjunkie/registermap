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

from registerMap.export.base import TemplateBase
from .interface import TemplateInterface

from ..elements import RegisterMap


class RegisterMapTemplates( TemplateInterface, TemplateBase ) :

    def __init__( self, includeDirectory, sourceDirectory, registerMap, registerMapName, encapsulatedMemory,
                  licenseTextLines = None,
                  suffixes = list() ) :
        super().__init__( includeDirectory, sourceDirectory,
                          licenseTextLines = licenseTextLines,
                          subdir = 'idiomatic',
                          suffixes = suffixes )

        self.encapsulatedMemory = encapsulatedMemory
        self.encapsulatedRegisterMap = RegisterMap( registerMapName, registerMap )

        assert len( self.encapsulatedRegisterMap.modules ) == len( registerMap[ 'modules' ] )


    def apply( self ) :
        self.__createRegisterMapHeader( self.encapsulatedRegisterMap )
        self.__createRegisterMapSource( self.encapsulatedRegisterMap, self.encapsulatedMemory )


    def __createRegisterMapHeader( self, registerMap ) :
        registerMapHeader = os.path.join( self.includeDirectory, 'registerMap.h' )

        template = self.environment.get_template( 'registerMap_template.h' )
        with open( registerMapHeader, 'w' ) as headerFile :
            text = template.render( licenseText = self.licenseTextLines,
                                    registerMap = registerMap )
            headerFile.write( text )

            self.createdFiles.append( registerMapHeader )


    def __createRegisterMapSource( self, registerMap, memory ) :
        registerMapSource = os.path.join( self.sourceDirectory, '{0}.c'.format( registerMap.name ) )

        template = self.environment.get_template( 'registerMap_template.c' )
        with open( registerMapSource, 'w' ) as sourceFile :
            text = template.render( licenseText = self.licenseTextLines,
                                    memory = memory,
                                    registerMap = registerMap )
            sourceFile.write( text )
            self.createdFiles.append( registerMapSource )
