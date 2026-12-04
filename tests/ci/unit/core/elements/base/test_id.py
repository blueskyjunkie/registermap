#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.elements.base import IdentityElement


class MockIdentityElement(IdentityElement):
    """
    Implement abstract methods to enable testing.
    """

    @property
    def canonical_id(self):
        return None


class TestIdentityElement:
    @pytest.fixture()
    def this_context(self):
        self.first_id = MockIdentityElement()
        self.second_id = MockIdentityElement()

    def test_initial_id(self, this_context):
        first_id = self.first_id.id
        second_id = self.second_id.id

        assert first_id != second_id

    def test_id_consistency(self, this_context):
        first_id_read = self.first_id.id

        MockIdentityElement()

        second_id_read = self.first_id.id

        assert first_id_read == second_id_read
