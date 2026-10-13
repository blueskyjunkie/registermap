#
# Copyright 2016 Russell Smiley
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
#

"""Definition of constraints on register map artifacts."""

import abc
import logging
import math
import typing

from ...exceptions import ConstraintError
from .._observable import Observable

log = logging.getLogger(__name__)

_T = typing.TypeVar("_T", bound="AbstractConstraint")


class AbstractConstraint(metaclass=abc.ABCMeta):
    constraint_types = {"size": 0, "address": 1}

    def __init__(self: _T) -> None:
        self._observer: typing.Optional[ConstraintObserver] = None
        self._notifier: typing.Optional[Observable] = None

    def _observe(self: _T, notifier: Observable) -> None:
        """Attach this constraint's observer to a memory space notifier.

        Call only after the constructor value has been validated, so that a
        rejected constructor never leaves an observer attached.

        Args:
            notifier: The memory space notifier whose events trigger validation.
        """
        self._observer = ConstraintObserver(self)
        self._notifier = notifier
        notifier.add_observer(self._observer)

    def detach(self: _T) -> None:
        """Remove this constraint's observer from the notifier it observes.

        Safe to call when no observer is attached.
        """
        if self._observer is None or self._notifier is None:
            return
        if self._observer in self._notifier.observers:
            self._notifier.remove_observer(self._observer)

    @property
    @abc.abstractmethod
    def value(self: _T) -> typing.Optional[int]:
        pass

    @value.setter
    @abc.abstractmethod
    def value(self: _T, v: int) -> None:
        pass

    @abc.abstractmethod
    def calculate(
        self: _T, value: typing.Optional[int]
    ) -> typing.Optional[int]:
        pass

    @abc.abstractmethod
    def validate(self: _T, value: typing.Optional[int]) -> None:
        pass


_U = typing.TypeVar("_U", bound="ConstraintObserver")


class ConstraintObserver:
    def __init__(self: _U, owner: AbstractConstraint) -> None:
        self.__owner = owner

    def update(
        self: _U, notifier: typing.Any, arguments: typing.Optional[typing.Any]
    ) -> None:
        current_constraint = self.__owner.value
        # The constraint can initially be None until it is set by the users and
        # while this is true, validation should not be done.
        if current_constraint is not None:
            # Redundantly setting the value to its current value will still
            # trigger the validation method.
            self.__owner.value = current_constraint


_V = typing.TypeVar("_V", bound="AlignmentMemoryUnits")


class AlignmentMemoryUnits(AbstractConstraint):
    """
    Alignment memory units means that the address will be aligned to the next
    highest multiple of the specified number of memory units.
    """

    name = "alignmentMemoryUnits"
    type = AbstractConstraint.constraint_types["address"]

    def __init__(
        self: _V,
        memory_space: typing.Any,
        constraint_value: typing.Optional[int] = None,
    ) -> None:
        super().__init__()

        self.__memory = memory_space

        if constraint_value is not None:
            self.__validate_constraint(constraint_value)
        self.__alignment_constraint = constraint_value
        self._observe(self.__memory.address_change_notifier)

    @property
    def value(self: _V) -> typing.Optional[int]:
        return self.__alignment_constraint

    @value.setter
    def value(self: _V, v: int) -> None:
        self.__validate_constraint(v)

        self.__alignment_constraint = v

    @staticmethod
    def __validate_constraint(value: int) -> None:
        assert isinstance(value, int)

        validate_positive_non_zero(value, "Alignment")

    def calculate(
        self: _V, value: typing.Optional[int]
    ) -> typing.Optional[int]:
        self.validate(value)
        assert isinstance(self.__alignment_constraint, int)

        if value is not None:
            modified_value = int(
                math.ceil(float(value) / self.__alignment_constraint)
                * self.__alignment_constraint
            )
        else:
            modified_value = None

        return modified_value

    def validate(self: _V, value: typing.Optional[int]) -> None:
        if value is not None:
            assert isinstance(value, int)

            validate_positive(value, "Address")


_W = typing.TypeVar("_W", bound="FixedAddress")


