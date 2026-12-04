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

import collections
import typing

from ....exceptions import ConfigurationError

_T = typing.TypeVar("_T", bound="ElementList")


class ElementList(collections.OrderedDict):
    """
    Manage the instances of addressable memory elements such as module and
    register.

    The list maintains the notification relationships between element regarding
    address and size changes.
    """

    def __init__(
        self: _T, owner: typing.Any, observe_last_address: bool = False
    ) -> None:
        """
        :param owner: RegisterMap or Module object who "owns" the list of sub
        elements.
        :param observe_last_address: When True, the owner is also subscribed to
        the address change notifier of the last element in the list, and that
        subscription moves to each element that becomes the last entry (an
        appended element, or a replacement of the last key).
        """
        super().__init__()
        self.__owner = owner
        self.__observe_last_address = observe_last_address

    def __setitem__(self: _T, key: str, value: typing.Any) -> None:
        try:
            previous_element_key = next(reversed(self))
            previous_element = self[previous_element_key]
        except StopIteration:
            # This is the first register added.
            previous_element = self.__owner.first_element

        # Only needed for the last-address subscription; None when the list was
        # empty, so the owner's first element is never touched.
        previous_last = (
            previous_element if self and self.__observe_last_address else None
        )

        super().__setitem__(key, value)

        # Link the value being added to it's previous element in the list.
        value.previous_element = previous_element

        # Size change of an element means the owner might also need to change
        # size.
        value.size_change_notifier.add_observer(self.__owner.size_observer)

        # Address change of an element implies a potential size change to its
        # owner.
        value["constraints"].address_change_notifier.add_observer(
            self.__owner.size_observer
        )
        value.review_address_change()

        # Only a set that leaves ``key`` as the last entry (an append, or a
        # replacement of the last key) moves the subscription. Overwriting an
        # earlier key leaves the last entry, and so the subscription, unchanged.
        if self.__observe_last_address and next(reversed(self)) == key:
            self.__move_last_address_subscription(previous_last, value)

    def __move_last_address_subscription(
        self: _T,
        previous_last: typing.Optional[typing.Any],
        last: typing.Optional[typing.Any],
    ) -> None:
        """Subscribe the owner to the address of ``last`` only.

        The owner's subscription to ``previous_last`` is removed first, so the
        same element being re-added as last is left subscribed exactly once.
        ``previous_last`` is None when the list was empty; the owner's first
        element is not in the list and is not touched. ``last`` is None when the
        list is left empty, in which case the owner holds no address
        subscription.
        """
        observer = self.__owner.size_observer
        if previous_last is not None:
            notifier = previous_last.address_change_notifier
            if observer in notifier.observers:
                notifier.remove_observer(observer)
        if last is not None:
            last.address_change_notifier.add_observer(observer)

    def discard(self: _T, key: str, element: typing.Any) -> None:
        """Undo the latest add of an element, removing its owner subscriptions.

        Only the latest add is undone. Owner-side subscriptions that were never
        made (e.g. after a failed add) are skipped. When the list observes the
        last address, the owner's address subscription moves back to the new
        last entry, or is dropped if the list becomes empty. Does not notify
        observers. Absent keys and entries that are not ``element`` are ignored
        silently.

        :param key: Name the element is stored under in the list.
        :param element: Element that was added under ``key``. Ignored unless it
            is the stored entry.
        :raises ConfigurationError: If ``element`` is the stored entry under
            ``key`` but not the last entry. Nothing changes, because the
            successor's ``previous_element`` is never relinked.
        """
        if key not in self or self[key] is not element:
            return

        if next(reversed(self)) != key:
            raise ConfigurationError(
                f"Cannot discard '{key}': it is not the last entry."
            )

        observer = self.__owner.size_observer
        size_notifier = element.size_change_notifier
        address_notifier = element["constraints"].address_change_notifier
        if observer in size_notifier.observers:
            size_notifier.remove_observer(observer)
        if observer in address_notifier.observers:
            address_notifier.remove_observer(observer)
        super().__delitem__(key)

        if self.__observe_last_address:
            remaining_key = next(reversed(self), None)
            new_last = None if remaining_key is None else self[remaining_key]
            self.__move_last_address_subscription(element, new_last)
