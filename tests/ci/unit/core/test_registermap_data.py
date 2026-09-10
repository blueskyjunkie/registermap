"""
Test that core.RegisterMap wraps a private io_model.RegisterMap pydantic
model, observable through the read-only `data` property.
"""
#
# Copyright 2026 Russell Smiley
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

from registermap.core import io_model
from registermap.core._registermap import RegisterMap
from registermap.core.io_model import ModuleEncapsulation
from registermap.core.io_model import RegisterMap as RegisterMapData

log = logging.getLogger(__name__)


class TestRegisterMapDelegatesToRegisterMapData:
    def test_constructs_private_register_map_data_model(self):
        # specs/system/004-io-model-migration/ RM1
        data = RegisterMap().data

        assert isinstance(data, RegisterMapData)
        assert data.description == ""
        assert data.summary == ""
        assert data.modules == []

    def test_description_writes_through_to_base(self):
        # specs/system/004-io-model-migration/ RM1
        this_map = RegisterMap()
        this_map["description"] = "hello"

        assert this_map.data.description == "hello"

    def test_summary_writes_through_to_base(self):
        # specs/system/004-io-model-migration/ RM1
        this_map = RegisterMap()
        this_map["summary"] = "hello"

        assert this_map.data.summary == "hello"

    def test_add_module_mirrors_to_base(self):
        # specs/system/004-io-model-migration/ RM2: adding a module mirrors
        # it onto RegisterMap.modules as a ModuleEncapsulation wrapping that
        # module's own live ModuleData (Module.data), matching MN7's
        # per-register precedent one level down the hierarchy.
        this_map = RegisterMap()

        module = this_map.add_module("mod1")

        assert len(this_map.data.modules) == 1
        assert isinstance(this_map.data.modules[0], ModuleEncapsulation)
        assert this_map.data.modules[0].module.name == "mod1"
        assert this_map.data.modules[0].module is module.data

    def test_module_mutation_stays_fresh_in_map_data(self):
        # specs/system/004-io-model-migration/ RM2 (B7.5 staleness): the
        # mirrored module collection must reflect a field size mutated deep
        # inside a module *after* that module was added -- the same bug class
        # B7.5 fixed for Register one level down.
        this_map = RegisterMap()
        module = this_map.add_module("mod1")
        register = module.add_register("r1")
        field = register.add_field("f1", [0, 3], (0, 3))
        assert field["size"] == 4

        field["size"] = 8

        mirrored_field_sizes = [
            field_encapsulation.field.size
            for module_encapsulation in this_map.data.modules
            for register_encapsulation in (
                module_encapsulation.module.registers
            )
            for field_encapsulation in (
                register_encapsulation.register.bit_fields
            )
        ]

        assert mirrored_field_sizes == [8]

    def test_memory_space_shared_with_core_memory_configuration(self):
        # specs/system/004-io-model-migration/ RM1: __base.memory_space is
        # the *same* pydantic instance held by the migrated core
        # MemoryConfiguration, not a copy.
        this_map = RegisterMap()

        assert isinstance(this_map.memory.data, io_model.MemoryConfiguration)
        assert this_map.data.memory_space is this_map.memory.data


class TestRegisterMapDataMemorySpaceSharedAfterYamlDecode:
    """RM1 (specs/system/004-io-model-migration/): the decode path
    (`RegisterMap.from_yaml_data`'s `acquire_memory_space`) swaps
    `self.__memory_space` for a fresh instance, so the `__base.memory_space`
    identity must be re-wired to the new inner model too.
    """

    def test_decoded_map_shares_memory_space_instance(self):
        # specs/system/004-io-model-migration/ RM1
        source = RegisterMap()
        source["description"] = "a description"
        source.add_module("m0")

        encoded = source.to_yaml_data()
        loaded = RegisterMap.from_yaml_data(encoded)

        assert loaded.data.memory_space is loaded.memory.data


class TestRegisterMapDataModulesPopulatedOnYamlDecode:
    """RM2 (specs/system/004-io-model-migration/): decoding a map from YAML
    (`RegisterMap.from_yaml_data`'s `acquire_modules`) must mirror the loaded
    module set onto the pydantic `RegisterMap.modules`
    (`map.data.modules`), not just the legacy `ModulesParameter`.
    """

    def test_decoded_map_mirrors_modules_to_base(self):
        # specs/system/004-io-model-migration/ RM2
        source = RegisterMap()
        module_0 = source.add_module("m0")
        module_0.add_register("r0")
        module_1 = source.add_module("m1")
        module_1.add_register("r1")

        encoded = source.to_yaml_data()
        loaded = RegisterMap.from_yaml_data(encoded)

        loaded_module_names = [
            module_encapsulation.module.name
            for module_encapsulation in loaded.data.modules
        ]

        assert loaded_module_names == ["m0", "m1"]


