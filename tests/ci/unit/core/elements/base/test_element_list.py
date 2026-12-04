#
# Copyright 2026 Russell Smiley
#
# This file is part of registerMap.
#
# registerMap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registerMap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
#

import typing

import pytest

from registermap.core._observable import Observable
from registermap.core.elements.base import ElementList

Entries = typing.List[typing.Tuple[str, int]]
Observers = typing.Tuple[typing.List[typing.Any], typing.List[typing.Any]]


def entries(elements: ElementList) -> Entries:
    """Keys and value identities, in order; ``==`` on values can mislead."""
    return [(key, id(value)) for key, value in elements.items()]


class FakeOwner:
    """Minimal owner of an ``ElementList``."""

    def __init__(self) -> None:
        self.first_element = None
        self.size_observer = object()


class FakeConstraints:
    """Minimal constraints of a ``FakeElement``."""

    def __init__(self) -> None:
        self.address_change_notifier = Observable()


class FakeElement:
    """Minimal element that an ``ElementList`` can link and subscribe to."""

    def __init__(self) -> None:
        self.previous_element: typing.Any = None
        self.size_change_notifier = Observable()
        self.constraints = FakeConstraints()

    def __getitem__(self, key: str) -> typing.Any:
        return {"constraints": self.constraints}[key]

    def review_address_change(self) -> None:
        pass

    def observers(self) -> Observers:
        return (
            list(self.size_change_notifier.observers),
            list(self.constraints.address_change_notifier.observers),
        )


class EqualElement(FakeElement):
    """Element that compares equal to any other ``FakeElement``."""

    __hash__ = FakeElement.__hash__

    def __eq__(self, other: object) -> bool:
        return isinstance(other, FakeElement)


class LinkError(Exception):
    """Failure raised while linking an ``UnlinkableElement``."""


class UnlinkableElement(FakeElement):
    """Element that fails when linked to a predecessor."""

    @property
    def previous_element(self) -> typing.Any:
        return None

    @previous_element.setter
    def previous_element(self, value: typing.Any) -> None:
        if value is not None:
            raise LinkError()


class TestElementListDiscard:
    def test_discard_reverses_add_of_element_and_owner_subscriptions(
        self,
    ) -> None:
        elements = ElementList(FakeOwner())
        first = FakeElement()
        second = FakeElement()
        elements["first"] = first
        second.size_change_notifier.add_observer(object())
        second.constraints.address_change_notifier.add_observer(object())

        def state() -> typing.Tuple[Entries, Observers, Observers]:
            return (entries(elements), first.observers(), second.observers())

        before_add = state()
        elements["second"] = second

        elements.discard("second", second)

        assert state() == before_add

    def test_discard_keeps_entry_that_is_not_the_given_element(self) -> None:
        owner = FakeOwner()
        elements = ElementList(owner)
        existing = FakeElement()
        elements["name"] = existing
        duplicate = EqualElement()
        # Subscribe the duplicate to the owner's observer. If discard did not
        # check identity, it would delete the existing entry and remove these
        # subscriptions. The assertion checks that neither happens.
        duplicate.size_change_notifier.add_observer(owner.size_observer)
        duplicate.constraints.address_change_notifier.add_observer(
            owner.size_observer
        )

        def state() -> typing.Tuple[Entries, Observers, Observers]:
            return (
                entries(elements),
                existing.observers(),
                duplicate.observers(),
            )

        before_discard = state()

        elements.discard("name", duplicate)

        assert state() == before_discard

    def test_discard_removes_element_whose_add_failed_before_subscribing(
        self,
    ) -> None:
        elements = ElementList(FakeOwner())
        first = FakeElement()
        failed = UnlinkableElement()
        elements["first"] = first

        def state() -> typing.Tuple[Entries, Observers, Observers]:
            return (entries(elements), first.observers(), failed.observers())

        before_add = state()
        with pytest.raises(LinkError):
            elements["failed"] = failed

        elements.discard("failed", failed)

        assert state() == before_add

    @pytest.mark.parametrize("missing", ["size", "address"])
    def test_discard_removes_element_lacking_one_owner_subscription(
        self, missing: str
    ) -> None:
        owner = FakeOwner()
        elements = ElementList(owner)
        element = FakeElement()

        def state() -> typing.Tuple[Entries, Observers]:
            return (entries(elements), element.observers())

        before_add = state()
        elements["name"] = element
        notifiers = {
            "size": element.size_change_notifier,
            "address": element.constraints.address_change_notifier,
        }
        notifiers[missing].remove_observer(owner.size_observer)

        elements.discard("name", element)

        assert state() == before_add

    def test_discard_of_absent_key_changes_nothing(self) -> None:
        owner = FakeOwner()
        elements = ElementList(owner)
        existing = FakeElement()
        elements["name"] = existing
        stranger = FakeElement()
        stranger.size_change_notifier.add_observer(owner.size_observer)
        stranger.constraints.address_change_notifier.add_observer(
            owner.size_observer
        )

        def state() -> typing.Tuple[Entries, Observers, Observers]:
            return (
                entries(elements),
                existing.observers(),
                stranger.observers(),
            )

        before_discard = state()

        elements.discard("absent", stranger)

        assert state() == before_discard
