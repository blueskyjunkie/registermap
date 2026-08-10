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

from registermap.core.elements.base import ElementList
from registermap.core.elements.base._parameter import Parameter

from ....core._observable import Observable
from ....core.elements.register import RegisterInstance
from ....core.observer import SizeChangeObserver
from ....exceptions import ParseError

_T = typing.TypeVar("_T", bound="RegistersParameter")
_U = typing.TypeVar("_U", bound="RegistersParameter.FirstRegister")


class RegistersParameter(Parameter):
    __parameter_name = "registers"

    class FirstRegister:
        def __init__(
            self: _U, end_address: typing.Optional[int] = None
        ) -> None:
            self.address_change_notifier = Observable()
            self.size_change_notifier = Observable()

            self.__end_address = end_address

        @property
        def end_address(self: _U) -> typing.Optional[int]:
            return self.__end_address

        @end_address.setter
        def end_address(self: _U, value: typing.Optional[int]) -> None:
            self.__end_address = value
            # Notify observers that their address might need to change.
            self.address_change_notifier.notify_observers()

    def __init__(self: _T, owner: typing.Any) -> None:
        super().__init__(self.__parameter_name, ElementList(self))

        self.__owner = owner

        self.first_element: typing.Optional[
            "RegistersParameter.FirstRegister"
        ] = None
        self.size_observer = SizeChangeObserver(self.__owner)

        self.__create_first_register_previous()

    def __create_first_register_previous(self: _T) -> None:
        if self.__owner.base_address is None:
            # Have to deal with None addresses as a special case
            this_end_address = None
        else:
            this_end_address = self.__owner.base_address - 1

        self.first_element = RegistersParameter.FirstRegister(
            end_address=this_end_address
        )

    @classmethod
    def from_yaml_data(  # type: ignore[override]
        cls: typing.Type[_T],
        yaml_data: dict,
        owner: typing.Any,
        memory_space: typing.Any,
        set_collection: typing.Any,
        optional: bool = False,
        parent: typing.Optional[typing.Any] = None,
    ) -> _T:
        parameter = cls(owner)
        if (not optional) and (cls.__parameter_name not in yaml_data.keys()):
            raise ParseError("Registers not defined in yaml data")
        elif cls.__parameter_name in yaml_data.keys():
            for register_yaml_data in yaml_data[cls.__parameter_name]:
                register = RegisterInstance.from_yaml_data(
                    register_yaml_data,
                    memory_space,
                    set_collection,
                    parent=parent,
                )
                parameter.value[register["name"]] = register

        return parameter

    def to_yaml_data(self: _T) -> dict:
        yaml_data: dict = {self.__parameter_name: list()}

        for register in self.value.values():
            yaml_data[self.__parameter_name].append(register.to_yaml_data())

        return yaml_data
