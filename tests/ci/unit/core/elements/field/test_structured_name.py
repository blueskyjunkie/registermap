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
from registermap.core.elements.field import Field
from registermap.core.elements.register import Register
from registermap.core.io_model import StructuredName
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection
from registermap.exceptions import ConfigurationError


class TestFieldStructuredNameAssignedAtCreation:
    @pytest.fixture()
    def this_context(self):
        self.register_map = RegisterMap()
        self.module = self.register_map.add_module("module1")
        self.register = self.module.add_register("register1")

    def test_first_local_field_assigned_f0(self, this_context):
        field = self.register.add_field("field1", [3, 0])

        assert str(field.structured_name) == "m0.r0.f0"

    def test_second_local_field_assigned_f1(self, this_context):
        self.register.add_field("field1", [3, 0])
        second_field = self.register.add_field("field2", [7, 4])

        assert str(second_field.structured_name) == "m0.r0.f1"

    def test_counter_scoped_per_register(self, this_context):
        # Two different registers can each independently produce an "f0" --
        # the local-field-index counter lives on the owning Register, not
        # shared globally like next_module_global_field_index.
        second_register = self.module.add_register("register2")

        first_field = self.register.add_field("field1", [3, 0])
        second_field = second_register.add_field("field1", [3, 0])

        assert str(first_field.structured_name) == "m0.r0.f0"
        assert str(second_field.structured_name) == "m0.r1.f0"

    def test_global_field_drawn_from_shared_counter(self, this_context):
        # module1 took "m0"; the global field draws from the same
        # module/global-field sequence next, becoming "m1" -- it is not
        # scoped to the register that happened to create it.
        global_field = self.register.add_field(
            "globalField", [3, 0], is_global=True
        )

        assert str(global_field.structured_name) == "m1"


class TestFieldLocalStructuredNameUnassignedWhenRegisterHasNone:
    @pytest.fixture()
    def this_context(self):
        self.memory_space = MemoryConfiguration()
        self.set_collection = SetCollection()
        self.register = Register(self.memory_space, self.set_collection)

    def test_local_field_structured_name_none(self, this_context):
        # A bare Register() (not created via Module.addRegister on a module
        # that itself has a structured_name) has no structured_name of its
        # own, so a local field added to it has nothing to scope against.
        field = self.register.add_field("field1", [3, 0])

        assert field.structured_name is None


class TestFieldLinkExistingLocalFieldPreservesStructuredName:
    @pytest.fixture()
    def this_context(self):
        self.register_map = RegisterMap()
        self.module = self.register_map.add_module("module1")
        self.register = self.module.add_register("register1")

    def test_relinking_returns_same_field_with_unchanged_structured_name(
        self, this_context
    ):
        original = self.register.add_field("field1", [5, 6], (0, 1))
        original_value = original.structured_name

        relinked = self.register.add_field("field1", [2, 4], (4, 6))

        assert relinked is original
        assert relinked.structured_name == original_value

    def test_relinking_does_not_consume_field_index_counter(self, this_context):
        self.register.add_field("field1", [5, 6], (0, 1))
        self.register.add_field("field1", [2, 4], (4, 6))

        new_field = self.register.add_field("field2", [7, 7], (0, 0))

        assert str(new_field.structured_name) == "m0.r0.f1"


class TestFieldLinkExistingGlobalFieldPreservesStructuredName:
    @pytest.fixture()
    def this_context(self):
        self.register_map = RegisterMap()
        self.module = self.register_map.add_module("module1")
        self.register1 = self.module.add_register("register1")
        self.register2 = self.module.add_register("register2")

    def test_linking_second_register_returns_same_field_unchanged(
        self, this_context
    ):
        original = self.register1.add_field(
            "globalField", [5, 6], (0, 1), is_global=True
        )
        original_value = original.structured_name

        linked = self.register2.add_field(
            "globalField", [2, 4], (4, 6), is_global=True
        )

        assert linked is original
        assert linked.structured_name == original_value

    def test_linking_does_not_consume_shared_counter(self, this_context):
        self.register1.add_field("globalField", [5, 6], (0, 1), is_global=True)
        self.register2.add_field("globalField", [2, 4], (4, 6), is_global=True)

        second_module = self.register_map.add_module("module2")

        # module1 -> m0, globalField -> m1, so the next module continues the
        # shared sequence at m2 -- unaffected by the relink above.
        assert str(second_module.structured_name) == "m2"


class TestFieldStructuredNameUnassigned:
    def test_structured_name_none_before_assignment(self):
        under_test = Field()

        assert under_test.structured_name is None


class TestFieldAssignStructuredNameGuard:
    @pytest.fixture()
    def this_context(self):
        self.under_test = Field()

    def test_assign_once_succeeds(self, this_context):
        value = StructuredName("m0.r0.f0")

        self.under_test._assign_structured_name(value)

        assert self.under_test.structured_name == value

    def test_reassignment_raises(self, this_context):
        self.under_test._assign_structured_name(StructuredName("m0.r0.f0"))

        with pytest.raises(
            ConfigurationError,
            match="^structured_name is already assigned",
        ):
            self.under_test._assign_structured_name(StructuredName("m0.r0.f1"))

    def test_reassignment_does_not_change_existing_value(self, this_context):
        original_value = StructuredName("m0.r0.f0")
        self.under_test._assign_structured_name(original_value)

        with pytest.raises(ConfigurationError):
            self.under_test._assign_structured_name(StructuredName("m0.r0.f1"))

        assert self.under_test.structured_name == original_value
