#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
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
