#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#


from registermap.core.elements.field._parameters import GlobalParameter


class MockElement:
    def __init__(self, parent):
        self.__parent = parent

    @property
    def parent(self):
        return self.__parent


class TestGlobalParameter:
    def test_is_global(self):
        mock_element = MockElement(None)

        under_test = GlobalParameter(mock_element)

        assert under_test.value

    def test_is_not_global(self):
        mock_element = MockElement("someName")

        under_test = GlobalParameter(mock_element)

        assert not under_test.value
