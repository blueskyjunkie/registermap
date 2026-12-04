#
# Copyright 2023 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from .utility import ElementSetTestBase


@pytest.fixture()
def elements_context() -> ElementSetTestBase:
    return ElementSetTestBase()
