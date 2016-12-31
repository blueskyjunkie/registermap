"""
Definition of RegisterMap
"""
#
# Copyright 2016 Russell Smiley
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
#

import collections

import registerMap.elements.element as rml
import registerMap.elements.memory as rmm
import registerMap.utility.observer as rmo

from registerMap.exceptions import ConstraintError, ConfigurationError


class RegisterMap :
    def __init__( self ) :
        self.__element = rml.MemoryElement( )
        self.__element.sizeMemoryUnits = None

        self.__memorySpace = rmm.MemorySpace( )

        self.__data = {
            'description' : '',
            'modules' : collections.OrderedDict( ),
            'summary' : ''
        }


    @property
    def assignedMemoryUnits( self ) :
        """
        :return: Total number of memory units assigned a definition via a register.
        """
        totalSize = 0
        for module in self.__data[ 'modules' ] :
            totalSize += module.assignedMemoryUnits

        return totalSize


    @property
    def memory( self ) :
        return self.__memorySpace


    @property
    def spanMemoryUnits( self ) :
        return self.__element.sizeMemoryUnits


    def __getitem__( self, item ) :
        return self.__data[ item ]


    def __setitem__( self, key, value ) :
        self.__data[ key ] = value
