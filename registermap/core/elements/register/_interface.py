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

from ....core.memory import AddressableElementInterface


class RegisterInterface(AddressableElementInterface, metaclass=abc.ABCMeta):
    @property
    @abc.abstractmethod
    def bit_map(self) -> typing.Any:
        pass

    @property
    @abc.abstractmethod
    def canonical_id(self) -> str:
        pass

    @property
    @abc.abstractmethod
    def size_bits(self) -> int:
        pass

    @abc.abstractmethod
    def add_field(
        self,
        name: str,
        register_bit_interval: typing.Any,
        field_bit_interval: typing.Optional[typing.Any] = None,
        is_global: bool = False,
    ) -> typing.Any:
        pass

    @abc.abstractmethod
    def __getitem__(self, item: str) -> typing.Any:
        pass

    @abc.abstractmethod
    def __setitem__(self, key: str, value: typing.Any) -> None:
        pass
