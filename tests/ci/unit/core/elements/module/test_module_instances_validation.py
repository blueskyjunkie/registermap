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

import pytest

from registermap import RegisterMap
from registermap.core.elements.module import Module
from registermap.core.io_model import RegisterMap as RegisterMapData
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection
from registermap.exceptions import ConfigurationError

from .mocks import MockPreviousModule


class TestModuleInstancesValidation:
    @pytest.fixture()
    def this_context(self):
        self.previous_module = MockPreviousModule(end_address=0x10)

        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)
        self.under_test["name"] = "module"
        self.under_test.previous_element = self.previous_module

        r1 = self.under_test.add_register("r1")
        r1.add_field("r1f1", (2, 4))

        self.under_test["instances"] = 3

    @pytest.mark.parametrize("bad_value", [0, -1])
    def test_non_positive_instances_raises_configuration_error(
        self, this_context, bad_value
    ):
        with pytest.raises(ConfigurationError):
            self.under_test["instances"] = bad_value

    @pytest.mark.parametrize("bad_value", [0, -1])
    def test_rejected_instances_leave_value_unchanged(
        self, this_context, bad_value
    ):
        with pytest.raises(ConfigurationError):
            self.under_test["instances"] = bad_value

        assert 3 == self.under_test["instances"]

    @pytest.mark.parametrize("bad_value", [0, -1])
    def test_rejected_instances_leave_base_addresses_unchanged(
        self, this_context, bad_value
    ):
        expected = list(self.under_test.instance_base_addresses)

        with pytest.raises(ConfigurationError):
            self.under_test["instances"] = bad_value

        assert expected == self.under_test.instance_base_addresses

    def test_valid_assignment_works_after_rejected_assignment(
        self, this_context
    ):
        with pytest.raises(ConfigurationError):
            self.under_test["instances"] = 0

        self.under_test["instances"] = 2

        assert 2 == len(self.under_test.instance_base_addresses)


class _RaisingSizeObserver:
    """Size observer that raises while the module holds a trigger count."""

    def __init__(self, module, trigger_instances):
        self.__module = module
        self.__trigger = trigger_instances

    def update(self, observable, arguments=None):
        if self.__module["instances"] == self.__trigger:
            raise RuntimeError("size observer failure")


class TestModuleInstancesRollbackOnObserverFailure:
    @pytest.fixture()
    def this_context(self):
        self.register_map = RegisterMap()
        self.under_test = self.register_map.add_module("module")
        self.under_test.add_register("r1").add_field("r1f1", (0, 7))
        self.under_test["instances"] = 3

        self.expected_addresses = list(self.under_test.instance_base_addresses)
        self.under_test.size_change_notifier.add_observer(
            _RaisingSizeObserver(self.under_test, 5)
        )

    def _yaml_instances(self):
        return self.register_map.to_yaml_data()["registermap"]["modules"][0][
            "module"
        ]["instances"]

    def test_failed_assignment_rolls_back_all_instance_state(
        self, this_context
    ):
        with pytest.raises(RuntimeError):
            self.under_test["instances"] = 5

        assert 3 == self.under_test["instances"]
        assert 3 == self._yaml_instances()
        assert (
            self.expected_addresses == self.under_test.instance_base_addresses
        )

    def test_valid_assignment_works_after_failed_assignment(self, this_context):
        with pytest.raises(RuntimeError):
            self.under_test["instances"] = 5

        self.under_test["instances"] = 2

        assert 2 == self.under_test["instances"]
        assert 2 == self._yaml_instances()
        assert 2 == len(self.under_test.instance_base_addresses)


class TestModuleInstancesTypeValidation:
    @pytest.fixture()
    def this_context(self):
        self.register_map = RegisterMap()
        self.under_test = self.register_map.add_module("module")
        self.under_test.add_register("r1").add_field("r1f1", (0, 7))
        self.under_test["instances"] = 3

    def _yaml_instances(self):
        return self.register_map.to_yaml_data()["registermap"]["modules"][0][
            "module"
        ]["instances"]

    @pytest.mark.parametrize("bad_value", [False, 2.0, "2", None])
    def test_non_int_instances_raises_configuration_error(
        self, this_context, bad_value
    ):
        with pytest.raises(ConfigurationError):
            self.under_test["instances"] = bad_value

    @pytest.mark.parametrize("bad_value", [False, 2.0, "2", None])
    def test_rejected_non_int_leaves_value_unchanged(
        self, this_context, bad_value
    ):
        with pytest.raises(ConfigurationError):
            self.under_test["instances"] = bad_value

        assert 3 == self.under_test["instances"]

    @pytest.mark.parametrize("bad_value", [False, 2.0, "2", None])
    def test_rejected_non_int_leaves_base_addresses_unchanged(
        self, this_context, bad_value
    ):
        expected = list(self.under_test.instance_base_addresses)

        with pytest.raises(ConfigurationError):
            self.under_test["instances"] = bad_value

        assert expected == self.under_test.instance_base_addresses

    @pytest.mark.parametrize("bad_value", [False, 2.0, "2", None])
    def test_rejected_non_int_leaves_yaml_data_unchanged(
        self, this_context, bad_value
    ):
        with pytest.raises(ConfigurationError):
            self.under_test["instances"] = bad_value

        assert 3 == self._yaml_instances()


class TestLoadRejectsNonPositiveInstances:
    @staticmethod
    def _load_yaml_data(document):
        return RegisterMap.from_yaml_data(document)

    @staticmethod
    def _load_model_validate(document):
        return RegisterMap.from_data(
            RegisterMapData.model_validate(document["registermap"])
        )

    @pytest.fixture(params=["from_yaml_data", "model_validate"])
    def loader(self, request):
        return {
            "from_yaml_data": self._load_yaml_data,
            "model_validate": self._load_model_validate,
        }[request.param]

    @pytest.mark.parametrize("bad_value", [0, -1])
    def test_non_positive_instances_raises_configuration_error(
        self, loader, bad_value
    ):
        source = RegisterMap()
        module = source.add_module("m0")
        module.add_register("r0").add_field("f0", (0, 7))
        document = source.to_yaml_data()
        document["registermap"]["modules"][0]["module"]["instances"] = bad_value

        with pytest.raises(ConfigurationError):
            loader(document)


class TestLoadRejectsNonIntInstances:
    @staticmethod
    def _load_yaml_data(document):
        return RegisterMap.from_yaml_data(document)

    @staticmethod
    def _load_model_validate(document):
        return RegisterMap.from_data(
            RegisterMapData.model_validate(document["registermap"])
        )

    @pytest.fixture(params=["from_yaml_data", "model_validate"])
    def loader(self, request):
        return {
            "from_yaml_data": self._load_yaml_data,
            "model_validate": self._load_model_validate,
        }[request.param]

    @pytest.mark.parametrize("bad_value", [True, False, "2", "0", 2.0, None])
    def test_non_int_instances_raises_configuration_error(
        self, loader, bad_value
    ):
        source = RegisterMap()
        module = source.add_module("m0")
        module.add_register("r0").add_field("f0", (0, 7))
        document = source.to_yaml_data()
        document["registermap"]["modules"][0]["module"]["instances"] = bad_value

        with pytest.raises(ConfigurationError):
            loader(document)
