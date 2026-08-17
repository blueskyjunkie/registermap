#
# Copyright 2017 Russell Smiley
#
# This file is part of registermap.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#

import typing

from registermap.core.elements.base import ElementList
from registermap.core.elements.base._parameter import Parameter

from ..exceptions import ParseError
from ._core import AddressObservedElement, SizeObservedElement
from .elements.module import Module
from .memory import MemoryConfiguration
from .observer import SizeChangeObserver
from .set import SetCollection

if typing.TYPE_CHECKING:
    from ._registermap import RegisterMap

_T = typing.TypeVar("_T", bound="ElementsParameter")


class ElementsParameter(Parameter):
    def __init__(self: _T, set_collection: SetCollection) -> None:
        super().__init__()

        self.__set_collection = set_collection

    def __getitem__(self: _T, item: str) -> typing.Any:
        fields = [
            x for x in self.__set_collection.field_set if x.canonical_id == item
        ]
        if len(fields) == 0:
            registers = [
                x
                for x in self.__set_collection.register_set
                if x.canonical_id == item
            ]

            if len(registers) == 0:
                modules = [
                    x
                    for x in self.__set_collection.module_set
                    if x.canonical_id == item
                ]

                if len(modules) == 0:
                    found_item = None
                else:
                    assert len(modules) == 1

                    found_item = modules[0]
            else:
                assert len(registers) == 1

                found_item = registers[0]

        else:
            # Canonical ID is supposed to be unique so there should be only one
            # result.
            assert len(fields) == 1

            found_item = fields[0]

        return found_item

    def to_yaml_data(self: _T) -> None:
        # ElementParameter should not be stored in YAML. It should be built in
        # situ when acquired from YAML.
        return None


_U = typing.TypeVar("_U", bound="ModulesParameter")
_UU = typing.TypeVar("_UU", bound="ModulesParameter.FirstModule")


class ModulesParameter(Parameter):
    __parameter_name = "modules"

    class FirstModule(AddressObservedElement, SizeObservedElement):
        def __init__(
            self: _UU, end_address: typing.Optional[int] = None
        ) -> None:
            super().__init__()
            self.__end_address = end_address

        @property
        def end_address(self: _UU) -> typing.Optional[int]:
            return self.__end_address

        @end_address.setter
        def end_address(self: _UU, value: typing.Optional[int]) -> None:
            self.__end_address = value
            self.size_change_notifier.notify_observers()

    def __init__(self: _U, owner: "RegisterMap") -> None:
        super().__init__(self.__parameter_name, ElementList(self))

        self.__owner = owner

        self.first_element: typing.Optional["ModulesParameter.FirstModule"] = (
            None
        )
        self.size_observer = SizeChangeObserver(self.__owner)

        self.__createFirstModulePrevious()

    def __createFirstModulePrevious(self: _U) -> None:
        assert self.__owner.memory.base_address >= 0
        firstModule = ModulesParameter.FirstModule(
            end_address=(self.__owner.memory.base_address - 1)
        )

        self.first_element = firstModule

    @classmethod
    def from_yaml_data(  # type: ignore[override]
        cls: typing.Type[_U],
        yamlData: dict,
        owner: "RegisterMap",
        memorySpace: MemoryConfiguration,
        bitFieldSet: SetCollection,
        optional: bool = False,
    ) -> _U:
        # `owner`/`memorySpace`/`bitFieldSet` are required here, unlike the
        # base `Parameter.from_yaml_data(cls, yamlData, name, optional)`
        # contract.
        parameter = cls(owner)
        if (not optional) and (cls.__parameter_name not in yamlData.keys()):
            raise ParseError("Modules not defined in yaml data")
        elif cls.__parameter_name in yamlData.keys():
            for moduleYamlData in yamlData[cls.__parameter_name]:
                module = Module.from_yaml_data(
                    moduleYamlData, memorySpace, bitFieldSet
                )
                parameter.value[module["name"]] = module

        return parameter

    def to_yaml_data(self: _U) -> dict:
        yamlData: dict = {self.__parameter_name: list()}

        for register in self.value.values():
            yamlData[self.__parameter_name].append(register.to_yaml_data())

        return yamlData
