#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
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
