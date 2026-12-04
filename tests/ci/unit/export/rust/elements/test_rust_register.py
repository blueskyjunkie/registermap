#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap import RegisterMap
from registermap.export.rust.elements.field import Field
from registermap.export.rust.elements.register import Register


class TestRustRegisterSizeBytes:
    @pytest.fixture()
    def elements_context_default(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")

        self.register1 = self.module1.add_register("r1")

    @pytest.fixture()
    def elements_context_16bit(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")
        self.module1.memory.memory_unit_bits = 16

        self.register1 = self.module1.add_register("r1")

    def test_size_bytes_default_memory_unit(self, elements_context_default):
        export_under_test = Register(self.register1, Field)

        expected_size_bytes = (
            self.register1.size_memory_units
            * export_under_test.memory_unit_bytes
        )

        assert expected_size_bytes == export_under_test.size_bytes

    def test_size_bytes_16_bit_memory_unit(self, elements_context_16bit):
        export_under_test = Register(self.register1, Field)

        expected_size_bytes = (
            self.register1.size_memory_units
            * export_under_test.memory_unit_bytes
        )

        assert expected_size_bytes == export_under_test.size_bytes


class TestRustRegisterType:
    @pytest.fixture()
    def elements_context_default(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")

        self.register1 = self.module1.add_register("r1")

    def test_type_8_bit_register(self, elements_context_default):
        export_under_test = Register(self.register1, Field)

        assert "u8" == export_under_test.type

    def test_type_32_bit_register(self, elements_context_default):
        self.register1.add_field("f1", (0, 31))

        export_under_test = Register(self.register1, Field)

        assert "u32" == export_under_test.type


class TestRustRegisterModuleOffsetBytes:
    @pytest.fixture()
    def elements_context_default(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")

        self.register1 = self.module1.add_register("r1")
        self.register2 = self.module1.add_register("r2")

    @pytest.fixture()
    def elements_context_16bit(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")
        self.module1.memory.memory_unit_bits = 16

        self.register1 = self.module1.add_register("r1")
        self.register2 = self.module1.add_register("r2")

    def test_module_offset_bytes_default_memory_unit(
        self, elements_context_default
    ):
        export_under_test = Register(self.register2, Field)

        assert (
            export_under_test.module_offset_bytes
            == export_under_test.module_offset
        )

    def test_module_offset_bytes_16_bit_memory_unit(
        self, elements_context_16bit
    ):
        export_under_test = Register(self.register2, Field)

        expected_module_offset_bytes = hex(
            self.register2.module_offset * export_under_test.memory_unit_bytes
        )

        assert (
            expected_module_offset_bytes
            == export_under_test.module_offset_bytes
        )


class TestRustRegisterFieldsOrder:
    @pytest.fixture()
    def elements_context_default(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")

        self.register1 = self.module1.add_register("r1")

    def test_fields_ordered_by_ascending_bit_offset(
        self, elements_context_default
    ):
        self.register1.add_field("high", (6, 7))
        self.register1.add_field("low", (0, 3))
        self.register1.add_field("middle", (4, 5))

        export_under_test = Register(self.register1, Field)

        actual_bit_offsets = [
            field.bit_offset for field in export_under_test.fields
        ]

        assert actual_bit_offsets == sorted(actual_bit_offsets)
