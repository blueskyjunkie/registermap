#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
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
        # (specs/features/completed/006-legacy-layer-structured-name-wiring/).
        # Modules and global fields draw from this one interleaved sequence --
        # see that spec's design.md for why SetCollection (already threaded
        # everywhere this counter is needed) is its home, rather than passing
        # a new counter reference through every constructor.
        self.next_module_global_field_index: int = 0
