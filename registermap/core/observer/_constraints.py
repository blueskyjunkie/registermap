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

"""Constraints change observer."""

import typing

from ._interface import Observer

T = typing.TypeVar("T", bound="ConstraintsChangeObserver")


class ConstraintsChangeObserver(Observer):
    """Narrow the generic Observer to constraints-change events.

    Used by `Register` (specs/system/004-io-model-migration/ RN5) to
    re-mirror its live `ConstraintTable` onto the pydantic `RegisterData`,
    and by `Module` (specs/system/004-io-model-migration/ MN5) to do the
    same onto `ModuleData`, when a constraint is added, removed, or loaded.
    """

    __owner: typing.Any

    def __init__(self: T, owner: typing.Any) -> None:
        """Construct ``ConstraintsChangeObserver`` object.

        Args:
            owner: The observer class that wants to be notified of constraint
                changes.
        """
        super().__init__()

        self.__owner = owner

    def update(
        self: T,
        observable: typing.Any,
        arguments: typing.Optional[typing.Any] = None,
    ) -> None:
        """Notify the owner of a constraints-change event.

        The observable and arguments are ignored.
        """
        self.__owner.review_constraints_change()
