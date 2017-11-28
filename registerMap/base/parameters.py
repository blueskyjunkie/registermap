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

from ..elements.base import ElementList
from ..elements.module import Module
from ..elements.parameter import Parameter

from ..exceptions import ParseError

from ..utility.observer import \
    Observable, \
    Observer


class ModulesParameter( Parameter ) :
    __parameterName = 'modules'


    class FirstModule :
        def __init__( self,
                      endAddress = None ) :
            self.addressChangeNotifier = Observable()
            self.sizeChangeNotifier = Observable()

            self.__endAddress = endAddress


        @property
        def endAddress( self ) :
            return self.__endAddress


        @endAddress.setter
        def endAddress( self, value ) :
            self.__endAddress = value
            self.sizeChangeNotifier.notifyObservers()


    class SizeChangeObserver( Observer ) :
        def __init__( self, owner ) :
            self.__owner = owner


        def update( self, source, arguments ) :
            self.__owner.reviewSizeChange()


    def __init__( self, owner ) :
        super().__init__( self.__parameterName, ElementList( self ) )

        self.__owner = owner

        self.firstElement = None
        self.sizeObserver = ModulesParameter.SizeChangeObserver( self.__owner )

        self.__createFirstModulePrevious()


    def __createFirstModulePrevious( self ) :
        assert self.__owner.memory.baseAddress >= 0
        firstModule = ModulesParameter.FirstModule( endAddress = (self.__owner.memory.baseAddress - 1) )

        self.firstElement = firstModule


    @classmethod
    def from_yamlData( cls, yamlData, owner, memorySpace, bitFieldSet,
                       optional = False ) :
        parameter = cls( owner )
        if (not optional) and (cls.__parameterName not in yamlData.keys()) :
            raise ParseError( 'Modules not defined in yaml data' )
        elif cls.__parameterName in yamlData.keys() :
            for moduleYamlData in yamlData[ cls.__parameterName ] :
                module = Module.from_yamlData( moduleYamlData, memorySpace, bitFieldSet )
                parameter.value[ module[ 'name' ] ] = module

        return parameter


    def to_yamlData( self ) :
        yamlData = { self.__parameterName : list() }

        for register in self.value.values() :
            yamlData[ self.__parameterName ].append( register.to_yamlData() )

        return yamlData
