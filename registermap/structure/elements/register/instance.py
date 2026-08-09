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

from registermap.core.elements.base import (
    AddressObservableInterface,
    IdentityElement,
)

from ....core._observable import Observable
from ....core.memory import AddressableMemoryElement
from ....core.observer import AddressChangeObserver, SizeChangeObserver
from ....export.io import yaml
from ....export.io.yaml.parameters.encode import parameter
from .interface import RegisterInterface
from .register import Register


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
        self, memorySpace, parent=None, register=None, set_collection=None
    ):
        super().__init__()

        self.address_change_notifier = Observable()

        self.__addressObserver = AddressChangeObserver(self)
        self.__memory = memorySpace
        self.__size_observer = SizeChangeObserver(self)
        if register is None:
            # parent is still optional.
            assert set_collection is not None

            self.__register = Register(
                memorySpace, set_collection, parent=parent
            )
        else:
            self.__register = register
        self.__register.size_change_notifier.add_observer(self.__size_observer)
        self.__element = AddressableMemoryElement(
            memorySpace, size_object=self.__register.size
        )
        self.__previousRegister = None

        self.__registerConstraintNotifiers()

    def __registerConstraintNotifiers(self):
        self.__register.memory.address_change_notifier.add_observer(
            self.__addressObserver
        )

        # RegisterInstance only cares about address constraints. Size
        # constraints are managed by the Register object.
        self.__register["constraints"].address_change_notifier.add_observer(
            self.__addressObserver
        )

    def review_address_change(self):
        newStartAddress = self.__calculateStartAddress()
        if newStartAddress != self.__element.start_address:
            self.__element.start_address = newStartAddress
            self.address_change_notifier.notify_observers()

    def __calculateStartAddress(self):
        if (self.__previousRegister is not None) and (
            self.__previousRegister.end_address is not None
        ):
            # Page register impact is calculate before application of
            # constraints. This means that constraints could still affect the
            # address. eg. if address alignment modified the affect of page
            # register on the address.
            proposedAddress = self.__previousRegister.end_address + 1
            initialAddress = (
                self.__register.memory.calculate_page_register_impact(
                    proposedAddress
                )
            )
        else:
            initialAddress = None

        newAddress = self.__register["constraints"].apply_address_constraints(
            initialAddress
        )

        return newAddress

    def review_size_change(self):
        pass

    @property
    def start_address(self):
        """
        The first memory unit (the smallest numerical address value) used by the
        register.
        """
        return self.__element.start_address

    @property
    def end_address(self):
        """
        The last memory unit (the largest numerical address value) used by the
        register.
        """
        return self.__element.end_address

    @property
    def memory(self):
        """
        The memory space defining the register map memory.
        """
        return self.__register.memory

    @property
    def moduleOffset(self):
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
    def offset(self):
        """
        Offset address relative to the memory space base address.
        """
        return self.__element.offset

    @property
    def bit_map(self):
        return self.__register.bit_map

    @property
    def canonical_id(self):
        return self.__register.canonical_id

    @property
    def previous_element(self):
        """
        The previous register from which to derive the address of the current
        register.
        """
        return self.__previousRegister

    @previous_element.setter
    def previous_element(self, previousRegister):
        """
        When a Register is added to a Module it is added to the modules
        ElementList. ElementList uses this property to link this Register with
        the previous Register in the list. This property is where the address
        and size notification relationships between adjacent registers are
        assigned.

        :param previousRegister:
        """
        self.__previousRegister = previousRegister
        self.__previousRegister.size_change_notifier.add_observer(
            self.__addressObserver
        )
        self.__previousRegister.address_change_notifier.add_observer(
            self.__addressObserver
        )

        # An address or size change in the previous register can affect the
        # address of the current register, but the previous register should have
        # no effect on the size of the current register which is determined by
        # constraints and bit fields.
        self.review_address_change()

    @property
    def size_bits(self):
        return self.__register.size_bits

    @property
    def size_memory_units(self):
        return self.__register.size_memory_units

    @property
    def size_change_notifier(self):
        return self.__register.size_change_notifier

    def addField(
        self, name, registerBitInterval, fieldBitInterval=None, isGlobal=False
    ):
        newRegister = self.__register.addField(
            name,
            registerBitInterval,
            fieldBitInterval=fieldBitInterval,
            isGlobal=isGlobal,
        )
        return newRegister

    def __getitem__(self, item):
        return self.__register[item]

    def __setitem__(self, key, value):
        self.__register[key] = value

    @classmethod
    def from_yaml_data(
        cls, yamlData, memorySpace, set_collection, optional=False, parent=None
    ):
        thisRegister = Register.from_yaml_data(
            yamlData,
            memorySpace,
            set_collection,
            optional=optional,
            parent=parent,
        )
        thisObject = cls(
            memorySpace,
            parent=parent,
            register=thisRegister,
            set_collection=set_collection,
        )
        set_collection.register_set.add(thisObject)

        return thisObject

    def to_yaml_data(self):
        registerYaml = self.__register.to_yaml_data()

        registerYaml["register"].update(
            parameter("_address", self.start_address)
        )

        return registerYaml
