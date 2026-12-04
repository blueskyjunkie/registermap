#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.memory import MemoryConfiguration
from registermap.export.c.elements.memory import Memory as CppMemory


class TestCMemory:
    @pytest.fixture()
    def elements_context(self):
        self.memory_space = MemoryConfiguration()
        self.memory_size = 10

        self.memory_under_test = CppMemory(self.memory_space, self.memory_size)

    def test_default_alignment_property(self, elements_context):
        assert "" == self.memory_under_test.alignment

    def test_memory_size_type(self, elements_context):
        self.memory_space.memory_unit_bits = 32

        assert "uint32_t" == self.memory_under_test.size_type
