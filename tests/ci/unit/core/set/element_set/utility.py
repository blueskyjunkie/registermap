#
# Copyright 2023 Russell Smiley
# SPDX-License-Identifier: MIT
#

import typing

from registermap.core.set import ElementSet
from tests.ci.unit.core.set.utility import SetTestBase


class MockElement(object):
    def __init__(self):
        self.__data = dict()

    def __getitem__(self, item):
        return self.__data[item]

    def __setitem__(self, item, value):
        self.__data[item] = value


class ElementSetTestBase(SetTestBase[ElementSet, MockElement]):
    def __init__(self):
        super().__init__()

    @staticmethod
    def get_set_type() -> typing.Type[ElementSet]:
        return ElementSet

    @staticmethod
    def get_element_type() -> typing.Type[MockElement]:
        return MockElement
