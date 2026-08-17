#
# Copyright 2017 Russell Smiley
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

import typing

from registermap.core.elements.base._parameter import Parameter

from ....core._observable import Observable
from ....core.observer import SizeChangeObserver
from ....exceptions import ConfigurationError

_T = typing.TypeVar("_T", bound="BooleanParameter")


class BooleanParameter(Parameter):
    def __init__(
        self: _T,
        name: typing.Optional[str] = None,
        value: bool = True,
    ) -> None:
        super().__init__(name=name, value=value)

    def validate(self: _T, value: typing.Any) -> None:
        if not isinstance(value, bool):
            raise ConfigurationError("Must be specified as boolean")


_U = typing.TypeVar("_U", bound="GlobalParameter")


class GlobalParameter(Parameter):
    __parameter_name = "global"

    def __init__(self: _U, element: typing.Any) -> None:
        self.__element = element
        super().__init__(
            name=self.__parameter_name, value=self.__evaluate_global()
        )

    def __evaluate_global(self: _U) -> bool:
        is_global = False
        if self.__element.parent is None:
            is_global = True

        return is_global

    # Deliberately read-only: "global" is derived from element.parent, never
    # independently assigned (Parameter.value is read-write; Python's
    # property mechanism already rejects assignment here at runtime).
    @property  # type: ignore[misc]
    def value(self: _U) -> bool:
        return self.__evaluate_global()


_V = typing.TypeVar("_V", bound="IntParameter")


class IntParameter(Parameter):
    def __init__(
        self: _V,
        name: typing.Optional[str] = None,
        value: int = 0,
    ) -> None:
        super().__init__(name=name, value=value)

    def validate(self: _V, value: typing.Any) -> None:
        if not isinstance(value, int):
            raise ConfigurationError("Must be an int, not {0}".format(value))


_W = typing.TypeVar("_W", bound="PositiveIntParameter")


class PositiveIntParameter(IntParameter):
    def __init__(
        self: _W,
        name: typing.Optional[str] = None,
        value: int = 0,
    ) -> None:
        super().__init__(name=name, value=value)

    def validate(self: _W, value: typing.Any) -> None:
        super().validate(value)

        if value < 0:
            raise ConfigurationError(
                "Must be a positive int, not {0}".format(value)
            )


_X = typing.TypeVar("_X", bound="StringParameter")


class StringParameter(Parameter):
    def __init__(
        self: _X,
        name: typing.Optional[str] = None,
        value: str = "",
    ) -> None:
        super().__init__(name=name, value=value)

    def validate(self: _X, value: typing.Any) -> None:
        if not isinstance(value, str):
            raise ConfigurationError(
                "Must be a string, not {0}".format(type(value))
            )


_Y = typing.TypeVar("_Y", bound="NameParameter")


class NameParameter(StringParameter):
    __parameter_name = "name"

    def __init__(self: _Y, value: str = "unassigned") -> None:
        super().__init__(name=self.__parameter_name, value=value)


_Z = typing.TypeVar("_Z", bound="ResetValueParameter")


class ResetValueParameter(PositiveIntParameter):
    __parameter_name = "resetValue"

    def __init__(self: _Z, value: int = 0, size: int = 0) -> None:
        """
        :type value: int
        :type size: int
        """
        self.__validate_size(size)
        self.__number_bits = size

        super().__init__(name=self.__parameter_name, value=value)

    @property
    def max_value(self: _Z) -> int:
        this_max = pow(2, self.__number_bits) - 1

        return this_max

    @property
    def size(self: _Z) -> int:
        return self.__number_bits

    # mypy loses track of the size property/setter pair if a method is
    # defined between them, so __validate_size is kept below both instead.
    @size.setter
    def size(self: _Z, value: int) -> None:
        self.__validate_size(value)
        self.__number_bits = value

    def __validate_size(self: _Z, value: int) -> None:
        if (not isinstance(value, int)) or (value < 0):
            raise ConfigurationError(
                "Size must be positive int, {0}".format(value)
            )

    def validate(self: _Z, value: typing.Any) -> None:
        super().validate(value)

        max_value = self.max_value
        if value > max_value:
            raise ConfigurationError(
                "Reset value cannot exceed number of bits of field, {0} "
                "maximum, {1} specified".format(max_value, value)
            )


_AA = typing.TypeVar("_AA", bound="SizeParameter")


class SizeParameter(Parameter):
    __parameter_name = "size"

    def __init__(self: _AA, size_reset_parameter: ResetValueParameter) -> None:
        super().__init__(name=self.__parameter_name)
        assert isinstance(size_reset_parameter, ResetValueParameter)

        self.__size_change_observer = SizeChangeObserver(self)
        self.__size_reset_parameter = size_reset_parameter

        self.size_change_notifier = Observable()

    @property
    def value(self: _AA) -> int:
        return self.__size_reset_parameter.size

    @value.setter
    def value(self: _AA, value: int) -> None:
        self.__size_reset_parameter.size = value

    def review_size_change(self: _AA) -> None:
        # Cascade the size change
        self.size_change_notifier.notify_observers()
