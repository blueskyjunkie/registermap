#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#


import pytest

from ...memory import MemoryConfiguration
from ...set import SetCollection


class CommonMemoryPropertyTests:
    class TestRegisterMemoryProperty:
        # The tests will fail unless a test case loader correctly fulfills this
        # value.
        RegisterType = None

        @pytest.fixture()
        def this_context(self):
            self.set_collection = SetCollection()
            self.testSpace = MemoryConfiguration()
            self.registerUnderTest = self.RegisterType(
                self.testSpace, set_collection=self.set_collection
            )

        def testMemoryProperty(self, this_context):
            assert self.testSpace == self.registerUnderTest.memory
