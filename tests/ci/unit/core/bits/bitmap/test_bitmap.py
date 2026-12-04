#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.bits import BitMap

from .mocks import MockBitStore


class TestBitMapRegisterSize:
    @pytest.fixture()
    def this_context(self):
        self.source_size = 16
        self.source_id = "testSource"
        self.mock_source = MockBitStore(self.source_id, self.source_size)

    def test_register_size(self, this_context):
        under_test = BitMap(self.mock_source)

        assert under_test.source == self.mock_source
