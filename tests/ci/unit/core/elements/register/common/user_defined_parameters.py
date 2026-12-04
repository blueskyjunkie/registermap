#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#


import pytest

from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection


class CommonUserDefinedParameterTests:
    class TestRegisterUserDefinedParameter:
        # The tests will fail unless a test case loader correctly fulfills this
        # value.
        RegisterType = None

        @pytest.fixture()
        def this_context(self):
            self.set_collection = SetCollection()
            self.test_space = MemoryConfiguration()

            self.under_test = self.RegisterType(
                self.test_space, set_collection=self.set_collection
            )

        def test_assign_new_parameter_ok(self, this_context):
            expected_value = "some value"
            self.under_test["my-parameter"] = expected_value

            assert expected_value == self.under_test["my-parameter"]

        def test_bad_parameter_raises(self, this_context):
            with pytest.raises(
                KeyError, match="Register parameter not in core or user data"
            ):
                self.under_test["bad-parameter"]

        def test_underscore_prefix_asserts(self, this_context):
            with pytest.raises(AssertionError):
                self.under_test["_my-parameter"] = 2
