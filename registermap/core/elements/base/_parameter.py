#
# Copyright 2017 Russell Smiley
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

import typing

from ....core._observable import Observable
from ....core.constraints import ConstraintTable
from ....core.io_model import ConstraintCollection
from ....exceptions import ParseError
from ....export.io import yaml
from ....export.io.yaml.parameters.encode import (
    parameter as YamlEncodedParameter,
)

_T = typing.TypeVar("_T", bound="Parameter")


class Parameter(Observable, yaml.Export, yaml.Import):
    def __init__(
        self: _T,
        name: typing.Optional[str] = None,
        value: typing.Any = None,
    ) -> None:
        super().__init__()

        self.validate(value)
        self.name = name
        self.__value = value

        if value is not None:
            # notify an initial value
            self.notify_observers()

    def validate(self: _T, value: typing.Any) -> None:
        # By default, do nothing (implicitly pass validation)
        pass

    @property
    def value(self: _T) -> typing.Any:
        return self.__value

    @value.setter
    def value(self: _T, value: typing.Any) -> None:
        self.validate(value)
        self.__value = value

        # Notify any observers.
        self.notify_observers()

    @classmethod
    def from_yaml_data(  # type: ignore[override]
        cls: typing.Type[_T],
        yaml_data: dict,
        name: str,
        optional: bool = False,
    ) -> _T:
        # `name` is required here to select which key to read, unlike the
        # base `yaml.Import.from_yaml_data(cls, yamlData)` contract.
        parameter = cls()
        parameter.name = name

        if name in yaml_data.keys():
            # Don't modify the data type discovered by yaml parsing.
            parameter.__value = yaml_data[name]
        elif optional:
            parameter.__value = None
        elif not optional:
            raise ParseError("Parameter is not in yaml data, " + repr(name))

        return parameter

    def to_yaml_data(self: _T) -> typing.Any:
        # Assume the data can be stored directly in yaml.
        yaml_data = YamlEncodedParameter(self.name, self.value)
        return yaml_data


_U = typing.TypeVar("_U", bound="ConstraintsParameter")


class ConstraintsParameter(Parameter):
    __parameter_name = "constraints"

    def __init__(
        self: _U,
        memory_space: typing.Any,
        valid_constraints: typing.Optional[typing.Collection[str]] = None,
    ) -> None:
        super().__init__(
            self.__parameter_name,
            ConstraintTable(memory_space, valid_constraints=valid_constraints),
        )

    @classmethod
    def from_data(
        cls: typing.Type[_U],
        model: ConstraintCollection,
        memory_space: typing.Any,
    ) -> _U:
        parameter = cls(memory_space)
        parameter.value = ConstraintTable.from_data(model, memory_space)
        return parameter

    @classmethod
    def from_yaml_data(  # type: ignore[override]
        cls: typing.Type[_U],
        yaml_data: dict,
        memory_space: typing.Any,
        optional: bool = False,
    ) -> _U:
        parameter = cls(memory_space)
        parameter.value = ConstraintTable.from_yaml_data(
            yaml_data, memory_space, optional=optional
        )
        return parameter

    def to_yaml_data(self: _U) -> typing.Any:
        return self.value.to_yaml_data()
