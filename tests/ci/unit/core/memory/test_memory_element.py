#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

#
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

import logging

import pytest

from registermap.core.memory import MemorySize, MemoryUnitMemoryElement

log = logging.getLogger(__name__)


class TestMemoryUnitsMemoryElementDefaultConstructor:
    @pytest.fixture()
    def this_context(self):
        self.memory_unit_bits = MemorySize(8)

    def test_default_arguments(self, this_context):
        under_test = MemoryUnitMemoryElement(self.memory_unit_bits)

        assert under_test.size_bits is None
        assert under_test.size_memory_units is None

    def test_constructed_with_size_memory_units(self, this_context):
        under_test = MemoryUnitMemoryElement(
            self.memory_unit_bits, size_memory_units=MemorySize(2)
        )

        assert 16 == under_test.size_bits
        assert 2 == under_test.size_memory_units

    def test_assign_size_bits(self, this_context):
        under_test = MemoryUnitMemoryElement(self.memory_unit_bits)

        under_test.size_bits = 16

        assert 16 == under_test.size_bits
        assert 2 == under_test.size_memory_units

    def test_assign_size_memory_units(self, this_context):
        under_test = MemoryUnitMemoryElement(self.memory_unit_bits)

        under_test.size_memory_units = 4

        assert 32 == under_test.size_bits
        assert 4 == under_test.size_memory_units

    def test_assign_size_bits_raises(self, this_context):
        """
        Assigning a non integer multiple of memory_unit_bits raises an
        exception.
        """
        under_test = MemoryUnitMemoryElement(self.memory_unit_bits)

        with pytest.raises(
            RuntimeError,
            match="^Cannot assign bits a non integer multiple of memory units",
        ):
            under_test.size_bits = 15
