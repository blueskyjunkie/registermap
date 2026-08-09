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

import logging

from registermap.core.elements.base import (
    AddressObservableInterface,
    IdentityElement,
    SizeObservableInterface,
)
from registermap.core.elements.base._parameter import (
    ConstraintsParameter,
    Parameter,
)

from ....core._observable import Observable
from ....core.memory import AddressableMemoryElement, BitsMemoryElement
from ....core.observer import AddressChangeObserver, SizeChangeObserver
from ....exceptions import ConfigurationError, ParseError
from ....export.io.yaml.parameters.encode import parameter
from ....export.io.yaml.parameters.parse import complexParameter
from ..register import RegisterInstance
from .interface import ModuleInterface
from .parameters import RegistersParameter

log = logging.getLogger(__name__)


class Module(
    ModuleInterface,
    IdentityElement,
    AddressObservableInterface,
    SizeObservableInterface,
):
    __DEFAULT_NUMBER_INSTANCES = 1
    __DEFAULT_MODULE_SIZE_MEMORY_UNITS = 0
    __YAML_NAME = "module"

    def __init__(self, memorySpace, set_collection):
        super().__init__()

        self.address_change_notifier = Observable()
        self.size_change_notifier = Observable()

        self.__addressObserver = AddressChangeObserver(self)
        self.__size_observer = SizeChangeObserver(self)
        self.__set_collection = set_collection

        self.__memory = memorySpace
        self.__previousModule = None

        # __element initialisation must be done before __coreData initialisation
        # because it is needed by RegistersParameter.
        self.__initialiseElements()
        self.__coreData = {
            "constraints": ConstraintsParameter(self.__memory),
            "description": Parameter("description", ""),
            "instances": Parameter(
                "instances", self.__DEFAULT_NUMBER_INSTANCES
            ),
            "name": Parameter("name", None),
            "registers": RegistersParameter(self),
            "summary": Parameter("summary", ""),
        }
        self.__coreData["registers"].add_observer(self.__size_observer)
        self.__coreData["instances"].add_observer(self.__size_observer)

        self.__userData = dict()

        self.__registerConstraintNotifiers()

    def __initialiseElements(self):
        self.__moduleInstance = BitsMemoryElement()
        self.__moduleInstance.size_bits = (
            self.__DEFAULT_MODULE_SIZE_MEMORY_UNITS
            * self.__memory.memory_unit_bits
        )

        self.__element = {
            x: AddressableMemoryElement(
                self.__memory, size_object=self.__moduleInstance
            )
            for x in range(self.__DEFAULT_NUMBER_INSTANCES)
        }

    def __registerConstraintNotifiers(self):
        self.__memory.address_change_notifier.add_observer(
            self.__addressObserver
        )

        self.__coreData[
            "constraints"
        ].value.address_change_notifier.add_observer(self.__addressObserver)
        self.__coreData["constraints"].value.size_change_notifier.add_observer(
            self.__size_observer
        )

    @property
    def assigned_memory_units(self):
        """
        :return: The number of memory units currently consumed by registers.
        """
        totalSize = 0
        for register in self.__coreData["registers"].value.values():
            totalSize += register.size_memory_units

        return totalSize

    @property
    def base_address(self):
        """
        Address of the first register of the module (the "base" address of the
        module), or the fixed address if a 'fixedAddress' constraint is applied.
        """
        return self.__element[0].start_address

    @property
    def canonical_id(self):
        canonicalName = self.__coreData["name"].value

        return canonicalName

    @property
    def end_address(self):
        """
        The last address of the last module instance.
        """
        maxIndex = max(self.__element.keys())
        return self.__element[maxIndex].end_address

    @property
    def memory(self):
        """
        :return: Module local alias of for the memory space definitions of the
        register map.
        """
        return self.__memory

    @property
    def offset(self):
        """
        :return: The offset of the module relative to the base address of the
        register map.
        """
        return self.base_address - self.__memory.base_address

    @property
    def previous_element(self):
        """
        :return: The module preceding this module in memory.
        """
        return self.__previousModule

    @previous_element.setter
    def previous_element(self, value):
        self.__previousModule = value
        # If the previous module changes address or size, then these events
        # could both impact the address of the current register.
        self.__previousModule.size_change_notifier.add_observer(
            self.__addressObserver
        )
        self.__previousModule.address_change_notifier.add_observer(
            self.__addressObserver
        )

        self.review_address_change()

    @property
    def span_memory_units(self):
        """
        :return: The current number of memory units spanned by the registers in
        the module.
        """
        return self.__calculateTotalSpan()

    def addRegister(self, name):
        """
        Create a new register of the specified name to be added to the module.

        :param name: Name of the register.
        :return: The added register.
        """
        register = RegisterInstance(
            self.__memory, parent=self, set_collection=self.__set_collection
        )
        register["name"] = name
        self.__validateAddedRegister(register)

        # Don't add the register until all the checks have passed
        self.__set_collection.register_set.add(register)
        self.__coreData["registers"].value[register["name"]] = register

        log.debug("Notifying on register change in module")
        self.review_size_change()

        return register

    def __validateAddedRegister(self, register):
        def checkSpan():
            currentSpan = self.__calculateRegisterOnlySingleModuleSpan()
            if currentSpan is not None:
                newSpan = currentSpan + register.size_memory_units
                constrainedSize = self.__coreData[
                    "constraints"
                ].value.apply_size_constraints(newSpan)

                if constrainedSize < newSpan:
                    raise ConfigurationError(
                        "Adding new register breaks fixed size constraint, "
                        "{0}".format(register.canonical_id)
                    )

        def checkUniqueName():
            foundRegisters = [
                x["name"]
                for x in self.__coreData["registers"].value.values()
                if x["name"] == register["name"]
            ]

            if len(foundRegisters) != 0:
                raise ConfigurationError(
                    "Created register names must be unique within a module, "
                    "{0}".format(register["name"])
                )

        checkUniqueName()
        checkSpan()

    def review_size_change(self):
        numberInstances = self.__coreData["instances"].value
        if len(self.__element) != numberInstances:
            # Number of instances has changed.
            # Can only increase the size, for now.
            assert self.__coreData["instances"].value > len(self.__element)

            for x in range(len(self.__element), numberInstances):
                self.__element[x] = AddressableMemoryElement(
                    self.__memory, size_object=self.__moduleInstance
                )

        newSpanMemoryUnits = self.__calculateSingleModuleSpan()
        if (newSpanMemoryUnits is not None) and (
            (newSpanMemoryUnits * self.__memory.memory_unit_bits)
            != self.__moduleInstance.size_bits
        ):
            self.__moduleInstance.size_bits = (
                newSpanMemoryUnits * self.__memory.memory_unit_bits
            )
            self.size_change_notifier.notify_observers()

    def review_address_change(self):
        def updateFirstRegister():
            nonlocal self

            if self.__coreData["registers"].first_element is not None:
                self.__coreData["registers"].first_element.end_address = (
                    newStartAddress - 1
                )

        newStartAddress = self.__calculateStartAddress()
        if (newStartAddress is not None) and (
            newStartAddress != self.__element[0].start_address
        ):
            self.__element[0].start_address = newStartAddress
            updateFirstRegister()
            self.review_size_change()

            self.address_change_notifier.notify_observers()

    def __recalculateInstanceStartAddresses(self, singleInstanceSize):
        assert len(self.__element) == self.__coreData["instances"].value, (
            "Number of instances defined and instances realized is not the same"
        )

        for index in range(0, (len(self.__element) - 1)):
            nextInstanceStartAddress = self.__coreData[
                "constraints"
            ].value.apply_address_constraints(
                self.__element[index].start_address + singleInstanceSize
            )

            self.__element[index + 1].start_address = nextInstanceStartAddress

    def __calculateStartAddress(self):
        if (self.__previousModule is not None) and (
            self.__previousModule.end_address is not None
        ):
            # Page register impact is calculate before application of
            # constraints. This means that constraints could still affect the
            # address. eg. if address alignment modified the affect of page
            # register on the address.
            proposedAddress = self.__previousModule.end_address + 1
            initialAddress = self.__memory.calculate_page_register_impact(
                proposedAddress
            )
        else:
            initialAddress = None

        newAddress = self.__coreData[
            "constraints"
        ].value.apply_address_constraints(initialAddress)
        return newAddress

    def __calculateTotalSpan(self):
        singleModuleSpan = self.__calculateSingleModuleSpan()

        if (singleModuleSpan is not None) and (
            singleModuleSpan > self.__DEFAULT_MODULE_SIZE_MEMORY_UNITS
        ):
            self.__recalculateInstanceStartAddresses(singleModuleSpan)

            maxIndex = max(self.__element.keys())
            finalSize = (
                self.__element[maxIndex].end_address
                - self.__element[0].start_address
                + 1
            )
        else:
            finalSize = self.__DEFAULT_MODULE_SIZE_MEMORY_UNITS

        return finalSize

    def __calculateSingleModuleSpan(self):
        """
        Calculate the span of a single module including size constraints.
        """
        singleInstanceSize = self.__calculateRegisterOnlySingleModuleSpan()
        singleModuleSpan = self.__coreData[
            "constraints"
        ].value.apply_size_constraints(singleInstanceSize)

        return singleModuleSpan

    def __calculateRegisterOnlySingleModuleSpan(self):
        """
        Calculate the span of a single module for registers only (no size
        constraints).

        Assume all module are identical and do the calculation on the first
        module only.

        :return: number of memory units spanned.
        """

        def sizeCalculationWithAddresses():
            nonlocal self

            # Module size is the difference between the address of the first
            # memory unit and the last memory unit consumed by the last register
            start_address = self.__element[0].start_address
            end_address = start_address

            if len(self.__coreData["registers"].value) == 0:
                totalRegisterSpan = 0
            else:
                for register in self.__coreData["registers"].value.values():
                    if (register.end_address is not None) and (
                        register.end_address > end_address
                    ):
                        end_address = register.end_address
                    elif register.end_address is None:
                        log.debug(
                            "Register has None end address during span "
                            "calculation, " + repr(register["name"])
                        )

                totalRegisterSpan = end_address - start_address + 1

            return totalRegisterSpan

        if self.__element[0].start_address is not None:
            moduleRegisterSpan = sizeCalculationWithAddresses()
        else:
            moduleRegisterSpan = None

        return moduleRegisterSpan

    def __getitem__(self, item):
        if item in self.__coreData:
            value = self.__coreData[item].value
        elif item in self.__userData:
            value = self.__userData[item].value
        else:
            raise KeyError(
                "Module parameter not in core or user data, {0} ({1})".format(
                    item, self.canonical_id
                )
            )
        return value

    def __setitem__(self, key, value):
        if key in self.__coreData:
            self.__coreData[key].value = value
        else:
            assert not key.startswith("_")

            log.info(
                "Creating user defined module parameter, {0}={1} ({2})".format(
                    key, value, self.canonical_id
                )
            )
            self.__userData[key] = Parameter(name=key, value=value)

        # Assume that any change events in registers or constraints will be
        # taken care of using registered observers of the relevant objects.

    @classmethod
    def from_yaml_data(
        cls, yamlData, memorySpace, set_collection, optional=False
    ):

        module = cls(memorySpace, set_collection)
        set_collection.module_set.add(module)

        goodResult = module.__decodeModule(yamlData, optional)

        if (not optional) and (not goodResult):
            raise ParseError("Error parsing Module YAML data")

        return module

    def __decodeModule(self, yamlData, optional):
        def acquireConstraints(thisData):
            nonlocal self
            self.__coreData["constraints"] = (
                ConstraintsParameter.from_yaml_data(
                    thisData, self.__memory, optional=True
                )
            )
            self.__registerConstraintNotifiers()

        def acquireDescription(thisData):
            nonlocal self
            self.__coreData["description"] = Parameter.from_yaml_data(
                thisData, "description", optional=True
            )

        def acquireName(thisData):
            nonlocal self
            self.__coreData["name"] = Parameter.from_yaml_data(
                thisData, "name", optional=False
            )

        def acquireRegisters(thisData):
            nonlocal self
            self.__coreData["registers"] = RegistersParameter.from_yaml_data(
                thisData,
                self,
                self.__memory,
                self.__set_collection,
                optional=True,
                parent=self,
            )

        def acquireSummary(thisData):
            nonlocal self
            self.__coreData["summary"] = Parameter.from_yaml_data(
                thisData, "summary", optional=True
            )

        def acquireUserDefinedParameters(thisData):
            nonlocal self

            for name, value in thisData.items():
                # Only add user defined parameters if the YAML item is not in
                # core data and doesn't begin with '_' '_' are ready only data
                # that should always be ignored on import.
                if (name not in self.__coreData) and (not name.startswith("_")):
                    self.__userData[name] = Parameter(name=name, value=value)

        def getParameters(thisData):
            acquireConstraints(thisData)
            acquireDescription(thisData)
            acquireName(thisData)
            acquireRegisters(thisData)
            acquireSummary(thisData)

            acquireUserDefinedParameters(thisData)

            # Legacy artifact of not using exceptions to signal problems.
            return True

        return complexParameter(
            yamlData, Module.__YAML_NAME, getParameters, optional=optional
        )

    def __encodeCoreParameters(self):
        """
        Encode Module core parameters ready for use with yaml.dump.

        :return: List of encoded parameters.
        """
        encodedParameters = list()
        encodedParameters.append(parameter("_address", self.base_address))
        encodedParameters.append(
            parameter("_spanMemoryUnits", self.span_memory_units)
        )

        for parameterData in self.__coreData.values():
            parameterYamlData = parameterData.to_yaml_data()
            encodedParameters.append(parameterYamlData)

        return encodedParameters

    def __encodeUserParameters(self):
        """
        Encode Module user parameters ready for use with yaml.dump.

        :return: List of encoded parameters.
        """
        encodedParameters = list()
        for parameterData in self.__userData.values():
            parameterYamlData = parameterData.to_yaml_data()
            encodedParameters.append(parameterYamlData)

        return encodedParameters

    def to_yaml_data(self):
        """
        Encode Module ready for use with yaml.dump.

        :return: Encoded YAML data structure
        """
        yamlData = {self.__YAML_NAME: {}}

        coreParameters = self.__encodeCoreParameters()
        userParameters = self.__encodeUserParameters()

        parameters = coreParameters + userParameters

        for thisParameter in parameters:
            yamlData[self.__YAML_NAME].update(thisParameter)

        return yamlData
