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

_T = typing.TypeVar("_T", bound="ElementList")


class ElementList(collections.OrderedDict):
    """
    Manage the instances of addressable memory elements such as module and
    register.

    The list maintains the notification relationships between element regarding
    address and size changes.
    """

    def __init__(self: _T, owner: typing.Any) -> None:
        """
        :param owner: RegisterMap or Module object who "owns" the list of sub
        elements.
        """
        super().__init__()
        self.__owner = owner

    def __setitem__(self: _T, key: str, value: typing.Any) -> None:
        try:
            previous_element_key = next(reversed(self))
            previous_element = self[previous_element_key]
        except StopIteration:
            # This is the first register added.
            previous_element = self.__owner.first_element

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

    def discard(self: _T, key: str, element: typing.Any) -> None:
        """Remove an element and the owner subscriptions added for it.

        Reverses the owner-side subscriptions made by ``__setitem__``, skipping
        any that were never made (e.g. after a failed add). Intended to undo the
        latest add; does not relink a successor's previous_element.

        Args:
            key: Name the element is stored under in the list.
            element: Element that was added under ``key``. Ignored unless it is
                the stored entry.
        """
        if key not in self or self[key] is not element:
            return

        observer = self.__owner.size_observer
        size_notifier = element.size_change_notifier
        address_notifier = element["constraints"].address_change_notifier
        if observer in size_notifier.observers:
            size_notifier.remove_observer(observer)
        if observer in address_notifier.observers:
            address_notifier.remove_observer(observer)
        super().__delitem__(key)
