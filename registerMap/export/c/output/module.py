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

from ..elements import \
    Field, \
    Module, \
    Register

from registerMap.export.base import TemplateBase
from .interface import TemplateInterface


class ModuleTemplates( TemplateInterface, TemplateBase ) :
    __MODULE_HEADER_TEMPLATE_NAME = 'module_template.h'


    def __init__( self, includeDirectory, sourceDirectory, registerMap, registerMapName, encapsulatedMemory,
                  licenseTextLines = None,
                  suffixes  = list() ) :
        super().__init__( includeDirectory, sourceDirectory,
                          licenseTextLines = licenseTextLines,
                          subdir = 'idiomatic',
                          suffixes = suffixes )

        self.encapsulatedMemory = encapsulatedMemory
        self.moduleDirectory = None
        self.registerMap = registerMap
        self.registerMapName = registerMapName


    def apply( self ) :
        self.moduleDirectory = os.path.join( self.includeDirectory, 'modules' )
        self.createDirectory( self.moduleDirectory )

        moduleElements = list( self.registerMap[ 'modules' ].values() )
        self.__createModuleFiles( self.registerMapName, self.encapsulatedMemory, moduleElements )


    def __createModuleFiles( self, registerMapName, memory, moduleElements ) :
        template = self.environment.get_template( self.__MODULE_HEADER_TEMPLATE_NAME )
        for thisModule in moduleElements :
            thisModuleFile = os.path.join( self.moduleDirectory, '{0}.h'.format( thisModule[ 'name' ] ) )

            with open( thisModuleFile, 'w' ) as sourceFile :
                text = template.render( licenseText = self.licenseTextLines,
                                        memory = memory,
                                        module = Module( thisModule, Register, Field ),
                                        registerMapName = registerMapName )
                sourceFile.write( text )

            self.createdFiles.append( thisModuleFile )
