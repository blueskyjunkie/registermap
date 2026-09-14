#
# Copyright 2018 Russell Smiley
#
# This file is part of registerMap.
#
# registerMap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registerMap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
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
