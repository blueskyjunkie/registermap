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
from registermap.core.elements.register import Register, RegisterInstance
from registermap.core.io_model import StructuredName
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import FieldSet, SetCollection
from registermap.exceptions import ConfigurationError


class TestRegisterStructuredNameAssignedAtCreation:
    @pytest.fixture()
    def this_context(self):
        self.register_map = RegisterMap()
        self.module = self.register_map.add_module("module1")

    def test_first_register_assigned_r0(self, this_context):
        register = self.module.add_register("register1")

        assert str(register.structured_name) == "m0.r0"

    def test_second_register_assigned_r1(self, this_context):
        self.module.add_register("register1")
        second_register = self.module.add_register("register2")

        assert str(second_register.structured_name) == "m0.r1"

    def test_counter_scoped_per_module(self, this_context):
        # Two different modules can each independently produce an "r0" --
        # the register-index counter lives on the owning Module, not shared
        # globally like next_module_global_field_index.
        second_module = self.register_map.add_module("module2")

        first_register = self.module.add_register("register1")
        second_register = second_module.add_register("register1")

        assert str(first_register.structured_name) == "m0.r0"
        assert str(second_register.structured_name) == "m1.r0"

    def test_delegation_matches_wrapped_register(self, this_context):
        register = self.module.add_register("register1")

        wrapped_register = register._RegisterInstance__register

        assert register.structured_name == wrapped_register.structured_name


class TestRegisterStructuredNameUnassigned:
    @pytest.fixture()
    def this_context(self):
        self.memory_space = MemoryConfiguration()
        self.field_set = FieldSet()

        self.under_test = Register(self.memory_space, self.field_set)

    def test_structured_name_none_before_assignment(self, this_context):
        # A bare Register() (not created via Module.addRegister on a module
        # that itself has a structured_name) never gets one assigned --
        # confirms the property's documented default rather than assuming
        # assignment is automatic.
        assert self.under_test.structured_name is None


class TestRegisterInstanceStructuredNameUnassigned:
    @pytest.fixture()
    def this_context(self):
        self.memory_space = MemoryConfiguration()
        self.set_collection = SetCollection()

        self.under_test = RegisterInstance(
            self.memory_space, set_collection=self.set_collection
        )

    def test_structured_name_none_before_assignment(self, this_context):
        assert self.under_test.structured_name is None


class TestRegisterAssignStructuredNameGuard:
    @pytest.fixture()
    def this_context(self):
        self.memory_space = MemoryConfiguration()
        self.field_set = FieldSet()

        self.under_test = Register(self.memory_space, self.field_set)

    def test_assign_once_succeeds(self, this_context):
        value = StructuredName("m0.r0")

        self.under_test._assign_structured_name(value)

        assert self.under_test.structured_name == value

    def test_reassignment_raises(self, this_context):
        self.under_test._assign_structured_name(StructuredName("m0.r0"))

        with pytest.raises(
            ConfigurationError,
            match="^structured_name is already assigned",
        ):
            self.under_test._assign_structured_name(StructuredName("m0.r1"))

    def test_reassignment_does_not_change_existing_value(self, this_context):
        original_value = StructuredName("m0.r0")
        self.under_test._assign_structured_name(original_value)

        with pytest.raises(ConfigurationError):
            self.under_test._assign_structured_name(StructuredName("m0.r1"))

        assert self.under_test.structured_name == original_value


class TestRegisterInstanceAssignStructuredNameGuard:
    @pytest.fixture()
    def this_context(self):
        self.memory_space = MemoryConfiguration()
        self.set_collection = SetCollection()

        self.under_test = RegisterInstance(
            self.memory_space, set_collection=self.set_collection
        )

    def test_assign_once_succeeds(self, this_context):
        value = StructuredName("m0.r0")

        self.under_test._assign_structured_name(value)

        assert self.under_test.structured_name == value

    def test_reassignment_raises(self, this_context):
        self.under_test._assign_structured_name(StructuredName("m0.r0"))

        with pytest.raises(
            ConfigurationError,
            match="^structured_name is already assigned",
        ):
            self.under_test._assign_structured_name(StructuredName("m0.r1"))
