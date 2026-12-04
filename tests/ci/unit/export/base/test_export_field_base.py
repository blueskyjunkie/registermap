#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.elements.field import Field as FieldElement

from .mocks import MockField


@pytest.fixture()
def under_test() -> FieldElement:
    u = FieldElement()
    u["name"] = "f1"
    u["size"] = 4

    return u


@pytest.fixture()
def mock_field(under_test) -> MockField:
    m = MockField(under_test)
    return m


class TestExportFieldBase:
    def test_name(self, mock_field, under_test):
        assert under_test["name"] == mock_field.name

    def test_size(self, mock_field, under_test):
        assert under_test["size"] == mock_field.size

    def test_type(self, mock_field, under_test):
        assert mock_field.expectedType == mock_field.type
