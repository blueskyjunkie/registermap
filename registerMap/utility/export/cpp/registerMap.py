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

import jinja2
import logging
import os

from ..base import \
    OutputBase, \
    RegisterMapBase

from .field import Field
from .memory import Memory
from .module import \
    Module, \
    outputModule
from .register import Register


log = logging.getLogger( __name__ )


class RegisterMap( RegisterMapBase ) :
    def __init__( self, registerMapName, registerMap ) :
        super().__init__( registerMapName, registerMap, Module, Register, Field )


class Output( OutputBase ) :
    def __init__( self, outputDirectory,
                  licenseTextLines = list() ) :
        super().__init__( outputDirectory,
                          licenseTextLines = licenseTextLines )

        self.includePath = None
        self.memoryDirectory = None
        self.moduleDirectory = None
        self.sourceDirectory = None
        self.templateDirectory = None

        self.__constructTemplateDirectoryPath()

        self.__environment = jinja2.Environment( autoescape = jinja2.select_autoescape( [ 'hpp', 'cpp' ] ),
                                                 loader = jinja2.FileSystemLoader( self.templateDirectory ) )


    def __constructTemplateDirectoryPath( self ) :
        here = os.path.dirname( __file__ )
        self.templateDirectory = os.path.realpath( os.path.join( here, 'templates', 'idiomatic' ) )


    def __createDirectories( self, registerMapName ) :
        def createDirectory( thisDir ) :
            os.makedirs( thisDir,
                         exist_ok = True )
            self.createdDirectories.append( thisDir )
            log.debug( 'Created directory, {0}'.format( self.createdDirectories[ -1 ] ) )


        self.includePath = os.path.join( self.outputDirectory, 'include', registerMapName )

        self.memoryDirectory = os.path.join( self.includePath, 'memory' )
        createDirectory( self.memoryDirectory )

        self.moduleDirectory = os.path.join( self.includePath, 'modules' )
        createDirectory( self.moduleDirectory )

        self.sourceDirectory = os.path.join( self.outputDirectory, 'source' )
        createDirectory( self.sourceDirectory )


    def generate( self, registerMap, registerMapName ) :
        """
        Export a C++ representation of the given register map.

        :param registerMap:
        """
        self.__createDirectories( registerMapName )

        encapsulatedMemory = Memory( registerMap.memory, registerMap.spanMemoryUnits )

        moduleElements = list( registerMap[ 'modules' ].values() )
        self.__createModuleFiles( registerMapName, encapsulatedMemory, moduleElements )

        encapsulatedRegisterMap = RegisterMap( registerMapName, registerMap )

        assert len( encapsulatedRegisterMap.modules ) == len( registerMap[ 'modules' ] )

        self.__createRegisterMapHeader( encapsulatedRegisterMap )
        self.__createRegisterMapSource( encapsulatedRegisterMap )

        self.__createMemoryHeader( encapsulatedRegisterMap, encapsulatedMemory )
        self.__createMemorySource( encapsulatedRegisterMap, encapsulatedMemory )


    def __createModuleFiles( self, registerMapName, memory, moduleElements ) :
        for thisModule in moduleElements :
            thisModuleFile = os.path.join( self.moduleDirectory, '{0}.hpp'.format( thisModule[ 'name' ] ) )

            with open( thisModuleFile, 'w' ) as moduleFile :
                outputModule( thisModule, memory, moduleFile, self.__environment,
                              licenseText = self.licenseTextLines,
                              registerMapName = registerMapName )

            self.createdFiles.append( thisModuleFile )


    def __createRegisterMapHeader( self, registerMap ) :
        registerMapHeader = os.path.join( self.includePath, 'registerMap.hpp' )

        template = self.__environment.get_template( 'registerMap_template.hpp' )
        with open( registerMapHeader, 'w' ) as headerFile :
            text = template.render( installationDirectory = self.outputDirectory,
                                    licenseText = self.licenseTextLines,
                                    registerMap = registerMap )
            headerFile.write( text )

            self.createdFiles.append( registerMapHeader )


    def __createRegisterMapSource( self, registerMap ) :
        registerMapSource = os.path.join( self.sourceDirectory, '{0}.cpp'.format( registerMap.name ) )

        template = self.__environment.get_template( 'registerMap_template.cpp' )
        with open( registerMapSource, 'w' ) as sourceFile :
            text = template.render( licenseText = self.licenseTextLines,
                                    registerMap = registerMap )
            sourceFile.write( text )
            self.createdFiles.append( registerMapSource )


    def __createMemoryHeader( self, registerMap, memory ) :
        targetSource = os.path.join( self.memoryDirectory, 'memory.hpp' )

        template = self.__environment.get_template( 'memory_template.hpp' )
        with open( targetSource, 'w' ) as sourceFile :
            text = template.render( licenseText = self.licenseTextLines,
                                    memory = memory,
                                    registerMap = registerMap )
            sourceFile.write( text )
            self.createdFiles.append( targetSource )


    def __createMemorySource( self, registerMap, memory ) :
        targetSource = os.path.join( self.sourceDirectory, '{0}Memory.cpp'.format( registerMap.name ) )

        template = self.__environment.get_template( 'memory_template.cpp' )
        with open( targetSource, 'w' ) as sourceFile :
            text = template.render( licenseText = self.licenseTextLines,
                                    memory = memory,
                                    registerMap = registerMap )
            sourceFile.write( text )
            self.createdFiles.append( targetSource )
