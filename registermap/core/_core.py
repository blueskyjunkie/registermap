#  Copyright (c) 2023 Russell Smiley
# SPDX-License-Identifier: MIT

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
