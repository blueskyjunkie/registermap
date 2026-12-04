#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.export.cpp.elements.field import Field


class TestCppExportField:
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
                "type": "std::uint8_t",
            },
            {
                "size": 9,
                "type": "std::uint16_t",
            },
            {
                "size": 16,
                "type": "std::uint16_t",
            },
            {
                "size": 17,
                "type": "std::uint32_t",
            },
            {
                "size": 32,
                "type": "std::uint32_t",
            },
            {
                "size": 33,
                "type": "std::uint64_t",
            },
            {
                "size": 64,
                "type": "std::uint64_t",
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
