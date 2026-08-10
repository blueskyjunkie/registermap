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
from registermap.core.io_model import StructuredName
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection
from registermap.exceptions import ConfigurationError


class TestModuleStructuredNameAssignedAtCreation:
    @pytest.fixture()
    def this_context(self):
        self.register_map = RegisterMap()

    def test_first_module_assigned_m0(self, this_context):
        module = self.register_map.add_module("module1")

        assert str(module.structured_name) == "m0"

    def test_second_module_assigned_m1(self, this_context):
        self.register_map.add_module("module1")
        second_module = self.register_map.add_module("module2")

        assert str(second_module.structured_name) == "m1"

    def test_counter_persists_on_register_map(self, this_context):
        self.register_map.add_module("module1")
        self.register_map.add_module("module2")

        assert (
            self.register_map.set_collection.next_module_global_field_index == 2
        )


class TestModuleStructuredNameUnassigned:
    @pytest.fixture()
    def this_context(self):
        self.memory_space = MemoryConfiguration()
        self.set_collection = SetCollection()

        self.under_test = Module(self.memory_space, self.set_collection)

    def test_structured_name_none_before_assignment(self, this_context):
        # A bare Module() (not constructed via RegisterMap.add_module) never
        # gets a structured_name assigned -- confirms the property's
        # documented default rather than assuming assignment is automatic.
        assert self.under_test.structured_name is None


class TestModuleAssignStructuredNameGuard:
    @pytest.fixture()
    def this_context(self):
        self.memory_space = MemoryConfiguration()
        self.set_collection = SetCollection()

        self.under_test = Module(self.memory_space, self.set_collection)

    def test_assign_once_succeeds(self, this_context):
        value = StructuredName("m0")

        self.under_test._assign_structured_name(value)

        assert self.under_test.structured_name == value

    def test_reassignment_raises(self, this_context):
        self.under_test._assign_structured_name(StructuredName("m0"))

        with pytest.raises(
            ConfigurationError,
            match="^structured_name is already assigned",
        ):
            self.under_test._assign_structured_name(StructuredName("m1"))

    def test_reassignment_does_not_change_existing_value(self, this_context):
        original_value = StructuredName("m0")
        self.under_test._assign_structured_name(original_value)

        with pytest.raises(ConfigurationError):
            self.under_test._assign_structured_name(StructuredName("m1"))

        assert self.under_test.structured_name == original_value
