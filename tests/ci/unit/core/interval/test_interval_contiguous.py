#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from registermap.core.interval import ClosedIntegerInterval, make_contiguous


class TestMakeContiguous:
    def test_contiguous_intervals_unchanged(self):
        input_value = {
            ClosedIntegerInterval((3, 4)),
            ClosedIntegerInterval((0, 2)),
            ClosedIntegerInterval((5, 7)),
        }

        expected_values = [
            ClosedIntegerInterval((0, 2)).value,
            ClosedIntegerInterval((3, 4)).value,
            ClosedIntegerInterval((5, 7)).value,
        ]

        contiguous_intervals = make_contiguous(input_value, 7)

        actual_values = [x.value for x in contiguous_intervals]

        assert expected_values == actual_values

    def test_noncontiguous_intervals_added(self):
        input_value = {
            ClosedIntegerInterval((3, 4)),
            ClosedIntegerInterval((0, 1)),
            ClosedIntegerInterval((7, 7)),
        }

        expected_values = [
            ClosedIntegerInterval((0, 1)).value,
            ClosedIntegerInterval((2, 2)).value,
            ClosedIntegerInterval((3, 4)).value,
            ClosedIntegerInterval((5, 6)).value,
            ClosedIntegerInterval((7, 7)).value,
        ]

        contiguous_intervals = make_contiguous(input_value, 7)

        actual_values = [x.value for x in contiguous_intervals]

        assert expected_values == actual_values

    def test_last_noncontiguous_interval_added(self):
        input_value = {
            ClosedIntegerInterval((3, 4)),
            ClosedIntegerInterval((0, 1)),
            ClosedIntegerInterval((7, 7)),
        }

        expected_values = [
            ClosedIntegerInterval((0, 1)).value,
            ClosedIntegerInterval((2, 2)).value,
            ClosedIntegerInterval((3, 4)).value,
            ClosedIntegerInterval((5, 6)).value,
            ClosedIntegerInterval((7, 7)).value,
            ClosedIntegerInterval((8, 10)).value,
        ]

        contiguous_intervals = make_contiguous(input_value, 10)

        actual_values = [x.value for x in contiguous_intervals]

        assert expected_values == actual_values
