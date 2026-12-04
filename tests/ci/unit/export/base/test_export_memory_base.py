#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.memory import MemoryConfiguration
from registermap.export.base.memory import MemoryBase


class MockMemory(MemoryBase):
    def __init__(self, memory_element, memory_size):
        super().__init__(memory_element, memory_size)

        self.mock_size_type = "std::uint_least8_t"

    @property
    def size_type(self):
        return self.mock_size_type


class ElementsContext:
    def __init__(self):
        self.memory_space = MemoryConfiguration()
        self.memory_size = 10

        self.memory_under_test = MockMemory(self.memory_space, self.memory_size)


@pytest.fixture()
def elements_context() -> ElementsContext:
    return ElementsContext()


class TestMemory:
    def test_base_address_property(self, elements_context):
        assert (
            hex(elements_context.memory_space.base_address)
            == elements_context.memory_under_test.base_address
        )

    def test_memory_unit_size_bits_property(self, elements_context):
        assert (
            elements_context.memory_space.memory_unit_bits
            == elements_context.memory_under_test.memory_unit_bits
        )

    def test_size_property(self, elements_context):
        assert (
            elements_context.memory_size
            == elements_context.memory_under_test.size
        )

    def test_memory_unit_bytes_matches_default_memory_unit(
        self, elements_context
    ):
        assert 1 == elements_context.memory_under_test.memory_unit_bytes

    def test_memory_unit_bytes_scales_with_non_byte_memory_unit(
        self, elements_context
    ):
        elements_context.memory_space.memory_unit_bits = 16

        assert 2 == elements_context.memory_under_test.memory_unit_bytes
