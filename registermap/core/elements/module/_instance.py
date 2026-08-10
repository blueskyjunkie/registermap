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

import typing

from registermap.core.elements.base import IdentityElement
from registermap.core.elements.base._parameter import ConstraintsParameter

from ._interface import ModuleInterface

_T = typing.TypeVar("_T", bound="ModuleInstance")


class ModuleInstance(IdentityElement, ModuleInterface):
    """
    Maintainer of RegisterInstances within a module. In a series module - a
    Module with multiple instances - there is a one to one correspondence
    between instances and ModuleInstance.
    """

    __instance_parameters = {
        "constraints",
    }

    __valid_constraints = {
        "fixedAddress",
        "alignmentMemoryUnits",
    }

    def __init__(self: _T, parent: typing.Any) -> None:
        super().__init__()

        self.__memory = parent.memory
        self.__parent = parent
        self.__previous_element: typing.Optional[typing.Any] = None

        self.__core_data = {
            "constraints": ConstraintsParameter(
                self.__memory, valid_constraints=self.__valid_constraints
            ),
        }

    @property
    def assigned_memory_units(self: _T) -> typing.Any:
        return self.__parent.assigned_memory_units

    @property
    def base_address(self: _T) -> typing.Any:
        if self.__previous_element.end_address is not None:  # type: ignore[union-attr]
            proposed_value = (
                self.__previous_element.end_address + 1  # type: ignore[union-attr]
            )
        else:
            proposed_value = None

        value = self.__core_data["constraints"].value.apply_address_constraints(
            proposed_value
        )

        return value

    @property
    def canonical_id(self: _T) -> str:
        # Append the instance base address to the parent module canonical id.
        value = "{0}[{1}]".format(
            self.__parent.canonical_id, hex(self.base_address)
        )
        return value

    @property
    def end_address(self: _T) -> None:
        pass

    @property
    def memory(self: _T) -> typing.Any:
        return self.__memory

    @property
    def offset(self: _T) -> typing.Any:
        value = self.base_address - self.memory.base_address

        return value

    @property
    def previous_element(self: _T) -> typing.Optional[typing.Any]:
        return self.__previous_element

    @previous_element.setter
    def previous_element(self: _T, value: typing.Any) -> None:
        self.__previous_element = value

    @property
    def span_memory_units(self: _T) -> None:
        pass

    def __getitem__(self: _T, item: str) -> typing.Any:
        if item in self.__instance_parameters:
            value = self.__core_data[item].value
        else:
            value = self.__parent[item]

        return value

    def __setitem__(self: _T, key: str, value: typing.Any) -> None:
        if key in self.__instance_parameters:
            self.__core_data[key].value = value
        else:
            self.__parent[key] = value
