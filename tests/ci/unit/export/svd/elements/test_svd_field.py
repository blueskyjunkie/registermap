#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Unit tests for the SVD Field view numeric accessors."""

import pytest

from registermap import RegisterMap
from registermap.export.svd.elements.field import Field


class TestSvdFieldBitRange:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")
        self.register1 = self.module1.add_register("r1")

    def test_non_zero_offset_field_bit_offset(self, elements_context):
        field1 = self.register1.add_field("f1", (4, 7))

        assert 4 == Field(field1).bit_offset

    def test_non_zero_offset_field_bit_width(self, elements_context):
        field1 = self.register1.add_field("f1", (4, 7))

        assert 4 == Field(field1).bit_width

    def test_full_width_field_bit_offset(self, elements_context):
        field1 = self.register1.add_field("f1", (0, 7))

        assert 0 == Field(field1).bit_offset

    def test_full_width_field_bit_width(self, elements_context):
        field1 = self.register1.add_field("f1", (0, 7))

        assert 8 == Field(field1).bit_width


class TestSvdFieldUnsupportedAccessors:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()
        module1 = self.register_map.add_module("m1")
        register1 = module1.add_register("r1")
        self.field1 = register1.add_field("f1", (0, 3))

    def test_type_is_not_implemented(self, elements_context):
        with pytest.raises(NotImplementedError):
            Field(self.field1).type


class TestSvdFieldNameAndDescription:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()
        module1 = self.register_map.add_module("m1")
        register1 = module1.add_register("r1")
        self.field1 = register1.add_field("f1", (0, 3))

    def test_name_is_field_name(self, elements_context):
        assert "f1" == Field(self.field1).name

    def test_description_is_field_description(self, elements_context):
        self.field1["description"] = "a field"

        assert "a field" == Field(self.field1).description

    def test_unset_description_is_empty_string(self, elements_context):
        assert "" == Field(self.field1).description
