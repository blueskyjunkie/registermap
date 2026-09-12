#
# Copyright 2018 Russell Smiley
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

from registermap.core.elements.base import (
    AddressObservableInterface,
    IdentityElement,
)

from ....core._observable import Observable
from ....core.io_model import RegisterData, StructuredName
from ....core.memory import AddressableMemoryElement
from ....core.observer import AddressChangeObserver, SizeChangeObserver
from ....export.io import yaml
from ....export.io.yaml.parameters.encode import parameter
from ._interface import RegisterInterface
from ._register import Register

_T = typing.TypeVar("_T", bound="RegisterInstance")


class RegisterInstance(
    IdentityElement,
    RegisterInterface,
    AddressObservableInterface,
    yaml.Export,
    yaml.Import,
):
    """
    An instantiation of a register, which means assigning an address.

    Multiple RegisterInstance objects may refer to the same Register object.
    """

    def __init__(
        self: _T,
        memory_space: typing.Any,
        parent: typing.Optional[typing.Any] = None,
        register: typing.Optional[Register] = None,
        set_collection: typing.Optional[typing.Any] = None,
    ) -> None:
        super().__init__()

        self.address_change_notifier = Observable()

        self.__address_observer = AddressChangeObserver(self)
        self.__memory = memory_space
        self.__size_observer = SizeChangeObserver(self)
        if register is None:
            # parent is still optional.
            assert set_collection is not None

            self.__register = Register(
                memory_space, set_collection, parent=parent
            )
        else:
            self.__register = register
        self.__register.size_change_notifier.add_observer(self.__size_observer)
        self.__element = AddressableMemoryElement(
            memory_space, size_object=self.__register.size
        )
        self.__previous_register: typing.Optional[typing.Any] = None

        self.__register_constraint_notifiers()

    def __register_constraint_notifiers(self: _T) -> None:
        self.__register.memory.address_change_notifier.add_observer(
            self.__address_observer
        )

        # RegisterInstance only cares about address constraints. Size
        # constraints are managed by the Register object.
        self.__register["constraints"].address_change_notifier.add_observer(
            self.__address_observer
        )

    def review_address_change(self: _T) -> None:
        new_start_address = self.__calculate_start_address()
        if new_start_address != self.__element.start_address:
            self.__element.start_address = new_start_address
            self.address_change_notifier.notify_observers()

    def __calculate_start_address(self: _T) -> typing.Any:
        if (self.__previous_register is not None) and (
            self.__previous_register.end_address is not None
        ):
            # Page register impact is calculate before application of
            # constraints. This means that constraints could still affect the
            # address. eg. if address alignment modified the affect of page
            # register on the address.
            proposed_address = self.__previous_register.end_address + 1
            initial_address = (
                self.__register.memory.calculate_page_register_impact(
                    proposed_address
                )
            )
        else:
            initial_address = None

        new_address = self.__register["constraints"].apply_address_constraints(
            initial_address
        )

        return new_address

    def review_size_change(self: _T) -> None:
        pass

    @property
    def start_address(self: _T) -> typing.Any:
        """
        The first memory unit (the smallest numerical address value) used by the
        register.
        """
        return self.__element.start_address

    @property
    def end_address(self: _T) -> typing.Any:
        """
        The last memory unit (the largest numerical address value) used by the
        register.
        """
        return self.__element.end_address

    @property
    def memory(self: _T) -> typing.Any:
        """
        The memory space defining the register map memory.
        """
        return self.__register.memory

    @property
    def module_offset(self: _T) -> typing.Optional[typing.Any]:
        """
        The offset of the register instance relative to its parent module.
        """
        if (self.__register.parent is not None) and (
            self.__element.start_address is not None
        ):
            value = (
                self.__element.start_address
                - self.__register.parent.base_address
            )
        else:
            value = None

        return value

    @property
    def offset(self: _T) -> typing.Any:
        """
        Offset address relative to the memory space base address.
        """
        return self.__element.offset

    @property
    def data(self: _T) -> RegisterData:
        """
        Forwards to the wrapped Register's own `data` -- the pydantic
        RegisterData backing (see specs/system/004-io-model-migration/),
        reachable without reaching into the private, wrapped Register
        directly. Read-only, for introspection/testing -- mutating the
        returned RegisterData directly would bypass the legacy write-through
        mirroring and silently desync it from the real register state.

        Delegates to Register.data, which guarantees freshness via the B7.5
        pattern (re-running mirror methods before each access), so the
        returned RegisterData always reflects the current state of the
        wrapped Register's fields and nested data structures.
        """
        return self.__register.data

    @property
    def bit_map(self: _T) -> typing.Any:
        return self.__register.bit_map

    @property
    def canonical_id(self: _T) -> str:
        return self.__register.canonical_id

    @property
    def structured_name(self: _T) -> typing.Optional[StructuredName]:
        """
        Delegates to the wrapped Register's structured_name -- multiple
        RegisterInstance objects may wrap the same Register (see this
        class's docstring), so structured_name identity belongs to the
        template, not each positional instance. No counter of its own.
        """
        return self.__register.structured_name

    def _assign_structured_name(self: _T, value: StructuredName) -> None:
        """
        Forwards to the wrapped Register's own assign-once method. Should
        only be called by the owning Module, right after construction --
        see Register._assign_structured_name for the same restriction this
        delegates to.
        """
        self.__register._assign_structured_name(value)

    @property
    def parent(self: _T) -> typing.Optional[typing.Any]:
        """
        Delegates to the wrapped Register's parent (the module that owns
        this register).
        """
        return self.__register.parent

    @property
    def previous_element(self: _T) -> typing.Optional[typing.Any]:
        """
        The previous register from which to derive the address of the current
        register.
        """
        return self.__previous_register

    @previous_element.setter
    def previous_element(self: _T, previous_register: typing.Any) -> None:
        """
        When a Register is added to a Module it is added to the modules
        ElementList. ElementList uses this property to link this Register with
        the previous Register in the list. This property is where the address
        and size notification relationships between adjacent registers are
        assigned.

        :param previous_register:
        """
        self.__previous_register = previous_register
        self.__previous_register.size_change_notifier.add_observer(
            self.__address_observer
        )
        self.__previous_register.address_change_notifier.add_observer(
            self.__address_observer
        )

        # An address or size change in the previous register can affect the
        # address of the current register, but the previous register should have
        # no effect on the size of the current register which is determined by
        # constraints and bit fields.
        self.review_address_change()

    @property
    def size_bits(self: _T) -> int:
        return self.__register.size_bits

    @property
    def size_memory_units(self: _T) -> int:  # type: ignore[override]
        return self.__register.size_memory_units

    @property
    def size_change_notifier(self: _T) -> typing.Any:
        return self.__register.size_change_notifier

    def add_field(
        self: _T,
        name: str,
        register_bit_interval: typing.Any,
        field_bit_interval: typing.Optional[typing.Any] = None,
        is_global: bool = False,
    ) -> typing.Any:
        new_register = self.__register.add_field(
            name,
            register_bit_interval,
            field_bit_interval=field_bit_interval,
            is_global=is_global,
        )
        return new_register

    def __getitem__(self: _T, item: str) -> typing.Any:
        return self.__register[item]

    def __setitem__(self: _T, key: str, value: typing.Any) -> None:
        self.__register[key] = value

    @classmethod
    def from_data(
        cls: typing.Type[_T],
        model: RegisterData,
        memory_space: typing.Any,
        set_collection: typing.Any,
        parent: typing.Optional[typing.Any] = None,
    ) -> _T:
        """Build RegisterInstance from an already-validated RegisterData.

        This is the typed-attribute-reading alternative to the legacy
        dict-based from_yaml_data path, used after io_model validation
        has already occurred. Mirrors from_yaml_data's shape one level up
        (Register.from_data instead of Register.from_yaml_data).
        (specs/system/004-io-model-migration/ RM5.4)
        """
        this_register = Register.from_data(
            model, memory_space, set_collection, parent=parent
        )
        this_object = cls(
            memory_space,
            parent=parent,
            register=this_register,
            set_collection=set_collection,
        )
        set_collection.register_set.add(this_object)

        return this_object

    @classmethod
    def from_yaml_data(  # type: ignore[override]
        cls: typing.Type[_T],
        yaml_data: dict,
        memory_space: typing.Any,
        set_collection: typing.Any,
        optional: bool = False,
        parent: typing.Optional[typing.Any] = None,
    ) -> _T:
        this_register = Register.from_yaml_data(
            yaml_data,
            memory_space,
            set_collection,
            optional=optional,
            parent=parent,
        )
        this_object = cls(
            memory_space,
            parent=parent,
            register=this_register,
            set_collection=set_collection,
        )
        set_collection.register_set.add(this_object)

        return this_object

    def to_yaml_data(self: _T) -> dict:
        register_yaml = self.__register.to_yaml_data()

        register_yaml["register"].update(
            parameter("_address", self.start_address)
        )

        return register_yaml
