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
