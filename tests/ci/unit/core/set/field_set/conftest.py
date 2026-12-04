#
# Copyright 2023 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from .utility import FieldSetTestBase


@pytest.fixture()
def elements_context() -> FieldSetTestBase:
    return FieldSetTestBase()
