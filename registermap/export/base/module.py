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

"""Define module properties relating to register map export."""

import abc
import typing


class ModuleRegistersIndirection:
    def __init__(
        self,
        register_elements: typing.List[typing.Any],
        RegisterType: type,
        FieldType: type,
    ) -> None:
        self.__elements = register_elements

        self.__FieldType = FieldType
        self.__RegisterType = RegisterType

    def __getitem__(self, item: int) -> typing.Any:
        return self.__RegisterType(self.__elements[item], self.__FieldType)

    def __len__(self) -> int:
        return len(self.__elements)


class ModuleBase(metaclass=abc.ABCMeta):
    """
    Representation of a Module for output using jinja2.
    """

    def __init__(
        self, module_element: typing.Any, RegisterType: type, FieldType: type
    ) -> None:
        self._element = module_element

        self.__FieldType = FieldType
        self.__RegisterType = RegisterType

    @property
    def name(self) -> str:
        return self._element["name"]

    @property
    def registers(self) -> ModuleRegistersIndirection:
        return ModuleRegistersIndirection(
            list(self._element["registers"].values()),
            self.__RegisterType,
            self.__FieldType,
        )

    @property
    @abc.abstractmethod
    def address(self) -> str:
        """
        The absolute base address of the module formatted for the target
        language.
        """
        pass

    @property
    @abc.abstractmethod
    def offset(self) -> str:
        """
        The offset of the module formatted for the target language, relative to
        the base address of the register map.
        """
        pass

    @property
    def instance_base_addresses(
        self,
    ) -> typing.List[typing.Optional[int]]:
        """
        List of base addresses for each module instance.

        None indicates that the instance's start address has not yet been
        resolved.

        :return: List of start addresses for each instance.
        """
        return self._element.instance_base_addresses
