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

"""Define register map properties relating to register map export."""

import abc
import logging
import typing

log = logging.getLogger(__name__)


class RegisterMapModulesIndirection:
    def __init__(
        self,
        module_elements: typing.List[typing.Any],
        ModuleType: type,
        RegisterType: type,
        FieldType: type,
    ) -> None:
        self.__elements = module_elements

        self.__FieldType = FieldType
        self.__ModuleType = ModuleType
        self.__RegisterType = RegisterType

    def __getitem__(self, item: int) -> typing.Any:
        return self.__ModuleType(
            self.__elements[item], self.__RegisterType, self.__FieldType
        )

    def __iter__(self) -> typing.Iterator[typing.Any]:
        return (self[index] for index in range(len(self)))

    def __len__(self) -> int:
        return len(self.__elements)


class RegisterMapBase(metaclass=abc.ABCMeta):
    """
    Representation of a RegisterMap for output using jinja2.
    """

    def __init__(
        self,
        name: str,
        registermap_element: typing.Any,
        type_configuration: typing.Dict[str, type],
    ) -> None:
        super().__init__()

        self.name = name
        self._element = registermap_element

        self.__type_configuration = type_configuration
        self.__memory = self.__type_configuration["memory"](
            self._element.memory, self._element.span_memory_units
        )

    @property
    def memory(self) -> typing.Any:
        return self.__memory

    @property
    def modules(self) -> RegisterMapModulesIndirection:
        return RegisterMapModulesIndirection(
            list(self._element["modules"].values()),
            self.__type_configuration["module"],
            self.__type_configuration["register"],
            self.__type_configuration["field"],
        )

    @property
    def span_memory_units(self) -> int:
        return self._element.span_memory_units
