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

import abc
import os


class RegisterMapModulesIndirection :
    def __init__( self, moduleElements, ModuleType, RegisterType, FieldType ) :
        self.__elements = moduleElements

        self.__FieldType = FieldType
        self.__ModuleType = ModuleType
        self.__RegisterType = RegisterType


    def __getitem__( self, item ) :
        return self.__ModuleType( self.__elements[ item ], self.__RegisterType, self.__FieldType )


    def __len__( self ) :
        return len( self.__elements )


class RegisterMapBase( metaclass = abc.ABCMeta ) :
    def __init__( self, name, registerMapElement, ModuleType, RegisterType, FieldType ) :
        super().__init__()

        self.name = name
        self._element = registerMapElement

        self.__ModuleType = ModuleType
        self.__RegisterType = RegisterType
        self.__FieldType = FieldType


    @property
    def modules( self ) :
        return RegisterMapModulesIndirection(
            list( self._element[ 'modules' ].values() ),
            self.__ModuleType,
            self.__RegisterType,
            self.__FieldType )


class OutputBase( metaclass = abc.ABCMeta ) :
    def __init__( self, outputDirectory,
                  licenseTextLines = list() ) :
        self.createdDirectories = list()
        self.createdFiles = list()

        self.licenseTextLines = licenseTextLines

        self.__outputDirectory = outputDirectory

        self.__validateOutputDirectory()


    def __validateOutputDirectory( self ) :
        if not os.path.isdir( self.__outputDirectory ) :
            raise RuntimeError( 'Output directory is not a directory, {0}'.format( self.__outputDirectory ) )


    @property
    def outputDirectory( self ) :
        return self.__outputDirectory


    @abc.abstractmethod
    def generate( self, registerMap, registerMapName ) :
        """
        Export a child specific representation of the given register map.

        :param registerMap: RegisterMap object to be exported.
        :param registerMapName: Language specific name of register map.
        """
        pass
