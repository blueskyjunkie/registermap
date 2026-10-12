#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

#
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
#

"""
Test ``AddressableMemoryElement`` methods and properties.
"""

import logging

import pytest

from registermap.core.memory import (
    AddressableMemoryElement,
    BitsMemoryElement,
    MemoryConfiguration,
)
from registermap.exceptions import ConfigurationError

log = logging.getLogger(__name__)


class TestDefaultConstructor:
    """Test ``AddressableMemoryElement`` default constructor."""

    @pytest.fixture()
    def this_context(self):
        self.memory = MemoryConfiguration()

        assert 8 == self.memory.memory_unit_bits

    def test_default_arguments(self, this_context):
        under_test = AddressableMemoryElement(self.memory)

        assert under_test.start_address is None
        assert under_test.end_address is None
        assert 1 == under_test.size_memory_units

    def test_assign_start_address_with_none_size_end(self, this_context):
        under_test = AddressableMemoryElement(self.memory)

        under_test.start_address = 2
        under_test.size_memory_units = None

        assert 2 == under_test.start_address
        assert under_test.end_address is None
        assert under_test.size_memory_units is None

    def test_assign_start_address_with_default_size(self, this_context):
        under_test = AddressableMemoryElement(self.memory)

        under_test.start_address = 2

        assert 2 == under_test.start_address
        assert 2 == under_test.end_address

    def test_none_size_end_then_assign_start_address(self, this_context):
        under_test = AddressableMemoryElement(self.memory)

        under_test.size_memory_units = None
        under_test.start_address = 2

        assert 2 == under_test.start_address
        assert under_test.end_address is None
        assert under_test.size_memory_units is None

    def test_valid_start_address_argument(self, this_context):
        expected_value = 0x10
        under_test = AddressableMemoryElement(
            self.memory, start_address=expected_value
        )

        assert expected_value == under_test.start_address
        assert expected_value == under_test.end_address
        assert 1 == under_test.size_memory_units

    def test_valid_start_end_address_arguments(self, this_context):
        expected_start_address = 0x10
        expected_end_address = 0x15
        under_test = AddressableMemoryElement(
            self.memory,
            start_address=expected_start_address,
            end_address=expected_end_address,
        )

        assert expected_start_address == under_test.start_address
        assert expected_end_address == under_test.end_address
        assert (
            expected_end_address - expected_start_address + 1
        ) == under_test.size_memory_units

    def test_valid_start_address_size_arguments(self, this_context):
        expected_start_address = 0x10
        expected_size = 5
        under_test = AddressableMemoryElement(
            self.memory,
            start_address=expected_start_address,
            size_memory_units=expected_size,
        )

        assert expected_start_address == under_test.start_address
        assert expected_size == under_test.size_memory_units
        assert (
            expected_start_address + expected_size - 1
        ) == under_test.end_address

    def test_specify_both_end_address_and_size_raises(self, this_context):
        with pytest.raises(
            ConfigurationError,
            match="^Cannot specify both end_address and size_memory_units",
        ):
            AddressableMemoryElement(
                self.memory, end_address=4, size_memory_units=6
            )

    def test_size_object_non_default_size_none_start(self, this_context):
        expected_size_bits = 16
        size = BitsMemoryElement(self.memory)
        size.size_bits = expected_size_bits

        element_under_test = AddressableMemoryElement(
            self.memory, size_object=size
        )

        assert (
            int(expected_size_bits / self.memory.memory_unit_bits)
            == element_under_test.size_memory_units
        )

    def test_size_object_non_default_size_numeric_start(self, this_context):
        expected_size_bits = 16
        size = BitsMemoryElement(self.memory)
        size.size_bits = expected_size_bits

        element_under_test = AddressableMemoryElement(
            self.memory, size_object=size, start_address=0x10
        )

        assert (
            int(expected_size_bits / self.memory.memory_unit_bits)
            == element_under_test.size_memory_units
        )


class TestMemoryElementOffset:
    @pytest.fixture()
    def this_context(self):
        self.memory = MemoryConfiguration()
        self.memory.base_address = 0x2010

        self.under_test = AddressableMemoryElement(self.memory)

    def test_default_value(self, this_context):
        assert self.under_test.offset is None

    def test_offset(self, this_context):
        self.under_test.start_address = 0x21E4

        expected_value = (
            self.under_test.start_address - self.memory.base_address
        )

        assert expected_value == self.under_test.offset


