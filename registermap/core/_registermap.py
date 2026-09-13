"""
Definition of RegisterMap
"""
#  Copyright (c) 2026 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

#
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
import typing

from registermap.core.elements.base._parameter import Parameter

from ..exceptions import ConfigurationError, ParseError
from ..export.io import yaml
from ..export.io.yaml.stream import load as load_yaml_data
from ..export.io.yaml.stream import save as save_yaml_data
from ._parameters import ElementsParameter, ModulesParameter
from .elements.module import Module
from .elements.module._module import _encode_register_entry
from .io_model import (
    ModuleEncapsulation,
    StructuredName,
)
from .io_model import (
    RegisterMap as RegisterMapData,
)
from .memory import AddressableMemoryElement, MemoryConfiguration, MemorySize
from .observer import AddressChangeObserver
from .set import SetCollection

log = logging.getLogger(__name__)

_T = typing.TypeVar("_T", bound="RegisterMap")

# specs/system/004-io-model-migration/ RM3a: core parameters that READ
# from the pydantic RegisterMapData __base (key -> base attribute).
# Reads are permissive-guarded on the WRITE side (RM1's isinstance guard
# in __setitem__ / the acquire_* decode closures stays -- hardening to
# raise on a non-str value is deferred to task 15.5, matching the
# Register RN4 posture, NOT Module MN4's raising). An omitted optional
# description/summary was None on the legacy Parameter path (serialized
# null); __base normalizes it to "" (DEFAULT_EMPTY_TEXT) -- the §6
# on-disk change the user already signed off for RN4/MN4.
_BASE_READ_KEYS: typing.Dict[str, str] = {
    "description": "description",
    "summary": "summary",
}


