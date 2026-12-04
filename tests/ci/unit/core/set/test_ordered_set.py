#
# Copyright 2026 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.set._element_set import OrderedSet


class TestOrderedSetConstructor:
    def test_default_constructor_is_empty(self):
        under_test = OrderedSet()

        assert len(under_test) == 0

    def test_constructed_from_iterable(self):
        under_test = OrderedSet([1, 2, 3])

        assert len(under_test) == 3
        assert list(under_test) == [1, 2, 3]


class TestOrderedSetContains:
    def test_contains_added_item(self):
        under_test = OrderedSet()
        under_test.add(1)

        assert 1 in under_test

    def test_does_not_contain_absent_item(self):
        under_test = OrderedSet()

        assert 1 not in under_test


class TestOrderedSetReversed:
    def test_reversed_order(self):
        under_test = OrderedSet([1, 2, 3])

        assert list(reversed(under_test)) == [3, 2, 1]


class TestOrderedSetPop:
    def test_pop_default_removes_last(self):
        under_test = OrderedSet([1, 2, 3])

        popped = under_test.pop()

        assert popped == 3
        assert list(under_test) == [1, 2]

    def test_pop_first(self):
        under_test = OrderedSet([1, 2, 3])

        popped = under_test.pop(last=False)

        assert popped == 1
        assert list(under_test) == [2, 3]

    def test_pop_empty_raises(self):
        under_test = OrderedSet()

        with pytest.raises(KeyError, match="set is empty"):
            under_test.pop()


class TestOrderedSetRepr:
    def test_repr_empty(self):
        under_test = OrderedSet()

        assert repr(under_test) == "OrderedSet()"

    def test_repr_non_empty(self):
        under_test = OrderedSet([1, 2])

        assert repr(under_test) == "OrderedSet([1, 2])"


class TestOrderedSetEqualOperator:
    def test_equal_ordered_set_same_contents(self):
        assert OrderedSet([1, 2]) == OrderedSet([1, 2])

    def test_not_equal_ordered_set_different_contents(self):
        assert not OrderedSet([1, 2]) == OrderedSet([1, 3])

    def test_not_equal_ordered_set_different_length(self):
        assert not OrderedSet([1, 2]) == OrderedSet([1, 2, 3])
