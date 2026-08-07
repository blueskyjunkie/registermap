#
# Copyright 2017 Russell Smiley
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

import collections.abc


class OrderedSet(collections.abc.MutableSet):
    """A set that iterates in insertion order.

    Backed by a plain ``dict`` (used as an ordered key store; values are
    unused) rather than a hand-rolled doubly linked list, since dict
    iteration order has been guaranteed by the language since Python 3.7.
    """

    def __init__(self, iterable=None):
        self._map: dict = {}
        if iterable is not None:
            self |= iterable

    def __len__(self):
        return len(self._map)

    def __contains__(self, key):
        return key in self._map

    def add(self, key):
        self._map[key] = None

    def discard(self, key):
        self._map.pop(key, None)

    def remove(self, key):
        try:
            del self._map[key]
        except KeyError:
            raise KeyError("item not in set")

    def __iter__(self):
        return iter(self._map)

    def __reversed__(self):
        return reversed(self._map)

    def pop(self, last=True):
        if not self._map:
            raise KeyError("set is empty")
        key = next(reversed(self._map)) if last else next(iter(self._map))
        del self._map[key]
        return key

    def __repr__(self):
        if not self:
            return "%s()" % (self.__class__.__name__,)
        return "%s(%r)" % (self.__class__.__name__, list(self))

    def __eq__(self, other):
        if isinstance(other, OrderedSet):
            return len(self) == len(other) and list(self) == list(other)
        return set(self) == set(other)


class ElementSet(OrderedSet):
    def __init__(self):
        super().__init__()

    def find(self, name):
        """
        Find Element's in the ElementSet with the specified name. Assumes
        Element's have a name property for comparison.

        :param name: Name of Element to find in set.

        :return: Set of Element.
        """
        found_from_name = {x for x in self if x["name"] == name}

        return found_from_name
