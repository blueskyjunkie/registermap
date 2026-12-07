# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT

"""Observable interface."""

import logging
import typing

log = logging.getLogger(__name__)

T = typing.TypeVar("T", bound="Observable")


def notify_or_restore(
    notify: typing.Callable[[], None],
    restore: typing.Callable[[], None],
    description: str,
) -> None:
    """Run a notification, undoing the write it reports if it fails.

    Must be called after the new value has been written. If ``notify`` raises,
    ``restore`` puts back the previous state, ``notify`` is run again so that
    observers recompute against the restored state, and the original exception
    is re-raised unchanged. A failure during that re-notification is logged and
    swallowed so the original exception is the one that propagates.

    Observers that ran before the failure stay mutated until the second
    ``notify``, so observer reviews must be idempotent: recomputing against
    the restored state has to converge on the previous state.

    Args:
        notify: Callable that notifies observers of the written state.
        restore: Callable that reinstates the state held before the write.
        description: Identifies the changed state in the log message.
    """
    try:
        notify()
    except Exception:
        restore()
        try:
            notify()
        except Exception:
            log.warning(
                "Re-notification after restoring %s failed.",
                description,
                exc_info=True,
            )
        raise


class Observable:
    """Interface of a class that wants other classes to see its events."""

    # http://python-3-patterns-idioms-test.readthedocs.io/en/latest/Observer.html

    changed: bool
    observers: typing.List[typing.Any]

    def __init__(self: T) -> None:
        """Construct ``Observable`` object."""
        self.observers = []
        self.changed = False

    def add_observer(self: T, this_observer: typing.Any) -> None:
        """Register an observer.

        Args:
            this_observer:
        """
        if this_observer not in self.observers:
            self.observers.append(this_observer)

    def notify_observers(
        self: T, arguments: typing.Optional[typing.Any] = None
    ) -> None:
        """Notify observers of an event.

        Args:
            arguments:
        """
        for this_observer in self.observers:
            this_observer.update(self, arguments)

    def notify_observers_best_effort(self: T, description: str) -> None:
        """Notify every observer, logging rather than propagating failures.

        Each observer is updated in order even if an earlier one raises. Each
        exception is logged as a warning, naming ``description``, and swallowed.
        Use where the caller is already handling a failure and must not have
        its own exception replaced by a later observer's.

        Args:
            description: Identifies the changed state in the log message.
        """
        for this_observer in self.observers:
            try:
                this_observer.update(self, None)
            except Exception:
                log.warning(
                    "Observer failed while notifying best effort about %s.",
                    description,
                    exc_info=True,
                )

    def remove_observer(self: T, this_observer: typing.Any) -> None:
        """Unregister an observer.

        Args:
            this_observer: Observer to be removed
        """
        log.debug("Removing observer: " + repr(this_observer))
        self.observers.remove(this_observer)

    def remove_observers(self: T) -> None:
        """Unregister all observers."""
        log.warning("Removing all observers.")
        self.observers = []
