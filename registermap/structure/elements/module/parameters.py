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

from ....core._observable import Observable
from ....core.observer import SizeChangeObserver
from ....exceptions import ParseError
from ..base import ElementList
from ..base.parameter import Parameter
from ..register import RegisterInstance


class RegistersParameter(Parameter):
    __parameterName = "registers"

    class FirstRegister:
        def __init__(self, end_address=None):
            self.address_change_notifier = Observable()
            self.size_change_notifier = Observable()

            self.__end_address = end_address

        @property
        def end_address(self):
            return self.__end_address

        @end_address.setter
        def end_address(self, value):
            self.__end_address = value
            # Notify observers that their address might need to change.
            self.address_change_notifier.notify_observers()

    def __init__(self, owner):
        super().__init__(self.__parameterName, ElementList(self))

        self.__owner = owner

        self.firstElement = None
        self.sizeObserver = SizeChangeObserver(self.__owner)

        self.__createFirstRegisterPrevious()

    def __createFirstRegisterPrevious(self):
        if self.__owner.base_address is None:
            # Have to deal with None addresses as a special case
            thisEndAddress = None
        else:
            thisEndAddress = self.__owner.base_address - 1

        self.firstElement = RegistersParameter.FirstRegister(
            end_address=thisEndAddress
        )

    @classmethod
    def from_yamlData(
        cls,
        yamlData,
        owner,
        memorySpace,
        set_collection,
        optional=False,
        parent=None,
    ):
        parameter = cls(owner)
        if (not optional) and (cls.__parameterName not in yamlData.keys()):
            raise ParseError("Registers not defined in yaml data")
        elif cls.__parameterName in yamlData.keys():
            for registerYamlData in yamlData[cls.__parameterName]:
                register = RegisterInstance.from_yamlData(
                    registerYamlData, memorySpace, set_collection, parent=parent
                )
                parameter.value[register["name"]] = register

        return parameter

    def to_yamlData(self):
        yamlData = {self.__parameterName: list()}

        for register in self.value.values():
            yamlData[self.__parameterName].append(register.to_yamlData())

        return yamlData
