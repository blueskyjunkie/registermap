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

import logging

from .core.memory import AddressableMemoryElement, MemoryConfiguration
from .core.observer import AddressChangeObserver
from .core.parameters import ElementsParameter, ModulesParameter
from .exceptions import ConfigurationError, ParseError
from .export.io.yaml.stream import load as load_yaml_data
from .export.io.yaml.stream import save as save_yaml_data
from .structure.elements.base.parameter import Parameter
from .structure.elements.module import Module
from .structure.set import SetCollection

log = logging.getLogger(__name__)


class RegisterMap:
    __yamlName = "registermap"

    def __init__(self):
        self.__addressObserver = AddressChangeObserver(self)

        self.setCollection = SetCollection()
        self.__initializeMemorySpace()
        self.__initializeElement()

        self.__data = {
            "description": Parameter("description", ""),
            "element": ElementsParameter(self),
            "modules": ModulesParameter(self),
            "summary": Parameter("summary", ""),
        }
        self.__sizeObserver = self.__data["modules"].sizeObserver
        self.__memorySpace.size_change_notifier.add_observer(
            self.__sizeObserver
        )

    def __initializeElement(self):
        self.__element = AddressableMemoryElement(self.__memorySpace)
        self.__element.start_address = self.__memorySpace.base_address
        self.__element.size_memory_units = None

    def __initializeMemorySpace(self):
        self.__memorySpace = MemoryConfiguration()
        self.__memorySpace.address_change_notifier.add_observer(
            self.__addressObserver
        )

    @property
    def assignedMemoryUnits(self):
        """
        :return: Total number of memory units assigned a definition via a
        register.
        """
        totalSize = 0
        for thisModule in self.__data["modules"].value.values():
            totalSize += thisModule.assignedMemoryUnits

        return totalSize

    @property
    def memory(self):
        return self.__memorySpace

    @property
    def spanMemoryUnits(self):
        return self.__element.size_memory_units

    @property
    def start_address(self):
        return self.__element.start_address

    def addModule(self, name):
        """
        Create a module with the specified name.

        :param name: Name of the new module.

        :return: The created module.
        """
        thisModule = Module(self.__memorySpace, self.setCollection)
        self.setCollection.moduleSet.add(thisModule)
        thisModule["name"] = name
        self.__validateAddedModule(thisModule)

        self.__data["modules"].value[thisModule["name"]] = thisModule

        log.debug("Notifying on module change in register map")
        self.review_size_change()

        return thisModule

    def __validateAddedModule(self, module):
        foundModules = [
            x["name"]
            for x in self.__data["modules"].value.values()
            if x["name"] == module["name"]
        ]

        if len(foundModules) != 0:
            raise ConfigurationError(
                "Created module names must be unique within a register map, "
                + repr(module["name"])
            )

    def review_address_change(self):
        """
        Propagate a memory space base address change.
        """
        if self.__data["modules"].firstElement is not None:
            self.__data["modules"].firstElement.end_address = (
                self.__memorySpace.base_address - 1
            )

    def review_size_change(self):
        start_address = self.__memorySpace.base_address
        # Assume the map has size 0
        end_address = start_address - 1
        for thisModule in self.__data["modules"].value.values():
            if thisModule.end_address > end_address:
                end_address = thisModule.end_address

        self.__element.size_memory_units = end_address - start_address + 1

    def __getitem__(self, item):
        return self.__data[item].value

    def __setitem__(self, key, value):
        self.__data[key].value = value

    @classmethod
    def from_yamlData(cls, yamlData, optional=False):
        def acquireMemorySpace(thisData):
            nonlocal thisMap
            thisMap.__memorySpace = MemoryConfiguration.from_yamlData(thisData)
            thisMap.__memorySpace.size_change_notifier.add_observer(
                thisMap.__sizeObserver
            )
            thisMap.__memorySpace.address_change_notifier.add_observer(
                thisMap.__addressObserver
            )

        def acquireDescription(thisData):
            nonlocal thisMap
            thisMap.__data["description"] = Parameter.from_yamlData(
                thisData, "description", optional=True
            )

        def acquireModules(thisData):
            nonlocal thisMap
            thisMap.__data["modules"] = ModulesParameter.from_yamlData(
                thisData,
                thisMap,
                thisMap.__memorySpace,
                thisMap.setCollection,
                optional=True,
            )

        def acquireSummary(thisData):
            nonlocal thisMap
            thisMap.__data["summary"] = Parameter.from_yamlData(
                thisData, "summary", optional=True
            )

        thisMap = cls()
        if (not optional) and (cls.__yamlName not in yamlData.keys()):
            raise ParseError("RegisterMap is not defined in yaml data")
        elif cls.__yamlName in yamlData.keys():
            # Memory space acquisition must occur first because it is used by
            # module acquisition
            acquireMemorySpace(yamlData[cls.__yamlName])

            acquireDescription(yamlData[cls.__yamlName])
            acquireSummary(yamlData[cls.__yamlName])

            acquireModules(yamlData[cls.__yamlName])

            thisMap.review_address_change()
            thisMap.review_size_change()

        return thisMap

    def to_yamlData(self):
        yamlData = {self.__yamlName: {}}

        parameters = list()
        for parameterData in self.__data.values():
            parameterYamlData = parameterData.to_yamlData()

            if parameterYamlData is not None:
                parameters.append(parameterYamlData)

        yamlData[self.__yamlName].update(self.__memorySpace.to_yamlData())
        for thisParameter in parameters:
            yamlData[self.__yamlName].update(thisParameter)

        return yamlData

    def __len__(self):
        thisLength = (
            len(self.setCollection.moduleSet)
            + len(self.setCollection.registerSet)
            + len(self.setCollection.fieldSet)
        )

        return thisLength


def load(file_name: str) -> RegisterMap:
    yaml_data = load_yaml_data(file_name)
    this_map = RegisterMap.from_yamlData(yaml_data)

    return this_map


def save(file_name: str, register_map: RegisterMap):
    yaml_data = register_map.to_yamlData()
    save_yaml_data(file_name, yaml_data)
