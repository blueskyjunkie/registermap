#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

import typing

from ....core._observable import Observable
from ....core.constraints import ConstraintTable
from ....core.io_model import ConstraintCollection

_T = typing.TypeVar("_T", bound="Parameter")


class Parameter(Observable):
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
