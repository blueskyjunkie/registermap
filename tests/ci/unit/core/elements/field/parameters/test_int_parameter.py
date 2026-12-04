#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.elements.field._parameters import (
    IntParameter,
    PositiveIntParameter,
)
from registermap.exceptions import ConfigurationError


class TestIntParameter:
    def type_under_test(self, value=0):
        """
        Children must implement this method to define the parameter type to
        apply testing to.

        :return: Type of parameter for testing.
        """
        return IntParameter("intParameter", value=value)

    def test_default_constructor_ok(self):
        self.type_under_test()

    def test_constructor_none_raises(self):
        with pytest.raises(ConfigurationError, match="^Must be an int"):
            self.type_under_test(value=None)

    def test_constructor_non_int_raises(self):
        with pytest.raises(ConfigurationError, match="^Must be an int"):
            self.type_under_test(value="30")

    def test_value_non_int_raises(self):
        p = self.type_under_test()
        with pytest.raises(ConfigurationError, match="^Must be an int"):
            p.value = list()


class TestPositiveIntParameter(TestIntParameter):
    def type_under_test(self, value=0):
        return PositiveIntParameter("positiveIntParameter", value=value)

    def test_negative_value_raises(self):
        p = self.type_under_test()
        with pytest.raises(ConfigurationError, match="^Must be a positive int"):
            p.value = -1
