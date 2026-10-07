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

from .mocks import MockPreviousModule


class TestModuleInstanceBaseAddresses:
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
        r1.add_field("r1f2", (5, 7))

        r2 = self.under_test.add_register("r2")

        r2.add_field("r2f1", (2, 10))

    def test_single_instance_returns_base_address(self, this_context):
        assert 1 == self.under_test["instances"]

        assert [
            self.under_test.base_address
        ] == self.under_test.instance_base_addresses

    def test_multiple_instances_ascend_in_index_order(self, this_context):
        single_instance_span = self.under_test.span_memory_units
        base = self.under_test.base_address

        self.under_test["instances"] = 3

        expected = [
            base,
            base + single_instance_span,
            base + 2 * single_instance_span,
        ]
        assert expected == self.under_test.instance_base_addresses

    def test_addresses_shift_when_previous_element_grows(self, this_context):
        self.under_test["instances"] = 3
        single_instance_span = self.under_test.span_memory_units // 3

        self.previous_module.end_address = 0x20

        base = 0x21
        expected = [
            base,
            base + single_instance_span,
            base + 2 * single_instance_span,
        ]
        assert expected == self.under_test.instance_base_addresses

    def test_addresses_reflect_fixed_address_constraint(self, this_context):
        self.under_test["constraints"]["fixedAddress"] = 0x40

        assert [0x40] == self.under_test.instance_base_addresses
