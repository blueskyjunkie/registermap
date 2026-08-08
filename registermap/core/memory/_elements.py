#  Copyright (c) 2017 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import typing

from ...exceptions import ConfigurationError
from ..observable import Observable
from ..observer import SizeChangeObserver
from ._annotations import (
    AddressIndex,
    BitSize,
    MemorySize,
    OptionalAddressIndex,
    OptionalBitSize,
    OptionalMemorySize,
)
from ._configuration import MemoryConfiguration
from ._interface import AddressableElementInterface

_T = typing.TypeVar("_T", bound="BitsMemoryElement")


class BitsMemoryElement(Observable):
    """A "collection of bits" memory element.

    The `BitsMemoryElement` is `Observable` so that the user can receive
    notification of a size change if needed.
    """

    def __init__(self: _T, size_bits: OptionalBitSize = None) -> None:
        """Construct ``BitsMemoryElement`` object.

        Args:
            size_bits: The number of bits spanned by the element.
        """
        super().__init__()

        self.__size_observer = SizeChangeObserver(self)

        self.__size_bits = size_bits

    @property
    def size_bits(self: _T) -> OptionalBitSize:
        """
        Number of bits spanned by the element.
        """
        return self.__size_bits

    @size_bits.setter
    def size_bits(self: _T, value: OptionalBitSize) -> None:
        self.__size_bits = value
        self.notify_observers()

    def __setattr__(self: _T, key: str, value: typing.Any) -> None:
        """Create a "set only" property for ``size_bits_no_notify``.

        Args:
            key: Attribute name.
            value: Value to assign.
        """
        if key == "size_bits_no_notify":
            # assign the bits and don't notify
            self.__size_bits = value
        else:
            super().__setattr__(key, value)


_U = typing.TypeVar("_U", bound="MemoryUnitMemoryElement")


class MemoryUnitMemoryElement(BitsMemoryElement):
    def __init__(
        self: _U,
        memory_unit_bits: BitSize,
        size_memory_units: OptionalMemorySize = None,
    ) -> None:
        size_bits: OptionalBitSize = None
        if size_memory_units is not None:
            size_bits = BitSize(size_memory_units * memory_unit_bits)

        super().__init__(size_bits=size_bits)

        self.__memory_unit_bits = memory_unit_bits

    # mypy doesn't follow the "reuse the parent property via
    # @Parent.prop.setter" idiom below (setter/fset both look undefined on
    # it), even though it's valid at runtime.
    @BitsMemoryElement.size_bits.setter  # type: ignore[attr-defined]
    def size_bits(self: _U, value: OptionalBitSize) -> None:
        """Overload the BitMemoryElement size_bits property setter.

        Checks that the assigned bits are an integer multiple of the memory
        unit bits.

        Args:
            value: The number of bits spanned by the element.
        """
        assert value is not None

        if (value % self.__memory_unit_bits) != 0:
            raise RuntimeError(
                "Cannot assign bits a non integer multiple of memory units, "
                "{0}".format(value)
            )

        BitsMemoryElement.size_bits.fset(self, value)  # type: ignore[attr-defined]

    @property
    def size_memory_units(self: _U) -> OptionalMemorySize:
        """
        Number of memory units spanned by the element.
        """
        value: OptionalMemorySize
        if self.size_bits is not None:
            assert (self.size_bits % self.__memory_unit_bits) == 0

            value = MemorySize(int(self.size_bits / self.__memory_unit_bits))
        else:
            value = self.size_bits

        return value

    @size_memory_units.setter
    def size_memory_units(self: _U, value: MemorySize) -> None:
        self.size_bits = BitSize(value * self.__memory_unit_bits)

    def __setattr__(self: _U, key: str, value: typing.Any) -> None:
        if key == "size_memory_units_no_notify":
            pass

        super().__setattr__(key, value)


_V = typing.TypeVar("_V", bound="AddressableMemoryElement")


