#
# Copyright 2023 Russell Smiley
# SPDX-License-Identifier: MIT
#

import typing

from registermap.core.elements.field import Field
from registermap.core.set import FieldSet
from tests.ci.unit.core.set.utility import SetTestBase


class FieldSetTestBase(SetTestBase[FieldSet, Field]):
    def __init__(self):
        super().__init__()

    @staticmethod
    def get_set_type() -> typing.Type[FieldSet]:
        return FieldSet

    @staticmethod
    def get_element_type() -> typing.Type[Field]:
        return Field
