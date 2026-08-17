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

import collections
import typing

from registermap.core.elements.base._parameter import Parameter

from ....core.elements.field import Field
from ....exceptions import ConfigurationError

_T = typing.TypeVar("_T", bound="BitFieldsParameter")


class BitFieldsParameter(Parameter):
    __parameter_name = "bitFields"

    def __init__(self: _T) -> None:
        super().__init__(self.__parameter_name, collections.OrderedDict())

    @classmethod
    def from_yaml_data(  # type: ignore[override]
        cls: typing.Type[_T],
        yaml_data: dict,
        optional: bool = False,
        parent: typing.Optional[typing.Any] = None,
    ) -> _T:
        parameter = cls()
        if (not optional) and (cls.__parameter_name not in yaml_data.keys()):
            raise ConfigurationError("Bitfields not defined in yaml data")
        elif cls.__parameter_name in yaml_data.keys():
            for bit_field_yaml_data in yaml_data[cls.__parameter_name]:
                bit_field = Field.from_yaml_data(
                    bit_field_yaml_data, parent_register=parent
                )
                parameter.value[bit_field["name"]] = bit_field

        return parameter

    def to_yaml_data(self: _T) -> dict:
        yaml_data: dict = {self.__parameter_name: list()}

        for bit_field in self.value.values():
            yaml_data[self.__parameter_name].append(bit_field.to_yaml_data())

        return yaml_data


_U = typing.TypeVar("_U", bound="ModeParameter")


class ModeParameter(Parameter):
    # The default to_yaml_data method implemented in Parameter is adequate for
    # this child.
    valid_modes = ["ro", "rw", "wo", "w1c", "w0c"]

    __parameter_name = "mode"

    def __init__(self: _U, value: str = "rw") -> None:
        super().__init__(self.__parameter_name, value)
        self.validate(value)

    def validate(self: _U, value: typing.Any) -> None:
        if value not in self.valid_modes:
            raise ConfigurationError(
                "Invalid value, "
                + repr(value)
                + " valid value are, "
                + repr(self.valid_modes)
            )

    @classmethod
    def from_yaml_data(  # type: ignore[override]
        cls: typing.Type[_U],
        yaml_data: dict,
        optional: bool = False,
    ) -> _U:
        parameter = super(ModeParameter, cls).from_yaml_data(
            yaml_data, cls.__parameter_name, optional=optional
        )
        if optional and (parameter.value is None):
            parameter.value = "rw"
        elif not optional:
            parameter.validate(parameter.value)

        return parameter


_V = typing.TypeVar("_V", bound="GlobalParameter")


class GlobalParameter(Parameter):
    __parameter_name = "global"

    def __init__(self: _V, element: typing.Any) -> None:
        super().__init__(self.__parameter_name, element)

        self.__element = element

    def validate(self: _V, value: typing.Any) -> None:
        pass

    @property  # type: ignore[misc]
    def value(self: _V) -> bool:
        is_global = False
        if self.__element.parent is None:
            is_global = True

        return is_global

    @value.setter
    def value(self: _V, value: typing.Any) -> None:
        # This method cannot be used, but need to override the behaviour from
        # parent class.
        assert False

    @classmethod
    def from_yaml_data(  # type: ignore[override]
        cls: typing.Type[_V],
        yaml_data: dict,
        optional: bool = True,
    ) -> None:
        pass


_W = typing.TypeVar("_W", bound="PublicParameter")


class PublicParameter(Parameter):
    # The default to_yaml_data method implemented in Parameter is adequate for
    # this child.
    __parameter_name = "public"

    def __init__(self: _W, value: bool = True) -> None:
        super().__init__(self.__parameter_name, value)
        self.validate(value)

    def validate(self: _W, value: typing.Any) -> None:
        if not isinstance(value, bool):
            raise ConfigurationError("Public must be specified as boolean")

    @classmethod
    def from_yaml_data(  # type: ignore[override]
        cls: typing.Type[_W],
        yaml_data: dict,
        optional: bool = False,
    ) -> _W:
        parameter = super(PublicParameter, cls).from_yaml_data(
            yaml_data, cls.__parameter_name, optional=optional
        )
        if optional and (parameter.value is None):
            parameter.value = True
        elif not optional:
            parameter.validate(parameter.value)

        return parameter
