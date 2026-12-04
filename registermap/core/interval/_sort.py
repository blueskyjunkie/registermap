#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from ._element import IntervalLike, IntervalList
from ._overlap import any_overlap


def _interval_sort_key(interval: IntervalLike) -> int:
    value = interval.value
    assert value is not None

    return min(value)


def sort_intervals(intervals: IntervalList) -> IntervalList:
    """Sort a list or set of integer intervals `ClosedIntegerInterval`

    Sorted into a list of increasing order.

    eg.

      { (3, 4), (0, 2), (5, 7) } becomes [ (0, 2), (3, 4), (5, 7) ]

    Args:
        intervals: List of intervals to be sorted.

    Returns:
        List of sorted intervals.
    """
    assert not any_overlap(intervals)

    sorted_intervals = sorted(list(intervals), key=_interval_sort_key)

    return sorted_intervals
