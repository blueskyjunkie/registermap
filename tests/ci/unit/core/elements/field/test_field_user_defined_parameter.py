#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.elements.field import Field


class TestFieldUserDefinedParameter:
    @pytest.fixture()
    def this_context(self):
        self.under_test = Field()

    def test_assign_parameter_ok(self, this_context):
        expected_value = "some value"
        self.under_test["my-parameter"] = expected_value

        assert expected_value == self.under_test["my-parameter"]

    def test_bad_parameter_raises(self, this_context):
        with pytest.raises(
            KeyError, match="Field parameter not in core or user data"
        ):
            self.under_test["bad-parameter"]

    def test_underscore_prefix_asserts(self, this_context):
        with pytest.raises(AssertionError):
            self.under_test["_my-parameter"] = 2
