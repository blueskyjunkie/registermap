#
# Copyright 2017 Russell Smiley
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

"""Define register map sets."""

import typing

from ...exceptions import ConfigurationError  # noqa: F401
from ._element_set import ElementSet  # noqa: F401
from ._field_set import FieldSet  # noqa: F401

_T = typing.TypeVar("_T", bound="SetCollection")


class SetCollection:
    def __init__(self: _T) -> None:
        self.field_set = ElementSet()
        self.module_set = ElementSet()
        self.register_set = ElementSet()

        # Shared module/global-field structured_name counter
        # (specs/features/completed/006-legacy-layer-structured-name-wiring/). Modules and
        # global fields draw from this one interleaved sequence -- see that
        # spec's design.md for why SetCollection (already threaded everywhere
        # this counter is needed) is its home, rather than passing a new
        # counter reference through every constructor.
        self.next_module_global_field_index: int = 0
