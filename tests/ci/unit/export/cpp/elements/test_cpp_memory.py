#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.memory import MemoryConfiguration
from registermap.export.cpp.elements.memory import Memory as CppMemory


class TestCppMemory:
    @pytest.fixture()
    def elements_context(self):
        self.memory_space = MemoryConfiguration()
        self.memory_size = 10

        self.memory_under_test = CppMemory(self.memory_space, self.memory_size)

    def test_default_alignment_property(self, elements_context):
        assert "" == self.memory_under_test.alignment

    def test_size_type_property(self, elements_context):
        self.memory_space.memory_unit_bits = 32

        assert "std::uint_least32_t" == self.memory_under_test.size_type
