#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import typing

from registermap.core.elements.base import ElementList
from registermap.core.elements.base._parameter import Parameter

from ....core._observable import Observable
from ....core.observer import SizeChangeObserver

_T = typing.TypeVar("_T", bound="RegistersParameter")
_U = typing.TypeVar("_U", bound="RegistersParameter.FirstRegister")


class RegistersParameter(Parameter):
    __parameter_name = "registers"

    class FirstRegister:
        def __init__(
            self: _U, end_address: typing.Optional[int] = None
        ) -> None:
            self.address_change_notifier = Observable()
            self.size_change_notifier = Observable()

            self.__end_address = end_address

        @property
        def end_address(self: _U) -> typing.Optional[int]:
            return self.__end_address

        @end_address.setter
        def end_address(self: _U, value: typing.Optional[int]) -> None:
            self.__end_address = value
            # Notify observers that their address might need to change.
            self.address_change_notifier.notify_observers()

    def __init__(self: _T, owner: typing.Any) -> None:
        super().__init__(
            self.__parameter_name,
            ElementList(self, observe_last_address=True),
        )

        self.__owner = owner

        self.first_element: typing.Optional[
            "RegistersParameter.FirstRegister"
        ] = None
        self.size_observer = SizeChangeObserver(self.__owner)

        self.__create_first_register_previous()

    def __create_first_register_previous(self: _T) -> None:
        if self.__owner.base_address is None:
            # Have to deal with None addresses as a special case
            this_end_address = None
        else:
            this_end_address = self.__owner.base_address - 1

        self.first_element = RegistersParameter.FirstRegister(
            end_address=this_end_address
        )
