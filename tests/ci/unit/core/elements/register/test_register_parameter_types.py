#
# Copyright 2017 Russell Smiley
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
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
