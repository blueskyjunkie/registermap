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

from registermap.core.elements.base import IdentityElement
from registermap.core.elements.base._parameter import ConstraintsParameter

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
        self.__previous_element = None

        self.__coreData = {
            "constraints": ConstraintsParameter(
                self.__memory, valid_constraints=self.__VALID_CONSTRAINTS
            ),
        }

    @property
    def assigned_memory_units(self):
        return self.__parent.assigned_memory_units

    @property
    def base_address(self):
        if self.__previous_element.end_address is not None:
            proposedValue = self.__previous_element.end_address + 1
        else:
            proposedValue = None

        value = self.__coreData["constraints"].value.apply_address_constraints(
            proposedValue
        )

        return value

    @property
    def canonical_id(self):
        # Append the instance base address to the parent module canonical id.
        value = "{0}[{1}]".format(
            self.__parent.canonical_id, hex(self.base_address)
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
    def previous_element(self):
        return self.__previous_element

    @previous_element.setter
    def previous_element(self, value):
        self.__previous_element = value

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
