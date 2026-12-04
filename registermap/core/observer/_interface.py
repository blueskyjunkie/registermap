# Copyright 2016 Russell Smiley
# SPDX-License-Identifier: MIT

"""Observer interface."""

import abc
import typing

T = typing.TypeVar("T", bound="Observer")


class Observer(abc.ABC):
    """Abstract interface that wants to observe events from other classes."""

    @abc.abstractmethod
    def update(
        self: T,
        observable: typing.Any,
        arguments: typing.Optional[typing.Any] = None,
    ) -> None:
        """Update this observer with the latest event.

        The observable object will call this method for each of it's registered
        observers when it wants to notify them of an event.

        Args:
            observable: The observable object that is calling this method.
            arguments:  Optional arguments that the observable object may pass.
        """
        pass
