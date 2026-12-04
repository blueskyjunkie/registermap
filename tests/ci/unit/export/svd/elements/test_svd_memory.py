#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Unit tests for the SVD Memory view unsupported accessors."""

import pytest

from registermap.core.memory import MemoryConfiguration
from registermap.export.svd.elements.memory import Memory


class TestSvdMemorySizeType:
    def test_size_type_is_not_implemented(self):
        memory_under_test = Memory(MemoryConfiguration(), 10)

        with pytest.raises(NotImplementedError):
            memory_under_test.size_type
