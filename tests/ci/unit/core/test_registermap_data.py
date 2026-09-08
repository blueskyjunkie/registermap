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