class TestRegisterMapScalarReadFlip:
    """RM3a (specs/system/004-io-model-migration/): `description`/`summary`
    read from the pydantic backing model (`map.data`), not the legacy
    `Parameter` dict -- both on `__getitem__` and in the `to_yaml_data`
    encode. Mirrors Module slice MN4
    (`tests/ci/unit/core/elements/module/test_module_data.py`).
    """

    def test_description_read_flips_to_base(self):
        # specs/system/004-io-model-migration/ RM3a
        this_map = RegisterMap()
        this_map["description"] = "x"

        # Mutating __base directly is not the supported path, but it is the
        # cleanest way to prove the read comes from __base and not the legacy
        # Parameter.
        setattr(this_map.data, "description", "changed")

        assert this_map["description"] == "changed"

    def test_summary_read_flips_to_base(self):
        # specs/system/004-io-model-migration/ RM3a
        this_map = RegisterMap()
        this_map["summary"] = "x"

        setattr(this_map.data, "summary", "changed")

        assert this_map["summary"] == "changed"

    def test_yaml_encode_description_reads_from_base(self):
        # specs/system/004-io-model-migration/ RM3a
        this_map = RegisterMap()
        this_map["description"] = "x"
        this_map.data.description = "changed"

        encoded = this_map.to_yaml_data()

        assert encoded["registermap"]["description"] == "changed"

    def test_yaml_encode_summary_reads_from_base(self):
        # specs/system/004-io-model-migration/ RM3a
        this_map = RegisterMap()
        this_map["summary"] = "x"
        this_map.data.summary = "changed"

        encoded = this_map.to_yaml_data()

        assert encoded["registermap"]["summary"] == "changed"


class TestNextModuleGlobalFieldIndexMirroredToRegisterMapData:
    """RM4 (specs/system/004-io-model-migration/): the map's real
    module/global-field structured-name counter, which lives on the shared
    `SetCollection` as `self.set_collection.next_module_global_field_index`
    -- bumped by `StructuredName.next_module_global_field` in `add_module`,
    inside `Register.add_field(..., is_global=True)`, and on decode by
    `acquire_next_module_global_field_index` -- must be mirrored onto the
    pydantic `RegisterMapData.next_module_global_field_index`
    (`map.data.next_module_global_field_index`, alias
    `nextModuleGlobalFieldIndex`, default 0), which is never updated today.
    This is the exact analogue of Register slice RN13 and Module slice MN9,
    one level up the hierarchy. Because the global-field bump happens deep
    inside `Register.add_field` -- a write site `RegisterMap` cannot hook --
    freshness is the `.data` getter's responsibility (re-run at read /
    encode time), not a write-site hook.
    """

    def test_add_module_mirrors_counter_to_register_map_data(self):
        # specs/system/004-io-model-migration/ RM4
        this_map = RegisterMap()

        this_map.add_module("m0")

        assert this_map.data.next_module_global_field_index == 1

        this_map.add_module("m1")

        assert this_map.data.next_module_global_field_index == 2

    def test_global_field_creation_mirrors_counter_to_register_map_data(self):
        # specs/system/004-io-model-migration/ RM4
        this_map = RegisterMap()
        module = this_map.add_module("module1")
        register = module.add_register("register1")

        register.add_field("myGlobalField", [7, 0], is_global=True)

        assert this_map.data.next_module_global_field_index == 2
        assert this_map.set_collection.next_module_global_field_index == 2

    def test_decoded_map_mirrors_counter_to_register_map_data(self):
        # specs/system/004-io-model-migration/ RM4
        source = RegisterMap()
        module_1 = source.add_module("module1")
        register = module_1.add_register("register1")
        register.add_field("g", [7, 0], is_global=True)
        source.add_module("module2")

        encoded = source.to_yaml_data()
        loaded = RegisterMap.from_yaml_data(encoded)

        assert loaded.data.next_module_global_field_index == 3
