#
# Copyright 2018 Russell Smiley
#
# This file is part of registermap.
#
# registermap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registermap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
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
