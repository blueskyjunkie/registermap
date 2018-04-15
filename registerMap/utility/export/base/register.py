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


class RegisterFieldsIndirection :
    def __init__( self, fieldElements, FieldType ) :
        self.__elements = fieldElements
        self.__FieldType = FieldType


    def __getitem__( self, item ) :
        return self.__FieldType( self.__elements[ item ] )


    def __len__( self ) :
        return len( self.__elements )


class RegisterBase( metaclass = abc.ABCMeta ) :
    def __init__( self, element, FieldType ) :
        super().__init__()

        self._element = element
        self._FieldType = FieldType


    @property
    def name( self ) :
        return self._element[ 'name' ]


    @property
    def fields( self ) :
        return RegisterFieldsIndirection( list( self._element[ 'fields' ].values() ), self._FieldType )


    @property
    def hexAddress( self ) :
        return hex( self._element.address )



    @property
    def hexOffset( self ) :
        return hex( self._element.offset )
