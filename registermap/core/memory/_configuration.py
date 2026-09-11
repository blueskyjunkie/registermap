#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

"""Define register map memory space parameters.

These parameters typically relate to physical properties of underlying hardware.
"""

import logging
import math
import typing

from ...exceptions import ConfigurationError
from ...export.io import yaml
from .._core import AddressObservedElement, SizeObservedElement

# WARNING: Explicit import of private module here to avoid circular import.
from ..io_model._memory import MemoryConfiguration as MemoryConfigurationBase
from ._annotations import (
    AddressIndex,
    BitSize,
    MemorySize,
    OptionalAddressIndex,
    OptionalBitSize,
    OptionalMemorySize,
)

log = logging.getLogger(__name__)

_T = typing.TypeVar("_T", bound="MemoryConfiguration")


class MemoryConfiguration(
    AddressObservedElement, SizeObservedElement, yaml.Export, yaml.Import
):
    """Define memory configuration parameters."""

    __key_name = "memory_space"

    __base: MemoryConfigurationBase
    __maximum_memory_address: OptionalAddressIndex

    def __init__(self: _T) -> None:
        """Construct ``MemoryConfiguration`` object."""
        super().__init__()

        self.__base = MemoryConfigurationBase()
        self.__maximum_memory_address = (
            pow(2, self.__base.address_bits)
            if self.__base.address_bits
            else None
        )

    @property
    def address_bits(self: _T) -> OptionalBitSize:
        """The maximum number of bits for register map addresses.

        Unlimited if set to None.

        Returns:
            The maximum number of bits for register map addresses.
        """
        return self.__base.address_bits

    @address_bits.setter
    def address_bits(self: _T, value: OptionalBitSize) -> None:
        """Set the maximum number of bits for register map addresses.

        Args:
            value:  The maximum number of bits for register map addresses. Use
                    ``None`` for unlimited address bits.
        """
        if (not isinstance(value, int)) or (value < 1):
            raise ConfigurationError(
                "Memory address bits must be specified as positive non-zero "
                "integer"
            )

        maximum_memory_address = pow(2, value)
        if maximum_memory_address < self.__base.base_address:
            raise ConfigurationError(
                "Addressable memory must be greater than the base address, "
                + hex(maximum_memory_address)
                + " < "
                + hex(self.__base.base_address)
            )

        self.__base.address_bits = value
        self.__maximum_memory_address = maximum_memory_address

        if self.__base.page_size_memory_units is not None:
            self.address_change_notifier.notify_observers(
                arguments="address_bits"
            )

    @property
    def data(self: _T) -> MemoryConfigurationBase:
        """The pydantic io_model backing this memory configuration (specs/
        system/004-io-model-migration/ RM1). Read-only to ensure all
        mutations pass through the property setters' validation logic
        and observer notifications.
        """
        return self.__base

    @property
    def base_address(self: _T) -> AddressIndex:
        """The address of offset zero in the register map.

         The first address location.

        Returns:
            Configured address.
        """
        return self.__base.base_address

    @base_address.setter
    def base_address(self: _T, value: AddressIndex) -> None:
        if (not isinstance(value, int)) or (value < 0):
            raise ConfigurationError(
                "Base address must be specified as non-negative integer"
            )

        if self.__maximum_memory_address and (
            value > self.__maximum_memory_address
        ):
            raise ConfigurationError(
                "Base address must be less than maximum addressable memory, "
                + hex(value)
                + " < "
                + hex(self.__maximum_memory_address)
            )

        self.__base.base_address = value

        self.address_change_notifier.notify_observers(arguments="base_address")

    @property
    def maximum_memory_address(self: _T) -> OptionalAddressIndex:
        return self.__maximum_memory_address

    @property
    def memory_unit_bits(self: _T) -> BitSize:
        """
        :return: The maximum number of bits for a register map location.
        :default: 8
        """
        return self.__base.memory_unit_bits

    @memory_unit_bits.setter
    def memory_unit_bits(self: _T, value: BitSize) -> None:
        if (not isinstance(value, int)) or (value < 1):
            raise ConfigurationError(
                "Memory unit bits must be specified as positive non-zero "
                "integer"
            )

        self.__base.memory_unit_bits = value

        if self.__base.page_size_memory_units is not None:
            self.address_change_notifier.notify_observers(
                arguments="memory_unit_bits"
            )

    @property
    def page_size_memory_units(self: _T) -> OptionalMemorySize:
        """Report the page size in number of memory units.

        If page size is None then paging is disabled.

        If paging is enabled, then the last N bits of the page are reserved for
        page addressing, where N is equal to the number of memory units
        required to span the address bits.

        Returns:
            The maximum number of memory units in a page, if enabled. None
            otherwise.
        """
        return self.__base.page_size_memory_units

    @page_size_memory_units.setter
    def page_size_memory_units(
        self: _T, new_page_size: OptionalMemorySize
    ) -> None:
        """Set the page size in number of memory units.

        Set page size to None to disable paging.

        Args:
            new_page_size: Page size to set.
        """
        if (new_page_size is not None) and (not isinstance(new_page_size, int)):
            raise ConfigurationError("Page size must be specified as integer")
        elif new_page_size is None:
            self.__base.page_size_memory_units = None
        else:
            # new_page_size must be not None and a MemorySize instance.
            page_register_reserved_units = (
                self.__calculate_number_page_registers()
            )
            if not page_register_reserved_units:
                raise ConfigurationError(
                    "Must specify address size before page size"
                )
            if (
                page_register_reserved_units
                and (new_page_size - page_register_reserved_units) < 0
            ):
                raise ConfigurationError(
                    "Bad page size, " + repr(new_page_size)
                )

            self.__base.page_size_memory_units = new_page_size

        self.address_change_notifier.notify_observers(
            arguments="page_size_memory_units"
        )

    def __calculate_number_page_registers(self: _T) -> OptionalMemorySize:
        page_register_reserved_units = (
            MemorySize(
                math.ceil(
                    float(self.__base.address_bits)
                    / self.__base.memory_unit_bits
                )
            )
            if self.__base.address_bits
            else None
        )
        return page_register_reserved_units

    def __calculate_page_register_offsets(self: _T) -> typing.List[MemorySize]:
        page_register_offsets: typing.List[MemorySize] = []
        if self.__base.page_size_memory_units is not None:
            number_page_registers = self.__calculate_number_page_registers()
            # `page_size_memory_units` can only be set (above, in its
            # setter) once this is confirmed non-None.
            assert number_page_registers is not None
            for offset in range(number_page_registers, 0, -1):
                page_register_offsets.append(
                    typing.cast(
                        MemorySize,
                        (self.__base.page_size_memory_units - offset),
                    )
                )
        else:
            log.warning(
                "Page size not specified so unable to calculate page register "
                "offsets."
            )
        return page_register_offsets

    def calculate_page_register_impact(
        self: _T, proposed_address: AddressIndex
    ) -> AddressIndex:
        """Calculate how page registers will impact the specified address.

        A proposed address that is inside a page register will be adjusted to
        the first address of the next page.

        Args:
            proposed_address: Address to be evaluated.

        Returns:
            Proposed address with page register impact applied.
        """
        if self.__base.page_size_memory_units is not None:
            if self.is_page_register(proposed_address):
                # Propose the first address of the next page.
                page_base = self.page_base_address(proposed_address)
                # Guaranteed non-None since page_size_memory_units is set.
                assert page_base is not None
                proposed_address = AddressIndex(
                    page_base + self.__base.page_size_memory_units
                )

        return proposed_address

    def is_page_register(self: _T, address: AddressIndex) -> bool:
        """Determine if specified address is a page register.

        Always returns false if page size is not specified.

        Args:
            address: Address to be evaluated.

        Returns:
            True if address is a page register.
        """
        result = False
        if self.__base.page_size_memory_units is not None:
            page_register_offsets = self.__calculate_page_register_offsets()

            if (
                address % self.__base.page_size_memory_units
            ) in page_register_offsets:
                result = True

        return result

    def page_base_address(
        self: _T, address: AddressIndex
    ) -> OptionalAddressIndex:
        """Determine base address of page for specified address.

        Args:
            address: Address to derive page base address for.

        Returns:
            Page base address, or None if page size is not specified.
        """
        this_page_base_address: OptionalAddressIndex = None
        if self.__base.page_size_memory_units is not None:
            this_page_base_address = typing.cast(
                OptionalAddressIndex,
                math.floor(float(address) / self.__base.page_size_memory_units)
                * self.__base.page_size_memory_units,
            )
        return this_page_base_address

    @classmethod
    def _wrap(cls: typing.Type[_T], model: MemoryConfigurationBase) -> _T:
        """Wrap an already-validated io_model.MemoryConfiguration by
        identity.

        The resulting instance's `.data` property will be the exact object
        passed in. The cached `__maximum_memory_address` is recomputed from
        the model's `address_bits` to avoid stale defaults.

        Args:
            model: The MemoryConfigurationBase instance to wrap.

        Returns:
            A MemoryConfiguration instance wrapping the model.
        """
        instance = cls()
        instance.__base = model
        instance.__maximum_memory_address = (
            pow(2, model.address_bits) if model.address_bits else None
        )
        return instance

    @classmethod
    def from_yaml_data(cls: typing.Type[_T], yaml_data: dict) -> _T:
        # TODO: Eventually transition fully to pydantic parsing and the
        #       from_yaml_data and to_yaml_data methods will be obsolete.
        model = MemoryConfigurationBase.model_validate(
            yaml_data[cls.__key_name]
        )
        return cls._wrap(model)

    def to_yaml_data(self: _T) -> dict:
        # TODO: Eventually transition fully to pydantic parsing and the
        #       from_yaml_data and to_yaml_data methods will be obsolete.
        yaml_data = {self.__key_name: self.__base.model_dump(by_alias=True)}

        return yaml_data
