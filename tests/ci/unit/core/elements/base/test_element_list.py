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
from registermap.exceptions import ConfigurationError

Entries = typing.List[typing.Tuple[str, int]]
Observers = typing.Tuple[
    typing.List[typing.Any],
    typing.List[typing.Any],
    typing.List[typing.Any],
]


def entries(elements: ElementList) -> Entries:
    """Keys and value identities, in order; ``==`` on values can mislead."""
    return [(key, id(value)) for key, value in elements.items()]


class RecordingObserver:
    """Observer that records which observables notified it."""

    def __init__(self) -> None:
        self.notified_by: typing.List[Observable] = []

    def update(
        self, observable: Observable, arguments: typing.Any = None
    ) -> None:
        self.notified_by.append(observable)


class FakeOwner:
    """Minimal owner of an ``ElementList``."""

    def __init__(self) -> None:
        self.first_element = None
        self.size_observer = RecordingObserver()


class FakeConstraints:
    """Minimal constraints of a ``FakeElement``."""

    def __init__(self) -> None:
        self.address_change_notifier = Observable()


class FakeElement:
    """Minimal element that an ``ElementList`` can link and subscribe to."""

    def __init__(self) -> None:
        self.previous_element: typing.Any = None
        self.size_change_notifier = Observable()
        self.address_change_notifier = Observable()
        self.constraints = FakeConstraints()

    def __getitem__(self, key: str) -> typing.Any:
        return {"constraints": self.constraints}[key]

    def review_address_change(self) -> None:
        pass

    def observers(self) -> Observers:
        return (
            list(self.size_change_notifier.observers),
            list(self.constraints.address_change_notifier.observers),
            list(self.address_change_notifier.observers),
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


class ReviewError(Exception):
    """Failure raised while reviewing an ``UnreviewableElement``."""


class UnreviewableElement(FakeElement):
    """Element that records its state, then fails its address review."""

    def __init__(self) -> None:
        super().__init__()
        self.at_review: typing.Tuple[typing.Any, typing.List[typing.Any]]

    def review_address_change(self) -> None:
        self.at_review = (
            self.previous_element,
            list(self.address_change_notifier.observers),
        )
        raise ReviewError()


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

    @pytest.mark.parametrize("observe_last_address", [True, False])
    def test_discard_of_element_that_is_not_last_raises_and_changes_nothing(
        self, observe_last_address: bool
    ) -> None:
        elements = ElementList(
            FakeOwner(), observe_last_address=observe_last_address
        )
        added = [FakeElement(), FakeElement(), FakeElement()]
        for index, element in enumerate(added):
            elements[str(index)] = element

        def state() -> typing.Tuple[Entries, typing.List[Observers]]:
            return (entries(elements), [x.observers() for x in added])

        before_discard = state()

        with pytest.raises(ConfigurationError):
            elements.discard("1", added[1])

        assert state() == before_discard


class TestElementListObserveLastAddress:
    def test_owner_is_notified_by_address_change_of_last_element_only(
        self,
    ) -> None:
        owner = FakeOwner()
        elements = ElementList(owner, observe_last_address=True)
        added = [FakeElement(), FakeElement(), FakeElement()]
        for index, element in enumerate(added):
            elements[str(index)] = element

        for element in added:
            element.address_change_notifier.notify_observers()

        assert owner.size_observer.notified_by == [
            added[-1].address_change_notifier
        ]

    @pytest.mark.parametrize("count, subscribed", [(3, [1]), (1, [])])
    def test_discard_of_last_element_moves_address_subscription_back(
        self, count: int, subscribed: typing.List[int]
    ) -> None:
        owner = FakeOwner()
        elements = ElementList(owner, observe_last_address=True)
        added = [FakeElement() for _ in range(count)]
        for index, element in enumerate(added):
            elements[str(index)] = element

        elements.discard(str(count - 1), added[-1])
        for element in added:
            element.address_change_notifier.notify_observers()

        assert owner.size_observer.notified_by == [
            added[index].address_change_notifier for index in subscribed
        ]

    def test_failed_add_and_its_discard_leave_address_on_previous_element(
        self,
    ) -> None:
        owner = FakeOwner()
        elements = ElementList(owner, observe_last_address=True)
        first = FakeElement()
        failed = UnreviewableElement()
        elements["first"] = first

        def subscribers() -> typing.Tuple[typing.List[typing.Any], ...]:
            return (
                list(first.address_change_notifier.observers),
                list(failed.address_change_notifier.observers),
            )

        with pytest.raises(ReviewError):
            elements["failed"] = failed
        after_failure = subscribers()
        elements.discard("failed", failed)

        previous_only = ([owner.size_observer], [])
        assert (failed.at_review, after_failure, subscribers()) == (
            (first, []),
            previous_only,
            previous_only,
        )

    def test_overwrite_of_middle_key_keeps_address_subscription_on_last(
        self,
    ) -> None:
        owner = FakeOwner()
        elements = ElementList(owner, observe_last_address=True)
        added = [FakeElement(), FakeElement(), FakeElement()]
        for index, element in enumerate(added):
            elements[str(index)] = element
        replacement = FakeElement()

        elements["1"] = replacement
        for element in (*added, replacement):
            element.address_change_notifier.notify_observers()

        assert owner.size_observer.notified_by == [
            added[-1].address_change_notifier
        ]

    def test_overwrite_of_last_key_moves_address_subscription_to_replacement(
        self,
    ) -> None:
        owner = FakeOwner()
        elements = ElementList(owner, observe_last_address=True)
        added = [FakeElement(), FakeElement(), FakeElement()]
        for index, element in enumerate(added):
            elements[str(index)] = element
        replacement = FakeElement()

        elements["2"] = replacement
        for element in (*added, replacement):
            element.address_change_notifier.notify_observers()

        assert owner.size_observer.notified_by == [
            replacement.address_change_notifier
        ]

    def test_owner_never_subscribes_to_element_address_without_flag(
        self,
    ) -> None:
        owner = FakeOwner()
        elements = ElementList(owner)
        first = FakeElement()
        second = FakeElement()

        def state() -> typing.Tuple[Observers, Observers]:
            return (first.observers(), second.observers())

        elements["first"] = first
        after_first = state()
        elements["second"] = second
        after_second = state()
        elements.discard("second", second)

        linked: Observers = ([owner.size_observer], [owner.size_observer], [])
        unlinked: Observers = ([], [], [])
        assert (after_first, after_second, state()) == (
            (linked, unlinked),
            (linked, linked),
            (linked, unlinked),
        )
