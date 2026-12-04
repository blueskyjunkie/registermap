#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.elements.module import Module
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import FieldSet


class TestModuleCananicalId:
    @pytest.fixture()
    def this_context(self):
        self.field_set = FieldSet()
        self.memory_space = MemoryConfiguration()

        self.under_test = Module(self.memory_space, self.field_set)

    def test_canonical_id_okay(self, this_context):
        expected_name = "someName"

        self.under_test["name"] = expected_name

        assert self.under_test.canonical_id == expected_name
