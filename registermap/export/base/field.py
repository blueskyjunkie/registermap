#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Define field properties relating to register map export."""

import abc
import typing


class FieldBase(metaclass=abc.ABCMeta):
    """
    Representation of a Field for output using jinja2.
    """

    def __init__(self, element: typing.Any) -> None:
        super().__init__()

        self._element = element

    @property
    def name(self) -> str:
        """
        The name of the bit field.
        """
        return self._element["name"]

    @property
    def size(self) -> int:
        """
        The number of bits in the bit field.
        """
        return self._element["size"]

    @property
    @abc.abstractmethod
    def type(self) -> str:
        """
        The data type to be used in the declaration of the bit field.

        Many languages require a type to be declared for the bit field element,
        so this method is added to provide for that.
        """
        pass