class FixedAddress(AbstractConstraint):
    """Constrain an address to never change from the specified value."""

    name = "fixedAddress"
    type = AbstractConstraint.constraint_types["address"]

    def __init__(
        self: _W,
        memory_space: typing.Any,
        constraint_value: typing.Optional[int] = None,
    ) -> None:
        super().__init__()

        self.__memory = memory_space

        if constraint_value is not None:
            self.__validate_constraint(constraint_value)
        self.__address_constraint = constraint_value
        self._observe(self.__memory.address_change_notifier)

    @property
    def value(self: _W) -> typing.Optional[int]:
        return self.__address_constraint

    @value.setter
    def value(self: _W, v: int) -> None:
        self.__validate_constraint(v)

        self.__address_constraint = v

    def __validate_constraint(self: _W, value: int) -> None:
        assert isinstance(value, int)
        validate_positive(value, "Fixed address constraint")

        if self.__memory.page_size_memory_units is not None:
            if self.__memory.is_page_register(value):
                raise ConstraintError(
                    "Cannot constrain address to page register"
                )

    def calculate(
        self: _W, value: typing.Optional[int]
    ) -> typing.Optional[int]:
        self.validate(value)
        assert isinstance(self.__address_constraint, int)

        fixed_address = self.__address_constraint
        current_address = value
        if (current_address is not None) and (current_address > fixed_address):
            raise ConstraintError(
                "Fixed address exceeded, "
                + hex(current_address)
                + " (current), "
                + hex(fixed_address)
                + " (constraint)"
            )
        return fixed_address

    def validate(self: _W, value: typing.Optional[int]) -> None:
        if value is not None:
            validate_positive(value, "Fixed address")


_X = typing.TypeVar("_X", bound="FixedSizeMemoryUnits")


class FixedSizeMemoryUnits(AbstractConstraint):
    """Constrain an element size to never change from the specified value.

    The size is defined as the number of memory units.

    eg. In a memory space with 32 bit memory units, a fixed size of 2 memory
    units means a size of 8 bytes.
    """

    name = "fixedSizeMemoryUnits"
    type = AbstractConstraint.constraint_types["size"]

    def __init__(
        self: _X,
        memory_space: typing.Any,
        constraint_value: typing.Optional[int] = None,
    ) -> None:
        super().__init__()

        self.__memory = memory_space

        if constraint_value is not None:
            self.validate(constraint_value)
        self.__size_constraint = constraint_value
        self._observe(self.__memory.size_change_notifier)

    @property
    def value(self: _X) -> typing.Optional[int]:
        return self.__size_constraint

    @value.setter
    def value(self: _X, v: int) -> None:
        self.validate(v)

        self.__size_constraint = v

    def calculate(
        self: _X, value: typing.Optional[int]
    ) -> typing.Optional[int]:
        self.validate(value)
        assert isinstance(self.__size_constraint, int)
        assert value is not None

        fixed_size = self.__size_constraint
        current_size = value
        if current_size > fixed_size:
            raise ConstraintError(
                "Fixed size exceeded, "
                + repr(current_size)
                + " (current), "
                + repr(fixed_size)
                + " (constraint)"
            )

        modified_value = self.__size_constraint
        return modified_value

    def validate(self: _X, value: typing.Optional[int]) -> None:
        # Unlike an address, a size value can never be None.
        assert isinstance(value, int)

        validate_positive(value, "Fixed size")


def validate_positive(value: int, id_text: str) -> None:
    """Test a value for positive integer.

    Raise an exception if false.

    :param value: The value to be tested
    :param id_text: Short text identifying the class of value for the exception
    """
    if (not isinstance(value, int)) or (value < 0):
        raise ConstraintError(id_text + " must be a positive integer")


def validate_positive_non_zero(value: int, id_text: str) -> None:
    """Test a value for positive, non-zero integer.

    Raise an exception if false.

    :param value: The value to be tested
    :param id_text: Short text identifying the class of value for the exception
    """
    if (not isinstance(value, int)) or (value < 1):
        raise ConstraintError(id_text + " must be a positive non-zero integer")
