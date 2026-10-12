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
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection
from registermap.exceptions import ConstraintError


class TestModuleInstancesOnPageRegisters:
    @pytest.fixture()
    def this_context(self):
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.test_space.address_bits = 32
        self.test_space.page_size_memory_units = 0x80

        self.under_test = Module(self.test_space, self.set_collection)
        self.under_test["name"] = "module"

        register = self.under_test.add_register("r1")
        register.add_field("r1f1", (0, 15))

        self.following = Module(self.test_space, self.set_collection)
        self.following["name"] = "following"
        self.following.previous_element = self.under_test

        self.under_test["constraints"]["fixedAddress"] = 0x78
        self.under_test["instances"] = 3

    def test_no_instance_base_address_is_a_page_register(self, this_context):
        # Preconditions: span 10 (0x78-0x81), page registers are 0x7C-0x7F.
        assert 10 == self.under_test.span_memory_units
        assert self.test_space.is_page_register(0x7C)

        on_page_register = [
            hex(address)
            for address in self.under_test.instance_base_addresses
            if self.test_space.is_page_register(address)
        ]
        assert [] == on_page_register

    def test_instance_moved_past_page_register(self, this_context):
        assert [0x78, 0x7A, 0x80] == self.under_test.instance_base_addresses

    def test_following_module_lands_after_last_instance(self, this_context):
        # Last instance occupies 0x80-0x81.
        assert 0x82 == self.following.base_address


class TestAlignmentDoesNotLandOnPageRegister:
    """Alignment must not push a module or instance onto a page register.

    Page size 8 memory units puts page registers at 0x6 and 0x7 of every
    page. The module has a 4 unit span and alignment 3, so the instances
    are resolved as follows (hand derived, page impact and alignment
    iterated to a fixed point):

    - instance 0 starts at 0x0 (aligned), occupying 0x0-0x3
    - instance 1: previous end + 1 = 0x4, aligned to 3 -> 0x6, a page
      register; page impact moves it past the page registers to 0x8,
      which alignment moves to 0x9 (a multiple of 3, not a page register)
      occupying 0x9-0xC, clear of the next page registers 0xE-0xF.
    """

    @pytest.fixture()
    def this_context(self):
        self.register_map = RegisterMap()
        self.register_map.memory.address_bits = 16
        self.register_map.memory.page_size_memory_units = 0x8

    def test_no_instance_base_is_a_page_register(self, this_context):
        m0 = self.register_map.add_module("m0")
        m0["constraints"]["alignmentMemoryUnits"] = 3
        m0.add_register("r0").add_field("f0", (0, 31))
        m0["instances"] = 2

        assert [0x0, 0x9] == m0.instance_base_addresses

    def test_module_start_address_is_not_a_page_register(self, this_context):
        # m0 occupies 0x0-0x3; m1 start = 0x4 aligned to 3 -> 0x6 (a page
        # register) -> page impact 0x8 -> aligned 0x9.
        m0 = self.register_map.add_module("m0")
        m0.add_register("r0").add_field("f0", (0, 31))
        m1 = self.register_map.add_module("m1")
        m1["constraints"]["alignmentMemoryUnits"] = 3
        m1.add_register("r1").add_field("f1", (0, 31))

        assert 0x9 == m1.base_address


class TestPlacementSettles:
    def test_unsettled_placement_raises_constraint_error(self, monkeypatch):
        # Page impact that always moves an address forward never reaches a
        # fixed point, so placement must give up with a clear error rather
        # than loop forever.
        register_map = RegisterMap()
        m0 = register_map.add_module("m0")
        m0["constraints"]["fixedAddress"] = 0
        m0.add_register("r0").add_field("f0", (0, 31))

        def moves_forward(address):
            return address + 1 if address >= 4 else address

        monkeypatch.setattr(
            register_map.memory, "calculate_page_register_impact", moves_forward
        )

        with pytest.raises(ConstraintError):
            m1 = register_map.add_module("m1")
            m1.add_register("r1").add_field("f1", (0, 31))