class TestMemoryElementStartAddress:
    """Test ``MemoryElement`` start address behaviour"""

    @pytest.fixture()
    def this_context(self):
        self.memory = MemoryConfiguration()
        self.under_test = AddressableMemoryElement(self.memory)

    def test_default_value(self, this_context):
        assert self.under_test.start_address is None

    def test_assign_value_no_size(self, this_context):
        expected_value = 0x10
        assert self.under_test.start_address != expected_value

        self.under_test.start_address = expected_value

        assert expected_value == self.under_test.start_address
        assert self.under_test.start_address == self.under_test.end_address

    def test_assign_value_size_defined(self, this_context):
        """
        Assigning a start address when the size is already defined, correctly
        defines the end address.
        """
        assert self.memory.memory_unit_bits == 8
        assert self.memory.address_bits is None
        assert self.memory.maximum_memory_address is None

        self.under_test.size_memory_units = 5

        expected_start_address = 0x10
        expected_end_address = 0x14

        # Test that the element doesn't already have these values.
        assert self.under_test.start_address != expected_start_address
        assert self.under_test.end_address != expected_end_address

        # Assign the start address
        self.under_test.start_address = expected_start_address

        # Test that start and end addresses are correct.
        assert self.under_test.start_address == expected_start_address
        assert self.under_test.end_address == expected_end_address

    def test_assign_value_with_end_address(self, this_context):
        initial_start_address = 0x10
        assert initial_start_address != self.under_test.start_address

        self.under_test.start_address = initial_start_address
        self.under_test.size_memory_units = 5

        expected_start_address = 0x10
        self.under_test.start_address = expected_start_address

        log.debug(
            "Size after start address change: "
            + repr(self.under_test.size_memory_units)
        )

        assert expected_start_address == self.under_test.start_address
        assert (
            expected_start_address + self.under_test.size_memory_units - 1
        ) == self.under_test.end_address

    def test_unassigned_start_address_raises(self, this_context):
        under_test = AddressableMemoryElement(self.memory)
        with pytest.raises(
            ConfigurationError,
            match="^Must define start address before attempting to define "
            "end address",
        ):
            under_test.end_address = 0x5

    def test_assign_none(self, this_context):
        expected_value = 0x10
        self.under_test.start_address = expected_value
        assert expected_value == self.under_test.start_address

        self.under_test.start_address = None

        assert self.under_test.start_address is None
        assert self.under_test.end_address is None


class TestMemoryElementEndAddress:
    @pytest.fixture()
    def this_context(self):
        self.memory = MemoryConfiguration()
        self.under_test = AddressableMemoryElement(self.memory)

    def test_default_value(self, this_context):
        assert self.under_test.end_address is None

    def test_assign_value(self, this_context):
        # Assign the start address
        self.under_test.start_address = 0x10
        expected_end_address = 0x20
        assert expected_end_address != self.under_test.end_address

        # Assign the end address
        self.under_test.end_address = expected_end_address

        # Expect the size to be modified as a result of the end address
        # assignment.
        assert expected_end_address == self.under_test.end_address
        assert (
            expected_end_address - self.under_test.start_address + 1
        ) == self.under_test.size_memory_units

    def test_assign_none(self, this_context):
        self.under_test.start_address = 0x10
        self.under_test.end_address = 0x20

        self.under_test.end_address = None

        assert self.under_test.end_address is None
        assert self.under_test.start_address is None


class TestMemoryElementReviewSizeChange:
    @pytest.fixture()
    def this_context(self):
        self.memory = MemoryConfiguration()
        self.under_test = AddressableMemoryElement(self.memory)

    def test_review_size_change_with_no_size(self, this_context):
        self.under_test.start_address = 0x10
        self.under_test.size_memory_units = None

        self.under_test.review_size_change()

        assert self.under_test.end_address is None


class TestMemoryElementSize:
    """Test ``AddressableMemoryElement`` size property."""

    @pytest.fixture()
    def this_context(self):
        self.memory = MemoryConfiguration()
        self.under_test = AddressableMemoryElement(self.memory)

    def test_default_value(self, this_context):
        assert 1 == self.under_test.size_memory_units

    def test_value_after_initial_start_address_assign(self, this_context):
        self.under_test.start_address = 0x10

        assert 1 == self.under_test.size_memory_units

    def test_assign_value(self, this_context):
        """Assigning a size to a memory element with a pre-defined start address
        assigns the size and re-defines the end address of the element.
        """
        self.under_test.start_address = 0x10
        expected_size = 5
        assert expected_size != self.under_test.size_memory_units

        self.under_test.size_memory_units = expected_size

        assert expected_size == self.under_test.size_memory_units
        assert (
            self.under_test.start_address
            + self.under_test.size_memory_units
            - 1
        ) == self.under_test.end_address

    def test_premature_assignment_no_raise(self, this_context):
        assert self.under_test.start_address is None
        assert self.under_test.end_address is None

        expected_value = 5
        self.under_test.size_memory_units = expected_value

        assert expected_value == self.under_test.size_memory_units


class TestRemoveSizeObserver:
    @pytest.fixture()
    def this_context(self):
        self.size_object = BitsMemoryElement()
        self.under_test = AddressableMemoryElement(
            MemoryConfiguration(), size_object=self.size_object
        )
        self.initial_observer_count = len(self.size_object.observers)

    def test_removing_unregisters_one_observer_from_size_object(
        self, this_context
    ):
        self.under_test.remove_size_observer()

        assert self.initial_observer_count - 1 == len(
            self.size_object.observers
        )

    def test_removing_twice_leaves_observer_count_unchanged(self, this_context):
        self.under_test.remove_size_observer()
        count_after_first = len(self.size_object.observers)

        self.under_test.remove_size_observer()

        assert count_after_first == len(self.size_object.observers)
