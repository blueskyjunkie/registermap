# Copyright 2018 Russell Smiley
#
# This file is part of registermap.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Size change observer."""

import typing

from ._interface import Observer

T = typing.TypeVar("T", bound="SizeChangeObserver")


class SizeChangeObserver(Observer):
    """Narrow the generic Observer to size change events."""

    __owner: typing.Any

    def __init__(self: T, owner: typing.Any) -> None:
        """Construct ``SizeChangeObserver`` object.

        Args:
            owner: The observer class that wants to be notified of size changes.
        """
        super().__init__()

        self.__owner = owner

    def update(
        self: T,
        observable: typing.Any,
        arguments: typing.Optional[typing.Any] = None,
    ) -> None:
        """Notify the owner of a size change event.

        The observable and arguments are ignored.
        """
        self.__owner.review_size_change()
