#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.elements.module import Module
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection


class TestModuleUserDefinedParameter:
    @pytest.fixture()
    def this_context(self):
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()

        self.under_test = Module(self.test_space, self.set_collection)

    def test_assign_user_parameter_ok(self, this_context):
        expected_value = "some value"

        self.under_test["my-parameter"] = expected_value

        assert expected_value == self.under_test["my-parameter"]

    def test_bad_parameter_raises(self, this_context):
        with pytest.raises(
            KeyError, match="Module parameter not in core or user data"
        ):
            self.under_test["bad-parameter"]

    def test_underscore_prefix_asserts(self, this_context):
        with pytest.raises(AssertionError):
            self.under_test["_my-parameter"] = 2
