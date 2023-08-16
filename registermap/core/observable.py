# Copyright 2018 Russell Smiley
#
# This file is part of registermap.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Observable interface."""

import logging
import typing

log = logging.getLogger(__name__)

T = typing.TypeVar("T", bound="Observable")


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

    def remove_observer(self: T, this_observer: typing.Any) -> None:
        """Unregister an observer.

        Args:
            this_observer: Observer to be removed
        """
        log.warning("Removing observer: " + repr(this_observer))
        self.observers.remove(this_observer)

    def remove_observers(self: T) -> None:
        """Unregister all observers."""
        log.warning("Removing all observers.")
        self.observers = []
