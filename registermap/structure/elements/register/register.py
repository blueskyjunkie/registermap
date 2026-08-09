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

import collections
import logging
import math

from registermap.core.elements.base import (
    IdentityElement,
    SizeObservableInterface,
)
from registermap.core.elements.base._parameter import (
    ConstraintsParameter,
    Parameter,
)

from ....core._observable import Observable
from ....core.bits import BitMap, BitRange, BitStoreInterface
from ....core.memory import BitsMemoryElement
from ....core.observer import SizeChangeObserver
from ....exceptions import ParseError
from ....export.io import yaml
from ....export.io.yaml.parameters.encode import parameter
from ....export.io.yaml.parameters.parse import complexParameter
from ...elements.field import Field
from .parameters import (
    BitFieldsParameter,
    GlobalParameter,
    ModeParameter,
    PublicParameter,
)

log = logging.getLogger(__name__)


class Register(
    IdentityElement,
    BitStoreInterface,
    SizeObservableInterface,
    yaml.Export,
    yaml.Import,
):
    """
    Representation of the size of a register, it's fields and "core" and user
    defined parameters. Fields and constraints define the registers size.
    """

    __DEFAULT_SIZE_MEMORY_UNITS = 1
    __YAML_NAME = "register"

    def __init__(self, memorySpace, set_collection, parent=None):
        super().__init__()

        self.size_change_notifier = Observable()

        self.__set_collection = set_collection
        self.__bit_map = BitMap(self)

        # self.__element is only used here for tracking the size.
        self.__elementSize = BitsMemoryElement(memorySpace)
        self.__elementSize.size_bits = (
            self.__DEFAULT_SIZE_MEMORY_UNITS * memorySpace.memory_unit_bits
        )

        self.__memory = memorySpace
        self.__parentModule = parent
        self.__sizeChangeMade = False
        self.__size_observer = SizeChangeObserver(self)

        self.__coreData = {
            "fields": BitFieldsParameter(),
            "constraints": ConstraintsParameter(self.__memory),
            "description": Parameter("description", ""),
            "global": GlobalParameter(self),
            "mode": ModeParameter("rw"),
            "name": Parameter("name", None),
            "public": PublicParameter(True),
            "summary": Parameter("summary", ""),
        }

        self.__userData = collections.OrderedDict()

        self.__registerConstraintNotifiers()

    def __registerConstraintNotifiers(self):
        """
        Subscribe to size change notificatioins from constraints.
        """
        self.__coreData["constraints"].value.size_change_notifier.add_observer(
            self.__size_observer
        )

    def review_size_change(self):
        """
        Used by size change subscriptions to notify a Register object that it
        may need to reconsider it's size.

        The Register notifies its own subscribers if there is a change.
        """
        newSizeMemoryUnits = self.__calculateExtentMemoryUnits()
        if (newSizeMemoryUnits is not None) and (
            (newSizeMemoryUnits * self.__memory.memory_unit_bits)
            != self.__elementSize.size_bits
        ):
            self.__elementSize.size_bits = (
                newSizeMemoryUnits * self.__memory.memory_unit_bits
            )
            self.size_change_notifier.notify_observers()

    def __calculateExtentMemoryUnits(self):
        """
        The total number of memory units in the register after any constraints
        have been applied.

        Since the number of memory units is quantized to the memory unit size,
        then the result of this function implicitly includes both assigned and
        unassigned bits.
        """
        allBits = self.sizeAllocatedFields

        size_memory_units = math.ceil(
            float(allBits) / self.__memory.memory_unit_bits
        )

        finalSize = self.__coreData["constraints"].value.apply_size_constraints(
            size_memory_units
        )
        if finalSize != size_memory_units:
            log.info(
                "Constraint applied in calculating register size, {0}".format(
                    self["name"]
                )
            )

        return finalSize

    @property
    def bit_map(self):
        return self.__bit_map

    @property
    def canonical_id(self):
        if self.__parentModule is not None:
            canonicalName = "{0}.{1}".format(
                self.__parentModule["name"], self.__coreData["name"].value
            )
        else:
            canonicalName = "{0}".format(self.__coreData["name"].value)
        return canonicalName

    @property
    def coreParameters(self):
        """
        The dictionary cannot be used to modify the parameters.

        :return: A dictionary of the core parameters.
        """
        value = dict()
        for key, parameter_value in self.__coreData.items():
            value[key] = parameter_value.value

        return value

    @property
    def userParameters(self):
        """
        The dictionary cannot be used to modify the parameters.

        :return: A dictionary of the core parameters.
        """
        value = dict()
        for key, parameter_value in self.__userData.items():
            value[key] = parameter_value.value

        return value

    @property
    def memory(self):
        return self.__memory

    @property
    def parent(self):
        return self.__parentModule

    @property
    def size(self):
        """
        Size object used for tracking Register size.
        """
        return self.__elementSize

    @property
    def sizeAllocatedFields(self):
        """
        The total number of bits in the field intervals allocated to this
        register.
        """
        allocatedBits = 0
        for thisInterval in self.__bit_map.source_intervals:
            allocatedBits += thisInterval.number_bits

        return allocatedBits

    @property
    def size_bits(self):
        """
        The number of bits in the memory units used by the register.
        """
        numberBits = self.__elementSize.size_bits
        return numberBits

    @property
    def size_memory_units(self):
        """
        The integer number of memory units used by the register.
        """
        assert (
            self.__elementSize.size_bits % self.__memory.memory_unit_bits
        ) == 0

        return int(
            self.__elementSize.size_bits / self.__memory.memory_unit_bits
        )

    def addField(
        self, name, registerBitInterval, fieldBitInterval=None, isGlobal=False
    ):
        """
        :param name: Name of new field. Must be unique to the register the field
        is a member of, except special names 'reserved' and 'unassigned'. If
        isGlobal is True then the name must be unique in the set of global
        fields, otherwise the specified ranges will be added to the existing
        global field definition. :param registerBitInterval: Range of register
        bits allocated to the new field. :param fieldBitInterval: Range of field
        bits allocated to the register. :param isGlobal: Is the new field
        referencing a global field definition? :return:
        """

        def createNewField():
            nonlocal fieldBitInterval, isGlobal, name, registerBitInterval, self

            log.debug(
                "Creating new bit field, {0}.{1}, {2}<=>{3}".format(
                    self["name"], name, registerBitInterval, fieldBitInterval
                )
            )
            if fieldBitInterval is None:
                fieldBitInterval = (
                    (max(registerBitInterval) - min(registerBitInterval)),
                    0,
                )

            if not isGlobal:
                newField = Field(parent=self)
            else:
                newField = Field()

            newField["name"] = name
            newField["size"] = max(fieldBitInterval) + 1

            # Need to consider the impact of the new field on register size now,
            # otherwise mapping bits can raise.
            self.__reviewRegisterSize(registerBitInterval)

            self.__bit_map.map_bits(
                BitRange(registerBitInterval),
                BitRange(fieldBitInterval),
                newField,
            )

            self.__set_collection.field_set.add(newField)
            self.__coreData["fields"].value[newField["name"]] = newField

            return newField

        def linkToExistingGlobalField():
            """
            Link existing global Field to Register.

            :return:
            """
            nonlocal \
                existingFields, \
                fieldBitInterval, \
                name, \
                registerBitInterval, \
                self

            log.debug("Modifying the existing global field, {0}".format(name))
            globalField = [x for x in existingFields if x["global"]]

            # If there's 0, or >1 then something has gone wrong in the function
            # above.
            assert len(globalField) == 1

            revisedField = self.__createFieldToRegisterMapping(
                globalField[0], registerBitInterval, fieldBitInterval
            )

            return revisedField

        def linkToExistingLocalField(localField):
            """
            Link local (non-global) Field to Register.

            :param localField:
            :return:
            """
            nonlocal name, self

            log.debug("Modifying the existing local field, {0}".format(name))

            revisedField = self.__createFieldToRegisterMapping(
                localField, registerBitInterval, fieldBitInterval
            )

            return revisedField

        existingFields = self.__set_collection.field_set.find(name)
        existingFieldsThisRegister = [
            x
            for x in existingFields
            if (not x["global"])
            and all([y == self for y in x.bit_map.destinations])
        ]
        if (
            existingFields
            and (not isGlobal)
            and any(existingFieldsThisRegister)
        ):
            # User has requested a local field

            # If there's 0, or >1 then something has gone wrong; there can be
            # only one local field with a given name in a register.
            assert len(existingFieldsThisRegister) == 1

            field = linkToExistingLocalField(existingFieldsThisRegister[0])
        elif (
            existingFields
            and isGlobal
            and any([x["global"] for x in existingFields])
        ):
            # User has requested a global field and one already exists.
            field = linkToExistingGlobalField()
        else:
            # Create a new field.
            field = createNewField()

        log.debug(
            "Subscribing to field changes, {0}, for {1}".format(
                field["name"], self.__coreData["name"]
            )
        )
        # Watch the field for size changes.
        field.size_change_notifier.add_observer(self.__size_observer)

        if self.__sizeChangeMade:
            self.size_change_notifier.notify_observers()
            self.__sizeChangeMade = False

        return field

    def __createFieldToRegisterMapping(
        self, thisField, registerBitInterval, fieldBitInterval
    ):
        """
        Creating mapping of Field to Register.

        :param thisField:
        :return:
        """
        assert fieldBitInterval is not None

        # Need to consider the impact of the new field on register and field
        # size now, otherwise mapping bits can raise.
        self.__reviewRegisterSize(registerBitInterval)
        self.__reviewFieldSize(thisField, fieldBitInterval)

        self.__bit_map.map_bits(
            BitRange(registerBitInterval), BitRange(fieldBitInterval), thisField
        )

        return thisField

    def __reviewRegisterSize(self, registerInterval):
        # Register size only needs to be increased by the size of the interval
        # being allocated to the register. The field size could be larger even
        # though it is new, for various reasons. eg. register[2:4] <=>
        # field[5:7] => field size = 8, interval size = 3 therefore the register
        # potentially only needs to increase by 3 bits (interval size)
        proposedRegisterExtent = max(registerInterval) + 1

        if proposedRegisterExtent > self.size_bits:
            # Increase the size of the register to accommodate.
            log.debug(
                "Register size increasing from adding new field, {0}".format(
                    self["name"]
                )
            )

            newSizeChangeMemoryUnits = math.ceil(
                float(proposedRegisterExtent - self.size_bits)
                / self.__memory.memory_unit_bits
            )

            assert (
                self.__elementSize.size_bits % self.__memory.memory_unit_bits
            ) == 0

            newSizeMemoryUnits = (
                int(
                    self.__elementSize.size_bits
                    / self.__memory.memory_unit_bits
                )
                + newSizeChangeMemoryUnits
            )
            finalSize = self.__coreData[
                "constraints"
            ].value.apply_size_constraints(newSizeMemoryUnits)

            self.__elementSize.size_bits = (
                finalSize * self.__memory.memory_unit_bits
            )
            self.__sizeChangeMade = True

    def __reviewFieldSize(self, existingField, fieldInterval):
        # A field interval defines the bits in the field being assigned. The max
        # of the interval indicates the extent of the field. If the extent from
        # the interval is greater than the current field size (extent) then the
        # field must be resized.
        proposedFieldExtent = max(fieldInterval) + 1
        if proposedFieldExtent > existingField.size_bits:
            log.debug(
                "Existing field size increasing with new interval, {0}".format(
                    existingField["name"]
                )
            )
            existingField["size"] = proposedFieldExtent

            existingField.size_change_notifier.notify_observers()

    def fieldExists(self, name):
        fieldInData = name in self.__coreData["fields"].value

        return fieldInData

    def __getitem__(self, item):
        if item in self.__coreData:
            value = self.__coreData[item].value
        elif item in self.__userData:
            value = self.__userData[item].value
        else:
            raise KeyError(
                "Register parameter not in core or user data, {0} ({1})".format(
                    item, self.canonical_id
                )
            )

        return value

    def __setitem__(self, key, value):
        if key in self.__coreData:
            self.__coreData[key].validate(value)

            self.__coreData[key].value = value
        else:
            assert not key.startswith("_")

            # Assume user data
            log.info(
                "Creating register user defined parameter, {0}={1} "
                "({2})".format(key, value, self.canonical_id)
            )

            self.__userData[key] = Parameter(name=key, value=value)
        # Assume that any change events in bit fields or constraints will be
        # taken care of using registered observers of the relevant objects.

    @classmethod
    def from_yaml_data(
        cls, yamlData, memorySpace, set_collection, optional=False, parent=None
    ):

        register = cls(memorySpace, set_collection, parent=parent)

        goodResult = register.__decodeRegister(yamlData, optional=optional)

        if (not goodResult) and (not optional):
            raise ParseError("Error parsing Register YAML data")

        return register

    def __decodeRegister(self, yamlData, optional=True):
        def acquireFields(thisData):
            nonlocal self
            self.__coreData["fields"] = BitFieldsParameter.from_yaml_data(
                thisData, optional=True, parent=self
            )

            for field in self.__coreData["fields"].value.values():
                self.__set_collection.field_set.add(field)

        def acquireBitMap(thisData):
            """
            Acquire the register to field bit interval mapping from YAML data.

            :param thisData: Register YAML data
            """
            nonlocal self

            try:
                for thisIntervalData in thisData["bitmap"]:
                    sourceRangeData = thisIntervalData["source"]
                    destinationRangeData = thisIntervalData["destination"]
                    destinationId = thisIntervalData["destinationId"]

                    foundObjects = [
                        x
                        for x in self.__set_collection.field_set
                        if x.canonical_id == destinationId
                    ]

                    if len(foundObjects) == 0:
                        raise ParseError(
                            "Destination element not found in destination set, "
                            "{0}".format(destinationId)
                        )

                    assert len(foundObjects) == 1

                    sourceRange = BitRange.from_yaml_data(
                        {"range": sourceRangeData}
                    )
                    destinationRange = BitRange.from_yaml_data(
                        {"range": destinationRangeData}
                    )

                    self.__createFieldToRegisterMapping(
                        foundObjects[0],
                        list(sourceRange.value),
                        list(destinationRange.value),
                    )

            except KeyError as e:
                raise ParseError("Mapping not specified in YAML") from e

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

        def acquireMode(thisData):
            nonlocal self
            self.__coreData["mode"] = ModeParameter.from_yaml_data(
                thisData, optional=True
            )

        def acquireName(thisData):
            nonlocal self
            self.__coreData["name"] = Parameter.from_yaml_data(
                thisData, "name", optional=False
            )

        def acquirePublic(thisData):
            nonlocal self
            self.__coreData["public"] = PublicParameter.from_yaml_data(
                thisData, optional=True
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
            acquireMode(thisData)
            acquireName(thisData)
            acquirePublic(thisData)
            acquireSummary(thisData)

            # Field acquisition must be done after the basic register data is
            # acquired.
            acquireFields(thisData)

            # BitMap acquisition must come after the other parameters because it
            # uses those parameters as part of the set up.
            acquireBitMap(thisData)

            acquireUserDefinedParameters(thisData)

            # Legacy artifact of not using exceptions to signal problems.
            return True

        return complexParameter(
            yamlData, Register.__YAML_NAME, getParameters, optional=optional
        )

    def __encodeCoreParameters(self):
        """
        Encode Register core parameters ready for use with yaml.dump.

        :return: List of encoded parameters.
        """

        encodedParameters = list()
        encodedParameters.append(
            parameter("_size_memory_units", self.size_memory_units)
        )

        for parameterData in self.__coreData.values():
            parameterYamlData = parameterData.to_yaml_data()
            encodedParameters.append(parameterYamlData)

        encodedParameters.append(self.__bit_map.to_yaml_data())

        return encodedParameters

    def __encodeUserParameters(self):
        """
        Encode Register user parameters ready for use with yaml.dump.

        :return: List of encoded parameters.
        """
        encodedParameters = list()

        for parameterData in self.__userData.values():
            parameterYamlData = parameterData.to_yaml_data()
            encodedParameters.append(parameterYamlData)

        return encodedParameters

    def to_yaml_data(self):
        yamlData = {self.__YAML_NAME: {}}

        coreParameters = self.__encodeCoreParameters()
        userParameters = self.__encodeUserParameters()

        parameters = coreParameters + userParameters

        for thisParameter in parameters:
            yamlData[self.__YAML_NAME].update(thisParameter)

        return yamlData
