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

    def test_non_str_description_left_unmirrored(self, this_context):
        # MN1: the mirror is str-guarded -- a non-str legacy value must not
        # raise and must not land on the pydantic model, while the legacy
        # path still round-trips the value unchanged this slice.
        # specs/system/004-io-model-migration/ MN1
        self.module["description"] = 42

        assert self.module.data.description == ""
        assert self.module["description"] == 42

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
