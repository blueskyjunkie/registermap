#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

import collections

import pytest

from registermap.core.elements.field import Field
from registermap.core.elements.register._parameters import (
    BitFieldsParameter,
    ModeParameter,
    PublicParameter,
)
from registermap.exceptions import ConfigurationError


class TestBitFieldsParameter:
    def test_initialization(self):
        p = BitFieldsParameter()

        assert p.name == "bitFields"
        assert isinstance(p.value, collections.OrderedDict)

    def create_bit_field(self, name, size):
        b = Field()
        b["name"] = name
        b["size"] = size

        return b


class TestModeParameter:
    def test_initialization(self):
        expected_name = "mode"
        expected_value = "rw"
        p = ModeParameter(expected_value)

        assert p.name == expected_name
        assert p.value == expected_value

    def test_initialization_bad_value_raises(self):
        bad_value = "badValue"
        with pytest.raises(ConfigurationError, match="^Invalid value"):
            ModeParameter(bad_value)

    def test_good_value_initialization_no_raise(self):
        for value in ModeParameter.valid_modes:
            ModeParameter(value)

    def test_validate_bad_value_raises(self):
        p = ModeParameter("rw")

        bad_value = "badValue"
        with pytest.raises(ConfigurationError, match="^Invalid value"):
            p.validate(bad_value)


class TestPublicParameter:
    def test_initialization(self):
        expected_name = "public"
        expected_value = True
        p = PublicParameter(expected_value)

        assert p.name == expected_name
        assert p.value == expected_value

    def test_initialization_bad_value_raises(self):
        bad_value = 1
        with pytest.raises(
            ConfigurationError, match="^Public must be specified as boolean"
        ):
            PublicParameter(bad_value)

    def test_validate_bad_value_raises(self):
        p = PublicParameter(False)

        bad_value = 1
        with pytest.raises(
            ConfigurationError, match="^Public must be specified as boolean"
        ):
            p.validate(bad_value)
