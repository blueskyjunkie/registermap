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

from ..base import IdentityElement
from ..base.parameter import ConstraintsParameter
from .interface import ModuleInterface


class ModuleInstance(IdentityElement, ModuleInterface):
    """
    Maintainer of RegisterInstances within a module. In a series module - a
    Module with multiple instances - there is a one to one correspondence
    between instances and ModuleInstance.
    """

    __INSTANCE_PARAMETERS = {
        "constraints",
    }

    __VALID_CONSTRAINTS = {
        "fixedAddress",
        "alignmentMemoryUnits",
    }

    def __init__(self, parent):
        super().__init__()

        self.__memory = parent.memory
        self.__parent = parent
        self.__previousElement = None

        self.__coreData = {
            "constraints": ConstraintsParameter(
                self.__memory, validConstraints=self.__VALID_CONSTRAINTS
            ),
        }

    @property
    def assigned_memory_units(self):
        return self.__parent.assigned_memory_units

    @property
    def base_address(self):
        if self.__previousElement.end_address is not None:
            proposedValue = self.__previousElement.end_address + 1
        else:
            proposedValue = None

        value = self.__coreData["constraints"].value.apply_address_constraints(
            proposedValue
        )

        return value

    @property
    def canonicalId(self):
        # Append the instance base address to the parent module canonical id.
        value = "{0}[{1}]".format(
            self.__parent.canonicalId, hex(self.base_address)
        )
        return value

    @property
    def end_address(self):
        pass

    @property
    def memory(self):
        return self.__memory

    @property
    def offset(self):
        value = self.base_address - self.memory.base_address

        return value

    @property
    def previousElement(self):
        return self.__previousElement

    @previousElement.setter
    def previousElement(self, value):
        self.__previousElement = value

    @property
    def span_memory_units(self):
        pass

    def __getitem__(self, item):
        if item in self.__INSTANCE_PARAMETERS:
            value = self.__coreData[item].value
        else:
            value = self.__parent[item]

        return value

    def __setitem__(self, key, value):
        if key in self.__INSTANCE_PARAMETERS:
            self.__coreData[key].value = value
        else:
            self.__parent[key] = value
