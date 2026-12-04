#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.elements.field import Field

from ..mock_observer import MockObserver


class TestFieldSizeParameter:
    @pytest.fixture()
    def this_context(self):
        self.under_test = Field()

    def test_default_size(self, this_context):
        expected_size = 0

        actual_size = self.under_test["size"]

        assert actual_size == expected_size

    def test_assign_size(self, this_context):
        expected_size = 15

        assert self.under_test != expected_size

        self.under_test["size"] = expected_size
        actual_size = self.under_test["size"]

        assert actual_size == expected_size


class TestFieldSizeParameterNotification:
    @pytest.fixture()
    def this_context(self):
        self.observer = MockObserver()
        self.under_test = Field()

        self.under_test.size_change_notifier.add_observer(self.observer)

    def testSizeChangeNotification(self, this_context):
        expected_size = 15

        assert self.under_test != expected_size

        self.under_test["size"] = expected_size
        actual_size = self.under_test["size"]

        assert actual_size == expected_size
        assert self.observer.update_count == 1


class TestFieldSizeBitsMethod:
    @pytest.fixture()
    def this_context(self):
        self.under_test = Field()

    def test_default_size_bits(self, this_context):
        expected_size = 0

        actual_size = self.under_test.size_bits

        assert actual_size == expected_size

    def test_assign_size(self, this_context):
        expected_size = 15

        assert self.under_test != expected_size

        self.under_test["size"] = expected_size
        actual_size_bits = self.under_test.size_bits

        assert actual_size_bits == expected_size
