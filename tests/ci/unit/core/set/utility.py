#
# Copyright 2023 Russell Smiley
# SPDX-License-Identifier: MIT
#

import abc
import typing

T = typing.TypeVar("T", bound="SetTestBase")
U = typing.TypeVar("U")
V = typing.TypeVar("V")


class SetTestBase(typing.Generic[U, V], abc.ABC):
    set_under_test: U

    def __init__(self):
        self.set_under_test = self.get_set_type()()

    @staticmethod
    @abc.abstractmethod
    def get_set_type() -> U:
        raise NotImplementedError()

    @staticmethod
    @abc.abstractmethod
    def get_element_type() -> V:
        raise NotImplementedError()

    def generate_element(self: T, name: str) -> V:
        e = self.get_element_type()()
        e["name"] = name

        return e
