"""
Test that Module delegates its core parameters to the io_model ModuleData
model, observable through the public `data` property.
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

import pytest

from registermap.core.elements.module import Module
from registermap.core.io_model import ModuleData, StructuredName
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection
from registermap.exceptions import ConfigurationError

log = logging.getLogger(__name__)


class TestModuleDelegatesToModuleData:
    @pytest.fixture()
    def this_context(self):
        self.module = Module(MemoryConfiguration(), SetCollection())

    def test_constructs_private_module_data_model(self, this_context):
        # MN1: the public `data` property exposes the pydantic model so the
        # delegation is observable without private access.
        # specs/system/004-io-model-migration/ MN1
        data = self.module.data

        assert isinstance(data, ModuleData)
        assert data.description == ""
        assert data.summary == ""
        assert data.name is None
        assert data.structured_name is None
        assert data.instances == 1

    def test_description_writes_through_to_base(self, this_context):
        # specs/system/004-io-model-migration/ MN1
        self.module["description"] = "hi"

        assert self.module.data.description == "hi"

    def test_summary_writes_through_to_base(self, this_context):
        # specs/system/004-io-model-migration/ MN1
        self.module["summary"] = "hi"

        assert self.module.data.summary == "hi"

    def test_name_writes_through_to_base(self, this_context):
        # specs/system/004-io-model-migration/ MN2
        self.module["name"] = "m"

        assert self.module.data.name == "m"

    def test_assigns_structured_name_to_base(self, this_context):
        # structured_name is assigned once by the owning container via
        # _assign_structured_name, the cross-class owner contract. The public
        # `data` / `structured_name` surfaces observe what the caller
        # assigned.
        # specs/system/004-io-model-migration/ MN1
        self.module._assign_structured_name(StructuredName("m0"))

        assert self.module.data.structured_name == StructuredName("m0")
        assert self.module.structured_name == StructuredName("m0")

    def test_instances_writes_through_to_base(self, this_context):
        # specs/system/004-io-model-migration/ MN3
        self.module["instances"] = 4

        assert self.module.data.instances == 4

    @pytest.mark.parametrize("key", ["description", "summary", "name"])
    def test_non_str_scalar_setitem_raises(self, this_context, key):
        # specs/system/004-io-model-migration/ MN4: description/summary/name
        # now read from __base unconditionally, so a non-str value can no
        # longer be tolerated on the legacy path (it would silently normalize
        # to the base default on read). Reject it with a type error at the
        # boundary instead -- Field B3 precedent. Supersedes MN1's
        # test_non_str_description_left_unmirrored.
        with pytest.raises(ConfigurationError, match="must be a string"):
            self.module[key] = 42

    @pytest.mark.parametrize("key", ["description", "summary", "name"])
    def test_scalar_read_flips_to_base(self, this_context, key):
        # specs/system/004-io-model-migration/ MN4: __getitem__ reads the
        # scalar from the pydantic model.
        self.module[key] = "value-{0}".format(key)

        # Mutating __base directly is not the supported path, but it is the
        # cleanest way to prove the read comes from __base and not the legacy
        # Parameter.
        setattr(self.module.data, key, "changed")

        assert self.module[key] == "changed"

    def test_canonical_id_reads_name_from_base(self, this_context):
        # specs/system/004-io-model-migration/ MN4
        self.module["name"] = "m"
        setattr(self.module.data, "name", "changed")

        assert self.module.canonical_id == "changed"

    def test_instances_read_flips_to_base(self, this_context):
        # specs/system/004-io-model-migration/ MN4
        self.module["instances"] = 4
        self.module.data.instances = 7

        assert self.module["instances"] == 7

    def test_bool_instances_left_unmirrored(self, this_context):
        # specs/system/004-io-model-migration/ MN3: the __setitem__ mirror is
        # int-guarded AND bool-guarded (isinstance(True, int) is True, and
        # ModuleData has no validate_assignment) -- a bool must not land on the
        # pydantic model, while the legacy Parameter path still holds it.
        self.module["instances"] = True

        # `True == 1`, so an equality check would pass even if the bool leaked
        # through -- assert on the type to actually pin the bool exclusion.
        assert self.module.data.instances == 1
        assert type(self.module.data.instances) is int
        assert not isinstance(self.module.data.instances, bool)
        # MN4: a bool was never mirrored, so the read-flip falls back to the
        # legacy Parameter path for it rather than returning __base's default.
        assert self.module["instances"] is True


class TestModuleDataPopulatedOnYamlDecode:
    """MN1 (specs/system/004-io-model-migration/): decoding a module from
    YAML (`Module.from_yaml_data`) must populate the pydantic `ModuleData`
    (`module.data`) with the loaded core parameters, not just the legacy
    `Parameter` dict. Entered directly at the `Module` class boundary --
    not via `RegisterMap` -- matching how module YAML behaviour is tested in
    `tests/ci/unit/core/elements/module/test_yaml_io.py`.
    """

    def test_decoded_module_mirrors_core_parameters_to_module_data(self):
        memory_space = MemoryConfiguration()
        source_module = Module(memory_space, SetCollection())
        source_module["name"] = "module"
        source_module["description"] = "some description"
        source_module["summary"] = "a summary"

        encoded_yaml_data = source_module.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))

        decoded_module = Module.from_yaml_data(
            encoded_yaml_data, memory_space, SetCollection()
        )

        assert decoded_module.data.description == "some description"
        assert decoded_module.data.summary == "a summary"

    def test_decoded_module_mirrors_name_to_module_data(self):
        # specs/system/004-io-model-migration/ MN2
        memory_space = MemoryConfiguration()
        source_module = Module(memory_space, SetCollection())
        source_module["name"] = "module"

        encoded_yaml_data = source_module.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))

        decoded_module = Module.from_yaml_data(
            encoded_yaml_data, memory_space, SetCollection()
        )

        assert decoded_module.data.name == "module"

    def test_decoded_module_does_not_yet_mirror_instances(self):
        # specs/system/004-io-model-migration/ MN3: instances YAML decode is
        # deferred -- `instances` has no decode handler, so a decoded module
        # does NOT read `instances` back from YAML yet.
        memory_space = MemoryConfiguration()
        source_module = Module(memory_space, SetCollection())
        source_module["name"] = "module"
        source_module["instances"] = 3

        encoded_yaml_data = source_module.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))

        decoded_module = Module.from_yaml_data(
            encoded_yaml_data, memory_space, SetCollection()
        )

        assert decoded_module.data.instances == 1
        assert decoded_module["instances"] == 1

    @pytest.mark.parametrize("key", ["description", "summary", "name"])
    def test_decode_non_str_scalar_raises(self, key):
        # specs/system/004-io-model-migration/ MN4: the decode path rejects a
        # non-str description/summary/name with a type error (Field B3
        # precedent) rather than tolerating it verbatim.
        memory_space = MemoryConfiguration()
        yaml_data = {
            "module": {
                "name": "module",
                "constraints": {},
                "registers": [],
                key: 42,
            }
        }

        with pytest.raises(ConfigurationError, match="must be a string"):
            Module.from_yaml_data(yaml_data, memory_space, SetCollection())

    def test_decode_omitted_description_summary_serialize_empty_string(self):
        # specs/system/004-io-model-migration/ MN4 (§6, user-approved): a
        # decoded module that OMITS optional description/summary previously
        # re-serialized `null`; after the read-flip it normalizes to "" (the
        # ModuleData default).
        memory_space = MemoryConfiguration()
        yaml_data = {
            "module": {"name": "module", "constraints": {}, "registers": []}
        }

        decoded_module = Module.from_yaml_data(
            yaml_data, memory_space, SetCollection()
        )
        reencoded = decoded_module.to_yaml_data()["module"]

        assert reencoded["description"] == ""
        assert reencoded["summary"] == ""
        assert decoded_module["description"] == ""
        assert decoded_module["summary"] == ""
