#
# Copyright 2017 Russell Smiley
#
# This file is part of registerMap.
#
# registerMap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registerMap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
#

import logging

import pytest

from registermap.core.elements.module import Module
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection
from registermap.exceptions import ParseError
from tests.ci.unit.core.elements.mock_observer import MockObserver

from .mocks import MockPreviousModule

log = logging.getLogger(__name__)


class TestModuleYamlLoadSave:
    @pytest.fixture()
    def this_context(self):
        self.observer = MockObserver()
        self.previous_module = MockPreviousModule(end_address=0x0)
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)

        self.under_test.previous_element = self.previous_module
        self.under_test["name"] = "module"
        self.under_test.size_change_notifier.add_observer(self.observer)

        self.set_collection.module_set.add(self.under_test)

        self.acquired_set_collection = SetCollection()

    def test_encode_decode(self, this_context):
        self.under_test["constraints"]["fixedAddress"] = 0x10
        self.create_register("r1")

        encoded_yaml_data = self.under_test.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))
        decoded_module = Module.from_yaml_data(
            encoded_yaml_data, self.test_space, self.acquired_set_collection
        )

        assert (
            decoded_module["constraints"]["fixedAddress"]
            == self.under_test["constraints"]["fixedAddress"]
        )
        assert decoded_module["description"] == self.under_test["description"]
        assert decoded_module["summary"] == self.under_test["summary"]

        assert len(self.acquired_set_collection.module_set) == 1

        decoded_module.previous_element = self.previous_module
        # No exceptions should be thrown
        decoded_module.review_address_change()

    def create_register(self, name):
        self.under_test.add_register(name)

        self.under_test["registers"][name]["constraints"]["fixedAddress"] = 0x10
        self.under_test["registers"][name]["description"] = "some description"
        self.under_test["registers"][name]["mode"] = "ro"
        self.under_test["registers"][name]["public"] = False
        self.under_test["registers"][name]["summary"] = "a summary"

        self.under_test["registers"][name].add_field("f1", [3, 5], (3, 5))
        self.under_test["registers"][name].add_field("f2", [7, 7], (7, 7))

    def test_from_bad_yaml_data(self, this_context):
        yaml_data = {"mode": "ro"}

        with pytest.raises(
            ParseError, match="^Yaml data does not specify module"
        ):
            Module.from_yaml_data(
                yaml_data, self.test_space, self.acquired_set_collection
            )

    def test_from_optional_yaml_data(self, this_context):
        yaml_data = {"mode": "ro"}

        decoded_module = Module.from_yaml_data(
            yaml_data,
            self.test_space,
            self.acquired_set_collection,
            optional=True,
        )

        assert len(decoded_module["constraints"]) == 0
        assert decoded_module["description"] == ""
        assert decoded_module["name"] is None
        assert len(decoded_module["registers"]) == 0
        assert decoded_module["summary"] == ""


class TestModuleYamlParameters:
    @pytest.fixture()
    def this_context(self):
        self.previous_module = MockPreviousModule(end_address=0x215)
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)

        self.under_test.previous_element = self.previous_module

    def test_yaml_data_address(self, this_context):
        # The address data is automatically generated so it is prefixed by '_'.
        assert self.previous_module.end_address == 0x215

        expected_name = "_address"
        expected_value = 0x216

        assert self.under_test.base_address == expected_value

        yaml_data = self.under_test.to_yaml_data()
        assert yaml_data["module"][expected_name] == expected_value

    def test_yaml_data_span(self, this_context):
        # The address data is automatically generated so it is prefixed by '_'.
        expected_name = "_spanMemoryUnits"
        expected_value = 0

        assert self.under_test.span_memory_units == expected_value

        yaml_data = self.under_test.to_yaml_data()
        assert yaml_data["module"][expected_name] == expected_value

    def test_yaml_data_none_address(self, this_context):
        test_module = Module(self.test_space, self.set_collection)

        yaml_data = test_module.to_yaml_data()
        assert yaml_data["module"]["_address"] is None


class TestLoadSaveUserDefinedParameters:
    @pytest.fixture()
    def this_context(self):
        self.previous_module = MockPreviousModule(end_address=0x0)
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)

        self.under_test.previous_element = self.previous_module
        self.under_test["name"] = "module"

        self.set_collection.module_set.add(self.under_test)

        self.acquired_set_collection = SetCollection()

    def test_encode_decode(self, this_context):
        expected_value = "some value"

        self.under_test["my-parameter"] = expected_value

        encoded_yaml_data = self.under_test.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))
        decodeddecoded_moduleodule = Module.from_yaml_data(
            encoded_yaml_data, self.test_space, self.acquired_set_collection
        )

        assert expected_value == decodeddecoded_moduleodule["my-parameter"]


class TestModuleYamlAddressRestoration:
    @pytest.fixture()
    def this_context(self):
        self.observer = MockObserver()
        self.previous_module = MockPreviousModule(end_address=0x0)
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)

        self.under_test.previous_element = self.previous_module
        self.under_test["name"] = "module"
        self.under_test.size_change_notifier.add_observer(self.observer)

        self.set_collection.module_set.add(self.under_test)

        self.acquired_set_collection = SetCollection()

    def test_encode_decode_addresses_restored(self, this_context):
        self.under_test["constraints"]["fixedAddress"] = 0x10

        r1 = self.under_test.add_register("r1")

        r1.add_field("f1", (5, 11))

        r2 = self.under_test.add_register("r2")

        r2.add_field("f2", (3, 5))
        r2.add_field("f3", (6, 7))

        encoded_yaml_data = self.under_test.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))
        decoded_module = Module.from_yaml_data(
            encoded_yaml_data, self.test_space, self.acquired_set_collection
        )

        # This is needed to have the sizes from the export registered correctly.
        decoded_module.review_address_change()
        decoded_module.review_size_change()

        assert (
            self.under_test["constraints"]["fixedAddress"]
            == decoded_module["constraints"]["fixedAddress"]
        )
        assert self.under_test["description"] == decoded_module["description"]
        assert self.under_test["summary"] == decoded_module["summary"]

        assert 1 == len(self.acquired_set_collection.module_set)

        decoded_r1 = decoded_module["registers"]["r1"]
        assert r1.start_address == decoded_r1.start_address

        decoded_r2 = decoded_module["registers"]["r2"]
        assert r2.start_address == decoded_r2.start_address
