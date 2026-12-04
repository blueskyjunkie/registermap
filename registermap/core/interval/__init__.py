#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Define register map integer intervals."""

from ._contiguous import make_contiguous  # noqa: F401
from ._element import ClosedIntegerInterval, IntervalLike  # noqa: F401
from ._overlap import any_overlap, is_encapsulated, is_overlap  # noqa: F401
from ._sort import sort_intervals  # noqa: F401
from .exceptions import IntervalError  # noqa: F401
