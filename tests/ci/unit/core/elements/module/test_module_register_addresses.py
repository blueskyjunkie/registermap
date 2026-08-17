#
# Copyright 2018 Russell Smiley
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

import pytest

from registermap.core.elements.module import Module
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection
from registermap.exceptions import ConfigurationError
from tests.ci.unit.core.elements.mock_observer import MockObserver

from .mocks import MockPreviousModule


class TestModuleAddRegisterNoneAddresses:
    @pytest.fixture()
    def this_context(self):
        self.previous_module = MockPreviousModule(end_address=None)
        self.observer = MockObserver()
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)

        self.under_test.previous_element = self.previous_module

        self.under_test.size_change_notifier.add_observer(self.observer)
        self.under_test.address_change_notifier.add_observer(self.observer)

    def test_add_single_register(self, this_context):
        expected_name = "r1"

        assert 0 == len(self.under_test["registers"])

        added_register = self.under_test.add_register(expected_name)

        assert 1 == len(self.under_test["registers"])
        assert (
            expected_name == self.under_test["registers"][expected_name]["name"]
        )
        # The addRegister method returns the created register
        assert added_register == self.under_test["registers"][expected_name]

        assert added_register.start_address is None

    def test_add_duplicate_register_raises(self, this_context):
        # A register name is unique to its module
        expected_name = "r1"
        self.under_test.add_register(expected_name)
        with pytest.raises(
            ConfigurationError,
            match="^Created register names must be unique within a module",
        ):
            self.under_test.add_register(expected_name)

    def test_add_multiple_registers_with_subsequent_concrete_address(
        self, this_context
    ):
        r1 = self.under_test.add_register("r1")
        assert r1.start_address is None
        r2 = self.under_test.add_register("r2")
        assert r2.start_address is None

        previous_module = MockPreviousModule(end_address=0x10)

        self.under_test.previous_element = previous_module

        assert 0x11 == self.under_test.base_address
        assert 0x11 == r1.start_address
        assert 0x12 == r2.start_address


class TestModuleAddRegisterConcreteAddresses:
    @pytest.fixture()
    def this_context(self):
        self.previous_module = MockPreviousModule(end_address=0x10)
        self.observer = MockObserver()
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)

        self.under_test.previous_element = self.previous_module

        self.under_test.size_change_notifier.add_observer(self.observer)
        self.under_test.address_change_notifier.add_observer(self.observer)

    def test_add_single_register(self, this_context):
        expected_name = "r1"

        assert 0 == len(self.under_test["registers"])

        added_register = self.under_test.add_register(expected_name)

        assert 1 == len(self.under_test["registers"])
        assert (
            expected_name == self.under_test["registers"][expected_name]["name"]
        )
        # The addRegister method returns the created register
        assert added_register == self.under_test["registers"][expected_name]

        assert self.under_test.base_address == added_register.start_address

    def test_add_register_after_multibyte(self, this_context):
        r1 = self.under_test.add_register("r1")

        r1.add_field("f1", (0, 10))

        assert self.under_test.base_address == r1.start_address
        assert 2 == r1.size_memory_units

        r2 = self.under_test.add_register("r2")

        expected_r2_address = (
            self.under_test.base_address + r1.size_memory_units
        )

        assert expected_r2_address == r2.start_address
