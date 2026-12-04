#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.export.rust.output.filters import pascal_case


@pytest.mark.parametrize(
    "name,expected",
    [
        ("ctrl", "Ctrl"),
        ("ctrl_reg", "CtrlReg"),
        ("status_flags", "StatusFlags"),
    ],
)
def test_pascal_case_converts_snake_case_to_upper_camel_case(name, expected):
    assert expected == pascal_case(name)


def test_pascal_case_of_empty_string_is_empty_string():
    assert "" == pascal_case("")
