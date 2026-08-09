#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Implementation of parent size & address observable memory elements."""

import typing

from ._observable import Observable

T = typing.TypeVar("T", bound="AddressObservedElement")


class AddressObservedElement:
    address_change_notifier: Observable

    def __init__(self: T, **kwargs: typing.Any) -> None:
        """Construct ``AddressObservedElement`` object."""
        super().__init__(**kwargs)
        self.address_change_notifier = Observable()


U = typing.TypeVar("U", bound="SizeObservedElement")


class SizeObservedElement:
    size_change_notifier: Observable

    def __init__(self: U, **kwargs: typing.Any) -> None:
        """Construct ``SizeObservedElement`` object."""
        super().__init__(**kwargs)
        self.size_change_notifier = Observable()
