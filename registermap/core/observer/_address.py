# Copyright 2018 Russell Smiley
#
# This file is part of registermap.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Address change observer."""

import typing

from ._interface import Observer

T = typing.TypeVar("T", bound="AddressChangeObserver")


class AddressChangeObserver(Observer):
    """Narrow the generic Observer to address change events."""

    __owner: typing.Any

    def __init__(self: T, owner: typing.Any) -> None:
        """Construct ``AddressChangeObserver`` object.

        Args:
            owner:  The observer class that wants to be notified of address
                    changes.
        """
        self.__owner = owner

    def update(
        self: T,
        observable: typing.Any,
        arguments: typing.Optional[typing.Any] = None,
    ) -> None:
        """Notify the owner of an address change event.

        The observable and arguments are ignored.
        """
        self.__owner.review_address_change()
