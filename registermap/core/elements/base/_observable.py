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

import abc
import typing

_T = typing.TypeVar("_T", bound="SizeObservableInterface")


class SizeObservableInterface(metaclass=abc.ABCMeta):
    @abc.abstractmethod
    def review_size_change(self: _T) -> None:
        pass


_U = typing.TypeVar("_U", bound="AddressObservableInterface")


class AddressObservableInterface(metaclass=abc.ABCMeta):
    @abc.abstractmethod
    def review_address_change(self: _U) -> None:
        pass
