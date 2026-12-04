#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

from registermap.core.set import FieldSet
from tests.ci.unit.core.set.common import IndirectionTestBase


class TestConstructFieldSet:
    def test_default_constructor(self):
        b = FieldSet()

        assert len(b) == 0


class TestSetAdd(IndirectionTestBase.TestElementSetAdd):
    pass


class TestSetDiscard(IndirectionTestBase.TestElementSetDiscard):
    pass


class TestSetSingleElement(IndirectionTestBase.TestElementSetSingleElement):
    pass


class TestSetMultipleElements(
    IndirectionTestBase.TestElementSetMultipleElements
):
    pass
