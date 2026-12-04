#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Unit tests for the SVD Register view numeric byte accessors."""

import pytest

from registermap import RegisterMap
from registermap.export.svd.elements.field import Field
from registermap.export.svd.elements.register import Register


class TestSvdRegisterAddressOffsetBytes:
    @pytest.fixture()
    def elements_context_16bit(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")
        self.module1.memory.memory_unit_bits = 16

        self.register1 = self.module1.add_register("r1")
        self.register2 = self.module1.add_register("r2")
        self.register2["constraints"]["fixedAddress"] = 0x10

    def test_first_register_offset_is_zero(self, elements_context_16bit):
        export_under_test = Register(self.register1, Field)

        assert 0 == export_under_test.address_offset_bytes

    def test_offset_is_resolved_address_minus_module_base_in_bytes(
        self, elements_context_16bit
    ):
        export_under_test = Register(self.register2, Field)

        expected = (
            self.register2.start_address - self.module1.base_address
        ) * 2

        assert 0x10 * 2 == expected
        assert expected == export_under_test.address_offset_bytes


class TestSvdRegisterSizeBits:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")
        self.register1 = self.module1.add_register("r1")

    def test_size_bits_default_register(self, elements_context):
        export_under_test = Register(self.register1, Field)

        assert 8 == export_under_test.size_bits

    def test_size_bits_32_bit_register(self, elements_context):
        self.register1.add_field("f1", (0, 31))

        export_under_test = Register(self.register1, Field)

        assert 32 == export_under_test.size_bits


class TestSvdRegisterNameDescriptionMode:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")
        self.register1 = self.module1.add_register("r1")

    def test_name_is_register_name(self, elements_context):
        export_under_test = Register(self.register1, Field)

        assert "r1" == export_under_test.name

    def test_description_is_register_description(self, elements_context):
        self.register1["description"] = "a register"

        export_under_test = Register(self.register1, Field)

        assert "a register" == export_under_test.description

    def test_unset_description_is_empty_string(self, elements_context):
        export_under_test = Register(self.register1, Field)

        assert "" == export_under_test.description

    @pytest.mark.parametrize("mode", ["ro", "rw", "wo", "w1c", "w0c"])
    def test_mode_is_enum_string_value(self, elements_context, mode):
        self.register1["mode"] = mode

        export_under_test = Register(self.register1, Field)

        assert mode == export_under_test.mode
        assert isinstance(export_under_test.mode, str)
