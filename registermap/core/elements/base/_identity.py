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

import abc
import typing

_T = typing.TypeVar("_T", bound="IdentityElement")


class IdentityElement(metaclass=abc.ABCMeta):
    """
    Provide a unique, numerical identity for a register map element.
    """

    __id_counter: int = 0

    def __init__(self: _T) -> None:
        self.__id: int = IdentityElement.assign_id()

    @property
    @abc.abstractmethod
    def canonical_id(self: _T) -> str:
        """
        Text identity based on the register map structure.

        eg.

            'm1' for a module
            'm1.r1' for a register inside a module
            'm1.r1.f1' for a field inside a register
        """
        pass

    @property
    def id(self: _T) -> int:
        """
        Unique, numerical (integer) identity.
        """
        return self.__id

    @staticmethod
    def assign_id() -> int:
        IdentityElement.__id_counter += 1

        return IdentityElement.__id_counter
