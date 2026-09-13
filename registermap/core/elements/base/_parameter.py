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