class RegisterMap(yaml.Export, yaml.Import):
    __key_name = "registermap"

    def __init__(self: _T):
        self.__address_observer = AddressChangeObserver(self)

        self.set_collection = SetCollection()
        self.__initialize_memory_space()
        self.__initialize_element()

        # specs/system/004-io-model-migration/ RM1: build the pydantic
        # RegisterMap backing store. Construct after memory space is ready
        # so self.__memory_space.data can be passed.
        self.__base: RegisterMapData = RegisterMapData(
            memory_space=self.__memory_space.data,
            modules=[],
        )

        self.__data = {
            "description": Parameter("description", ""),
            "element": ElementsParameter(self.set_collection),
            "modules": ModulesParameter(self),
            "summary": Parameter("summary", ""),
        }
        self.__size_observer = typing.cast(
            ModulesParameter, self.__data["modules"]
        ).size_observer
        self.__memory_space.size_change_notifier.add_observer(
            self.__size_observer
        )

    def __initialize_element(self: _T):
        self.__element = AddressableMemoryElement(self.__memory_space)
        self.__element.start_address = self.__memory_space.base_address
        self.__element.size_memory_units = None

    def __initialize_memory_space(self: _T):
        self.__memory_space = MemoryConfiguration()
        self.__memory_space.address_change_notifier.add_observer(
            self.__address_observer
        )

    def __mirror_modules_to_base(self: _T) -> None:
        # specs/system/004-io-model-migration/ RM2: mirror this map's live
        # module set onto io_model.RegisterMap.modules, each entry wrapping
        # that module's own public `data` (a ModuleData) in a
        # ModuleEncapsulation -- the MN7 __mirror_registers_to_base shape one
        # level up (RegisterMap mirrors Module the way Module mirrors Register).
        # Module.data self-refreshes (see Module.data getter, MN8/B7.5), so no
        # caller-side refresh knowledge lives here.
        self.__base.modules = [
            ModuleEncapsulation(module=this_module.data)
            for this_module in self.__data["modules"].value.values()
        ]

    def __mirror_next_module_global_field_index_to_base(
        self: _T,
    ) -> None:
        # specs/system/004-io-model-migration/ RM4: write-through the shared
        # SetCollection's module/global-field structured-name counter onto
        # io_model.RegisterMap.next_module_global_field_index (alias
        # nextModuleGlobalFieldIndex, default 0), which is otherwise never
        # updated -- so map.data.next_module_global_field_index survives a
        # save/load round-trip. Analogue of RN13 (Register.next_field_index)
        # and MN9 (Module.next_register_index) one level up the hierarchy.
        #
        # PRIMARY freshness mechanism is the re-run in the `data` getter and
        # `to_yaml_data` (below), NOT a write-site hook: the counter lives on
        # the shared SetCollection and is also advanced from inside
        # Module/Register when they mint global-field structured names
        # (core/elements/module/_module.py, core/elements/register/_register.py)
        # -- write sites RegisterMap cannot hook. Reading it fresh here at
        # encode/access time is what keeps __base correct regardless of which
        # class bumped the counter.
        self.__base.next_module_global_field_index = (
            self.set_collection.next_module_global_field_index
        )

    @property
    def assigned_memory_units(self: _T):
        """
        :return: Total number of memory units assigned a definition via a
        register.
        """
        total_size = 0
        for this_module in self.__data["modules"].value.values():
            total_size += this_module.assigned_memory_units

        return total_size

    @property
    def memory(self: _T):
        return self.__memory_space

    @property
    def data(self: _T) -> RegisterMapData:
        """The pydantic io_model backing this register map (specs/system/
        004-io-model-migration/ RM1). Read-only, for introspection/testing of
        the migration; mutating it would bypass the legacy Parameter storage.

        This property guarantees freshness via the B7.5 pattern: the mirror
        method is re-run before each access to ensure the returned pydantic
        data reflects current state of modules and nested data structures,
        matching the pattern that mirror freshness is the mirror's
        responsibility (see design.md).
        """
        # specs/system/004-io-model-migration/ RM2: re-mirror modules to
        # capture any mutations deep in the module tree (MN8/B7.5 pattern -- see
        # Module.data for the per-register parallel).
        self.__mirror_modules_to_base()
        self.__mirror_next_module_global_field_index_to_base()
        return self.__base

    @property
    def span_memory_units(self: _T):
        return self.__element.size_memory_units

    @property
    def start_address(self: _T):
        return self.__element.start_address

    def add_module(self: _T, name):
        """
        Create a module with the specified name.

        :param name: Name of the new module.

        :return: The created module.
        """
        this_module = Module(self.__memory_space, self.set_collection)

        structured_name, next_index = StructuredName.next_module_global_field(
            self.set_collection.next_module_global_field_index
        )
        this_module._assign_structured_name(structured_name)
        self.set_collection.next_module_global_field_index = next_index

        self.set_collection.module_set.add(this_module)
        this_module["name"] = name
        self.__validate_added_module(this_module)

        self.__data["modules"].value[this_module["name"]] = this_module

        log.debug("Notifying on module change in register map")
        self.review_size_change()

        # specs/system/004-io-model-migration/ RM2: mirror the added module
        # onto RegisterMapData.modules.
        self.__mirror_modules_to_base()
        # specs/system/004-io-model-migration/ RM4: defensive mirror
        # (primary freshness via data getter + to_yaml_data re-run).
        self.__mirror_next_module_global_field_index_to_base()

        return this_module

    def __validate_added_module(self: _T, module):
        found_modules = [
            x["name"]
            for x in self.__data["modules"].value.values()
            if x["name"] == module["name"]
        ]

        if len(found_modules) != 0:
            raise ConfigurationError(
                "Created module names must be unique within a register map, "
                + repr(module["name"])
            )

    def review_address_change(self: _T):
        """
        Propagate a memory space base address change.
        """
        modules_parameter = typing.cast(
            ModulesParameter, self.__data["modules"]
        )
        if modules_parameter.first_element is not None:
            modules_parameter.first_element.end_address = (
                self.__memory_space.base_address - 1
            )

    def review_size_change(self: _T):
        start_address = self.__memory_space.base_address
        # Assume the map has size 0
        end_address = start_address - 1
        for this_module in self.__data["modules"].value.values():
            if this_module.end_address > end_address:
                end_address = this_module.end_address

        self.__element.size_memory_units = MemorySize(
            end_address - start_address + 1
        )

    def __getitem__(self: _T, item):
        if item in _BASE_READ_KEYS:
            # specs/system/004-io-model-migration/ RM3a: read through the
            # pydantic model. On a non-str write the mirror is skipped (RM1's
            # permissive guard, hardening deferred to task 15.5), so __getitem__
            # returns __base's value and the stale non-str legacy value is not
            # observable here.
            return getattr(self.__base, _BASE_READ_KEYS[item])
        return self.__data[item].value

    def __setitem__(self: _T, key, value):
        self.__data[key].value = value

        # specs/system/004-io-model-migration/ RM1: mirror description/summary
        # onto the pydantic model when the value is a str (legacy permissive
        # decode keeps working); strict typing is a later slice.
        if (key in ("description", "summary")) and isinstance(value, str):
            setattr(self.__base, key, value)

    @classmethod
    def from_data(cls: typing.Type[_T], model: RegisterMapData) -> _T:
        """Build a RegisterMap directly from an already-validated
        RegisterMapData.

        This is the typed-attribute-reading alternative to the legacy
        dict-based from_yaml_data path, used after io_model validation has
        already occurred. Mirrors Module.from_data/Register.from_data/
        Field.from_data's pattern (specs/system/004-io-model-migration/
        RM5.5).
        """
        this_map = cls()

        # Memory space acquisition must occur first because it is used by
        # module acquisition. Use RM5.0's _wrap to identity-share the
        # already-validated model.
        this_map.__memory_space = MemoryConfiguration._wrap(model.memory_space)
        this_map.__memory_space.size_change_notifier.add_observer(
            this_map.__size_observer
        )
        this_map.__memory_space.address_change_notifier.add_observer(
            this_map.__address_observer
        )
        this_map.__base.memory_space = this_map.__memory_space.data

        this_map["description"] = model.description
        this_map["summary"] = model.summary

        modules_parameter = ModulesParameter(this_map)
        for module_encapsulation in model.modules:
            module = Module.from_data(
                module_encapsulation.module,
                this_map.__memory_space,
                this_map.set_collection,
            )
            modules_parameter.value[module["name"]] = module
        this_map.__data["modules"] = modules_parameter
        this_map.__mirror_modules_to_base()

        this_map.set_collection.next_module_global_field_index = (
            model.next_module_global_field_index
        )
        this_map.__mirror_next_module_global_field_index_to_base()

        this_map.review_address_change()
        this_map.review_size_change()

        return this_map

    @classmethod
    def from_yaml_data(
        cls: typing.Type[_T], yaml_data: dict, optional: bool = False
    ) -> _T:
        if (not optional) and (cls.__key_name not in yaml_data.keys()):
            raise ParseError("RegisterMap is not defined in yaml data")
        elif cls.__key_name in yaml_data.keys():
            validated = RegisterMapData.load(yaml_data[cls.__key_name])
            return cls.from_data(validated)

        return cls()

    def to_yaml_data(self: _T) -> dict:
        """
        Encode RegisterMap ready for use with yaml.dump.

        Replaces the per-element legacy encode chain (slice RM6). Routes
        through model_dump on the pydantic io_model backing store, then
        injects each module's and register's computed keys and strips any
        empty `userDefined` mapping (see `_encode_register_entry`'s own
        docstring for why exclude_none=True alone cannot do this for
        `user_defined`).

        :return: Encoded YAML data structure
        """
        base = self.data
        dumped = base.model_dump(by_alias=True, exclude_none=True)

        # specs/system/004-io-model-migration/ RM6 bugfix: exclude_none=True
        # applies recursively, so it also drops memory_space's Optional
        # addressBits/pageSizeMemoryUnits whenever they're unset. Legacy
        # always emitted them explicitly as null (deleted
        # MemoryConfiguration.to_yaml_data(), tests/ci/export/yaml/
        # expected-export.yml) -- restore that unconditionally, unlike
        # description/summary which the RN4/MN4/RM3a precedent lets
        # normalize to "".
        dumped["memory_space"]["addressBits"] = base.memory_space.address_bits
        dumped["memory_space"]["pageSizeMemoryUnits"] = (
            base.memory_space.page_size_memory_units
        )

        for module_entry, live_module in zip(
            dumped["modules"], self["modules"].values()
        ):
            module_dict = module_entry["module"]
            # Ensure "name" is always present (exclude_none may have removed it)
            if "name" not in module_dict:
                module_dict["name"] = live_module["name"]
            module_dict["_address"] = live_module.base_address
            module_dict["_spanMemoryUnits"] = live_module.span_memory_units
            if module_dict.get("userDefined") == {}:
                del module_dict["userDefined"]

            for register_entry, live_register in zip(
                module_dict["registers"], live_module["registers"].values()
            ):
                _encode_register_entry(register_entry, live_register)

        return {self.__key_name: dumped}

    def __len__(self):
        this_length = (
            len(self.set_collection.module_set)
            + len(self.set_collection.register_set)
            + len(self.set_collection.field_set)
        )

        return this_length


def load(file_name: str) -> RegisterMap:
    yaml_data = load_yaml_data(file_name)
    this_map = RegisterMap.from_yaml_data(yaml_data)

    return this_map


def save(file_name: str, register_map: RegisterMap):
    yaml_data = register_map.to_yaml_data()
    save_yaml_data(file_name, yaml_data)
