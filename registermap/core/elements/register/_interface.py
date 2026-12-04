#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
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
