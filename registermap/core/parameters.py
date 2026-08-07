#
# Copyright 2017 Russell Smiley
#
# This file is part of registermap.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#

from ..exceptions import ParseError
from ..structure.elements.base import ElementList
from ..structure.elements.base.parameter import Parameter
from ..structure.elements.module import Module
from ._core import AddressObservedElement, SizeObservedElement
from .observer import SizeChangeObserver


class ElementsParameter(Parameter):
    def __init__(self, set_collection):
        self.__set_collection = set_collection

    def __getitem__(self, item):
        fields = [
            x for x in self.__set_collection.field_set if x.canonicalId == item
        ]
        if len(fields) == 0:
            registers = [
                x
                for x in self.__set_collection.register_set
                if x.canonicalId == item
            ]

            if len(registers) == 0:
                modules = [
                    x
                    for x in self.__set_collection.module_set
                    if x.canonicalId == item
                ]

                if len(modules) == 0:
                    foundItem = None
                else:
                    assert len(modules) == 1

                    foundItem = modules[0]
            else:
                assert len(registers) == 1

                foundItem = registers[0]

        else:
            # Canonical ID is supposed to be unique so there should be only one
            # result.
            assert len(fields) == 1

            foundItem = fields[0]

        return foundItem

    def to_yamlData(self):
        # ElementParameter should not be stored in YAML. It should be built in
        # situ when acquired from YAML.
        return None


class ModulesParameter(Parameter):
    __parameterName = "modules"

    class FirstModule(AddressObservedElement, SizeObservedElement):
        def __init__(self, end_address=None):
            super().__init__()
            self.__end_address = end_address

        @property
        def end_address(self):
            return self.__end_address

        @end_address.setter
        def end_address(self, value):
            self.__end_address = value
            self.size_change_notifier.notify_observers()

    def __init__(self, owner):
        super().__init__(self.__parameterName, ElementList(self))

        self.__owner = owner

        self.firstElement = None
        self.sizeObserver = SizeChangeObserver(self.__owner)

        self.__createFirstModulePrevious()

    def __createFirstModulePrevious(self):
        assert self.__owner.memory.base_address >= 0
        firstModule = ModulesParameter.FirstModule(
            end_address=(self.__owner.memory.base_address - 1)
        )

        self.firstElement = firstModule

    @classmethod
    def from_yamlData(
        cls, yamlData, owner, memorySpace, bitFieldSet, optional=False
    ):
        parameter = cls(owner)
        if (not optional) and (cls.__parameterName not in yamlData.keys()):
            raise ParseError("Modules not defined in yaml data")
        elif cls.__parameterName in yamlData.keys():
            for moduleYamlData in yamlData[cls.__parameterName]:
                module = Module.from_yamlData(
                    moduleYamlData, memorySpace, bitFieldSet
                )
                parameter.value[module["name"]] = module

        return parameter

    def to_yamlData(self):
        yamlData = {self.__parameterName: list()}

        for register in self.value.values():
            yamlData[self.__parameterName].append(register.to_yamlData())

        return yamlData
