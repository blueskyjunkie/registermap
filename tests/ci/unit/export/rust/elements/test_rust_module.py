#
# Copyright 2018 Russell Smiley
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
from registermap.export.rust.elements.field import Field
from registermap.export.rust.elements.module import Module
from registermap.export.rust.elements.register import Register


class TestRustModuleAddressOffset:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")

    def test_address_is_hex_base_address(self, elements_context):
        export_under_test = Module(self.module1, Register, Field)

        assert hex(self.module1.base_address) == export_under_test.address

    def test_offset_is_hex_offset(self, elements_context):
        export_under_test = Module(self.module1, Register, Field)

        assert hex(self.module1.offset) == export_under_test.offset


class TestRustModuleRegistersPrecedingGap:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")

        self.register1 = self.module1.add_register("r1")

        self.register2 = self.module1.add_register("r2")
        self.register2["constraints"]["fixedAddress"] = 0x10

        assert 0x10 == self.register2.start_address

    def test_gap_and_offsets_reflected_through_module_registers(
        self, elements_context
    ):
        export_under_test = Module(self.module1, Register, Field)

        exported_registers = list(export_under_test.registers)

        assert all(
            isinstance(this_register, Register)
            for this_register in exported_registers
        )

        first_register, second_register = exported_registers

        assert 0 == first_register.preceding_gap_bytes
        assert hex(self.register1.module_offset) == first_register.module_offset

        expected_gap_bytes = (
            self.register2.start_address
            - self.register2.previous_element.end_address
            - 1
        ) * (self.module1.memory.memory_unit_bits // 8)

        assert expected_gap_bytes == second_register.preceding_gap_bytes
        assert (
            hex(self.register2.module_offset) == second_register.module_offset
        )


class TestRustModuleInstanceBaseAddresses:
    def test_instance_base_addresses_match_core_module(self):
        register_map = RegisterMap()
        module1 = register_map.add_module("m1")

        export_under_test = Module(module1, Register, Field)

        assert (
            module1.instance_base_addresses
            == export_under_test.instance_base_addresses
        )