class AddressableMemoryElement(AddressableElementInterface):
    """Basic address properties of a memory element.

    The assumption is that an addressable memory element prefers to express
    size in terms of memory units rather than bits.

    For the purpose of enabling the separation of instances from the element
    object (say, `Register` and `RegisterInstance`) the MemoryElement to use
    for size related calculations can be supplied in the constructor.

    `AddressableMemoryElement` composites `MemoryElement` so that memory
    element instances such as `RegisterInstance` can refer to an independent
    object for size.
    """

    __DEFAULT_SIZE_MEMORY_UNITS: MemorySize = MemorySize(1)

    __size: BitsMemoryElement
    __size_observer: SizeChangeObserver
    __start_address: OptionalAddressIndex
    __end_address: OptionalAddressIndex

    def __init__(
        self: _V,
        memory_configuration: MemoryConfiguration,
        start_address: OptionalAddressIndex = None,
        end_address: OptionalAddressIndex = None,
        size_memory_units: OptionalMemorySize = None,
        size_object: typing.Optional[BitsMemoryElement] = None,
    ) -> None:
        """Construct ``AddressableMemoryElement`` object.

        Args:
            memory_configuration:
            start_address:
            end_address:
            size_memory_units:
            size_object:
        """
        super().__init__()

        self.memory_configuration = memory_configuration

        if (end_address is not None) and (size_memory_units is not None):
            raise ConfigurationError(
                "Cannot specify both end_address and size_memory_units, {0}, "
                "{1}".format(end_address, size_memory_units)
            )

        self.__size_observer = SizeChangeObserver(self)

        if size_object is not None:
            self.__size = size_object
        elif size_memory_units is not None:
            size_bits = self.__calculate_size_bits(size_memory_units)
            self.__size = BitsMemoryElement(size_bits)
        else:
            size_bits = self.__calculate_size_bits(
                self.__DEFAULT_SIZE_MEMORY_UNITS
            )
            self.__size = BitsMemoryElement(size_bits)

        self.__size.add_observer(self.__size_observer)

        self.__start_address = start_address
        if start_address is None:
            self.__end_address = None
        else:
            assert start_address is not None

            # Assume the start address is numerical
            # If a size_object is specified, assume that it's size is valid.
            if end_address is not None:
                self.__evaluate_size_from_end_address_change(end_address)
            elif size_memory_units is not None:
                self.__evaluate_end_address_from_size_change(size_memory_units)
            elif size_object is None:
                self.__end_address = self.__start_address

    def __evaluate_end_address_from_size_change(
        self: _V, new_size_memory_units: OptionalMemorySize
    ) -> None:
        """Adjust end address assuming the start address is constant.

        Args:
            new_size_memory_units:
        """
        if new_size_memory_units is None:
            self.__end_address = None
        elif self.__start_address is not None:
            self.__end_address = AddressIndex(
                self.__start_address + new_size_memory_units - 1
            )

        self.__update_size_bits(new_size_memory_units)

    def __update_size_bits(
        self: _V, new_size_memory_units: OptionalMemorySize
    ) -> None:
        if new_size_memory_units is not None:
            self.__size.size_bits_no_notify = (
                new_size_memory_units
                * self.memory_configuration.memory_unit_bits
            )
        else:
            self.__size.size_bits_no_notify = None

    def __evaluate_end_address_from_start_address_change(
        self: _V, new_address: OptionalAddressIndex
    ) -> None:
        """Adjust end address assuming the size is constant.

        Args:
            new_address:

        """
        if new_address is None:
            self.__end_address = None
        else:
            current_size_memory_units = self.size_memory_units
            if current_size_memory_units is not None:
                self.__end_address = AddressIndex(
                    new_address + current_size_memory_units - 1
                )

        self.__start_address = new_address

    def __evaluate_start_address_from_size_change(
        self: _V, new_size_memory_units: OptionalMemorySize
    ) -> None:
        """Adjust start address assuming the end address is constant.

        Args:
            new_size_memory_units: Memory size to evaluate.
        """
        if new_size_memory_units is None:
            self.__start_address = None
        elif self.__end_address is not None:
            self.__start_address = AddressIndex(
                self.__end_address - new_size_memory_units + 1
            )

        self.__update_size_bits(new_size_memory_units)

    def __evaluate_start_address_from_end_address_change(
        self: _V, new_address: OptionalAddressIndex
    ) -> None:
        """Adjust start address assuming the size is constant.

        Args:
            new_address: Address to evaluate.
        """
        if new_address is None:
            self.__end_address = None
        else:
            current_size_memory_units = self.size_memory_units
            if current_size_memory_units is not None:
                self.__start_address = AddressIndex(
                    new_address - current_size_memory_units + 1
                )

        self.__end_address = new_address

    def __evaluate_size_from_start_address_change(
        self: _V, new_address: OptionalAddressIndex
    ) -> None:
        """Adjust size assuming the end address is constant.

        Args:
            new_address: Address to evaluate.
        """
        if new_address is None:
            self.__start_address = None
        elif self.__end_address is not None:
            self.__update_size_bits(
                MemorySize(self.__end_address - new_address + 1)
            )

        self.__start_address = new_address

    def __evaluate_size_from_end_address_change(
        self: _V, new_address: OptionalAddressIndex
    ) -> None:
        """Adjust size assuming the start address is constant.

        Args:
            new_address: Address to evaluate.
        """
        if new_address is None:
            self.__start_address = None
        elif self.__start_address is not None:
            self.__update_size_bits(
                MemorySize(new_address - self.__start_address + 1)
            )

        self.__end_address = new_address

    @property
    def offset(self: _V) -> OptionalAddressIndex:
        """Address offset relative to the memory space base address."""
        if self.__start_address is None:
            offset = None
        else:
            offset = typing.cast(
                AddressIndex,
                self.__start_address - self.memory_configuration.base_address,
            )

        return offset

    def __calculate_size_bits(
        self: _V, size_memory_units: OptionalMemorySize
    ) -> OptionalBitSize:
        size_bits = None
        if size_memory_units is not None:
            size_bits = BitSize(
                size_memory_units * self.memory_configuration.memory_unit_bits
            )

        return size_bits

    @property
    def size_memory_units(self: _V) -> OptionalMemorySize:
        if self.__size.size_bits is None:
            value = None
        else:
            assert isinstance(self.__size.size_bits, int)
            assert (
                self.__size.size_bits
                % self.memory_configuration.memory_unit_bits
            ) == 0

            value = MemorySize(
                int(
                    self.__size.size_bits
                    / self.memory_configuration.memory_unit_bits
                )
            )

        return value

    @size_memory_units.setter
    def size_memory_units(self: _V, value: OptionalMemorySize) -> None:
        # Assume the start address is fixed and adjust the end address.
        self.__evaluate_end_address_from_size_change(value)

    @property
    def start_address(self: _V) -> OptionalAddressIndex:
        """The start address of the element.

        Corresponds to the lowest numerical value of the addresses spanned by
        the element.
        """
        return self.__start_address

    @start_address.setter
    def start_address(self: _V, value: OptionalAddressIndex) -> None:
        """Set the start address of the element."""
        # Assume the size is fixed and adjust the end address.
        self.__evaluate_end_address_from_start_address_change(value)

    @property
    def end_address(self: _V) -> OptionalAddressIndex:
        """The end address of the element.

        Corresponds to the highest numerical value of the addresses spanned by
        the element.
        """
        return self.__end_address

    @end_address.setter
    def end_address(self: _V, value: OptionalAddressIndex) -> None:
        if self.__start_address is None:
            raise ConfigurationError(
                "Must define start address before attempting to define end "
                "address"
            )
        else:
            # Assume the start address is fixed and adjust the size.
            self.__evaluate_size_from_end_address_change(value)

    def review_size_change(self: _V) -> None:
        if self.__size.size_bits is not None:
            assert (
                self.__size.size_bits
                % self.memory_configuration.memory_unit_bits
            ) == 0

        self.__evaluate_end_address_from_size_change(self.size_memory_units)
