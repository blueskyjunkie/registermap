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


class TestRustExportField:
    @pytest.fixture()
    def elements_context(self):
        self.mock_field_element = {
            "size": 0,
        }

        self.field_under_test = Field(self.mock_field_element)

    def test_valid_types(self, elements_context):
        expected_values = [
            {
                "size": 8,
                "type": "u8",
            },
            {
                "size": 9,
                "type": "u16",
            },
            {
                "size": 16,
                "type": "u16",
            },
            {
                "size": 17,
                "type": "u32",
            },
            {
                "size": 32,
                "type": "u32",
            },
            {
                "size": 33,
                "type": "u64",
            },
            {
                "size": 64,
                "type": "u64",
            },
        ]
        for this_value in expected_values:
            self.mock_field_element["size"] = this_value["size"]

            assert this_value["type"] == self.field_under_test.type

    def test_type_greater_than64_asserts(self, elements_context):
        # Assume that 64 bit is the maximum field size type allowed.
        self.mock_field_element["size"] = 65

        with pytest.raises(AssertionError):
            self.field_under_test.type


class TestRustExportFieldBitOffset:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()

        m1 = self.register_map.add_module("m1")

        self.r1 = m1.add_register("r1")

    def test_bit_offset_reflects_position_within_register(
        self, elements_context
    ):
        f1 = self.r1.add_field("f1", (0, 3))
        # Unassigned interval (4, 5)
        f2 = self.r1.add_field("f2", (6, 7))

        field1_under_test = Field(f1)
        field2_under_test = Field(f2)

        assert 0 == field1_under_test.bit_offset
        assert 6 == field2_under_test.bit_offset
