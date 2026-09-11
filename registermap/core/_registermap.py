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
from ..export.io.yaml.parameters.encode import parameter
from ..export.io.yaml.parameters.parse import integer_parameter
from ..export.io.yaml.stream import load as load_yaml_data
from ..export.io.yaml.stream import save as save_yaml_data
from ._parameters import ElementsParameter, ModulesParameter
from .elements.module import Module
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
    def from_yaml_data(
        cls: typing.Type[_T], yaml_data: dict, optional: bool = False
    ) -> _T:
        def acquire_memory_space(this_data):
            nonlocal this_map
            this_map.__memory_space = MemoryConfiguration.from_yaml_data(
                this_data
            )
            this_map.__memory_space.size_change_notifier.add_observer(
                this_map.__size_observer
            )
            this_map.__memory_space.address_change_notifier.add_observer(
                this_map.__address_observer
            )
            # specs/system/004-io-model-migration/ RM1: re-wire the pydantic
            # model's memory_space to the newly-loaded MemoryConfiguration
            # instance's __base, so they remain identity-shared.
            this_map.__base.memory_space = this_map.__memory_space.data

        def acquire_description(this_data):
            nonlocal this_map
            this_map.__data["description"] = Parameter.from_yaml_data(
                this_data, "description", optional=True
            )
            # specs/system/004-io-model-migration/ RM1: mirror onto pydantic
            # when the value is a str (legacy permissive decode).
            if isinstance(this_map.__data["description"].value, str):
                this_map.__base.description = this_map.__data[
                    "description"
                ].value

        def acquire_modules(this_data):
            nonlocal this_map
            this_map.__data["modules"] = ModulesParameter.from_yaml_data(
                this_data,
                this_map,
                this_map.__memory_space,
                this_map.set_collection,
                optional=True,
            )
            # specs/system/004-io-model-migration/ RM2: the load path bypasses
            # __setitem__, so mirror the just-parsed modules explicitly.
            this_map.__mirror_modules_to_base()

        def acquire_next_module_global_field_index(this_data):
            nonlocal this_map

            def record_value(value):
                nonlocal this_map
                this_map.set_collection.next_module_global_field_index = value

            integer_parameter(
                this_data,
                "nextModuleGlobalFieldIndex",
                record_value,
                optional=True,
            )
            # specs/system/004-io-model-migration/ RM4: defensive mirror
            # (primary freshness via data getter + to_yaml_data re-run).
            this_map.__mirror_next_module_global_field_index_to_base()

        def acquire_summary(this_data):
            nonlocal this_map
            this_map.__data["summary"] = Parameter.from_yaml_data(
                this_data, "summary", optional=True
            )
            # specs/system/004-io-model-migration/ RM1: mirror onto pydantic
            # when the value is a str (legacy permissive decode).
            if isinstance(this_map.__data["summary"].value, str):
                this_map.__base.summary = this_map.__data["summary"].value

        this_map = cls()
        if (not optional) and (cls.__key_name not in yaml_data.keys()):
            raise ParseError("RegisterMap is not defined in yaml data")
        elif cls.__key_name in yaml_data.keys():
            # specs/system/004-io-model-migration/ RM5.1: io_model.RegisterMap
            # is now the validation gate (FR-1), validating before any
            # legacy acquire_* chain runs. normalized_data from model_dump()
            # is passed to acquire_* instead of the raw yaml_data, ensuring
            # consistent parsing. exclude_none=True is load-bearing: several
            # io_model sub-models declare legitimately-absent-on-disk fields
            # as Optional[...] = None, and the legacy acquire_*/string_parameter
            # helpers gate on dict-key presence (not None value), so a None
            # value serialized as key: null is misread as "present" and crashes.
            validated = RegisterMapData.load(yaml_data[cls.__key_name])
            # mode="json" is load-bearing: BitRangeData (io_model/_bitrange.py)
            # and StructuredName (io_model/_names.py) both rely solely on a bare
            # to_string_ser_schema() pydantic-core annotation (no explicit
            # field_serializer), which only stringifies under json-mode dumping.
            # Plain model_dump(by_alias=True, exclude_none=True) [pydantic's
            # default "python" mode] would leave bitmap entries' destination/
            # source (and any destinationId that resolved to a live
            # StructuredName instance) as live Python objects instead of the
            # plain strings the legacy acquire_bit_map closure
            # (core/elements/register/_register.py) requires. (This is scoped to
            # this shim's throwaway decode-side dict only — does not affect
            # FieldData.reset_value's HexInt on-disk encoding, since the real
            # encode path Field.__encode_core_parameters always re-wraps HexInt
            # fresh from live state regardless of this intermediate dict's
            # contents — and is unrelated to RM6's later differently-scoped
            # model_dump(by_alias=True, exclude_none=True) encode call (no mode
            # kwarg there), which serializes live __base state directly for
            # on-disk output, not this decode-side normalization.)
            normalized_data = validated.model_dump(
                by_alias=True, exclude_none=True, mode="json"
            )

            # Flatten userDefined dicts back to top-level for legacy acquire_*
            # functions, which expect user parameters at the top level (not
            # nested under userDefined). Walk the nested structure and merge
            # userDefined contents into parent dicts.
            # DISPOSABLE SCAFFOLDING (RM5.1 shim): this whole
            # normalize-then-reparse step (the `io_model.RegisterMap.load()` +
            # `model_dump()` + `flatten_user_defined()` sequence) is RM5.1's
            # shim, deleted in its entirety by slice RM5.5 once every level
            # (Field/Register/Module/RegisterMap) reads the validated io_model
            # objects directly instead of re-parsing a dict — see
            # specs/system/004-io-model-migration/design.md's RM5 bullet
            # ("Plan B: shim, then retire").
            def flatten_user_defined(data: typing.Any) -> None:
                if isinstance(data, dict):
                    for key, value in list(data.items()):
                        if key == "userDefined" and isinstance(value, dict):
                            # Merge userDefined contents into parent
                            for user_key, user_value in value.items():
                                data[user_key] = user_value
                            # Remove the now-empty userDefined dict
                            del data[key]
                        elif isinstance(value, (dict, list)):
                            flatten_user_defined(value)
                elif isinstance(data, list):
                    for item in data:
                        flatten_user_defined(item)

            flatten_user_defined(normalized_data)

            # Memory space acquisition must occur first because it is used by
            # module acquisition
            acquire_memory_space(normalized_data)

            acquire_description(normalized_data)
            acquire_summary(normalized_data)

            acquire_modules(normalized_data)
            acquire_next_module_global_field_index(normalized_data)

            this_map.review_address_change()
            this_map.review_size_change()

        return this_map

    def to_yaml_data(self: _T) -> dict:
        # specs/system/004-io-model-migration/ RM2: defensive symmetry re-mirror
        # (DEFENSIVE, NOT a staleness fix -- to_yaml_data still serializes
        # `modules` from the legacy ModulesParameter, and the data property
        # getter already self-refreshes). Matches MN7/MN8's encode-time re-run
        # framing.
        self.__mirror_modules_to_base()
        # specs/system/004-io-model-migration/ RM4: defensive re-mirror of
        # the counter at encode time (symmetry with RM2's pattern).
        self.__mirror_next_module_global_field_index_to_base()

        yaml_data: dict = {self.__key_name: {}}

        parameters = list()
        for key, parameter_data in self.__data.items():
            if key in _BASE_READ_KEYS:
                # specs/system/004-io-model-migration/ RM3a: serialize from
                # the pydantic model (same insertion order as before). An
                # omitted-on-decode description/summary was None on the legacy
                # path (serialized null); __base normalizes it to "".
                parameter_yaml_data = parameter(
                    key, getattr(self.__base, _BASE_READ_KEYS[key])
                )
            else:
                parameter_yaml_data = parameter_data.to_yaml_data()

            if parameter_yaml_data is not None:
                parameters.append(parameter_yaml_data)

        yaml_data[self.__key_name].update(self.__memory_space.to_yaml_data())
        for this_parameter in parameters:
            yaml_data[self.__key_name].update(this_parameter)

        yaml_data[self.__key_name]["nextModuleGlobalFieldIndex"] = (
            self.set_collection.next_module_global_field_index
        )

        return yaml_data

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
