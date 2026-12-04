#  Copyright (c) 2023 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""
Test ``BitsMemoryELement``.
"""

import pytest

from registermap.core.memory import BitsMemoryElement, MemoryConfiguration


class TestBitsMemoryElementConstructor:
    """Test ``BitsMemoryElement`` constructor."""

    @pytest.fixture()
    def this_context(self):
        self.memory = MemoryConfiguration()

    def test_default_arguments(self, this_context):
        under_test = BitsMemoryElement()

        assert under_test.size_bits is None

    def test_construct_size(self, this_context):
        expected_size = 10
        under_test = BitsMemoryElement(expected_size)

        assert expected_size == under_test.size_bits


class TestBitsMemoryElementSizeProperties:
    """
    Test ``BitsMemoryElement`` size properties.
    """

    @pytest.fixture()
    def this_context(self, mocker):
        self.memory = MemoryConfiguration()
        self.mock_observer = mocker.MagicMock()

        self.under_test = BitsMemoryElement()
        self.under_test.add_observer(self.mock_observer)

    def test_assign_size_observer_notified(self, this_context):
        assert self.under_test.size_bits is None
        expected_size = 1
        self.under_test.size_bits = expected_size

        assert expected_size == self.under_test.size_bits
        self.mock_observer.update.assert_called_once()

    def test_assign_size_observer_not_notified(self, this_context):
        assert self.under_test.size_bits is None
        expected_size = 1
        self.under_test.size_bits_no_notify = expected_size

        assert expected_size == self.under_test.size_bits
        self.mock_observer.update.assert_not_called()
