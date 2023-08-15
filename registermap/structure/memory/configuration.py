# Copyright 2016 Russell Smiley
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

"""Define register map memory space parameters. 

These parameters typically relate to physical properties of underlying hardware.
"""

import math
import typing

from ...core.io_model import MemoryConfiguration as MemoryConfigurationBase
from ...core.memory import AddressIndex, OptionalAddressIndex
from ...core.observable import Observable
from ...exceptions import ConfigurationError, ParseError
from ...export.io import yaml
from ...export.io.yaml.parameters import parse as ryp

T = typing.TypeVar("T", bound="MemoryConfiguration")


class MemoryConfiguration(yaml.Export, yaml.Import):
    __key_name = "memory_space"

    def __init__(self: T) -> None:
        super().__init__()

        self.addressChangeNotifier = Observable()
        self.sizeChangeNotifier = Observable()

        self.__base = MemoryConfigurationBase()

        self.__maximum_memory_address = pow(2, self.__base.address_bits)

    @property
    def address_bits(self: T):
        """
        :return: The maximum number of bits for register map addresses.
        :default: 32
        """
        return self.__base.address_bits

    @address_bits.setter
    def address_bits(self: T, value):
        if (not isinstance(value, int)) or (value < 1):
            raise ConfigurationError(
                "Memory address bits must be specified as positive non-zero integer"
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
            self.addressChangeNotifier.notifyObservers(arguments="address_bits")

    @property
    def base_address(self: T):
        """
        :return: The address of offset zero in the register map; the first address location.
        :default: 0x0
        """
        return self.__base.base_address

    @base_address.setter
    def base_address(self: T, value):
        if (not isinstance(value, int)) or (value < 0):
            raise ConfigurationError(
                "Base address must be specified as non-negative integer"
            )

        if value > self.__maximum_memory_address:
            raise ConfigurationError(
                "Base address must be less than maximum addressable memory, "
                + hex(value)
                + " < "
                + hex(self.__maximum_memory_address)
            )

        self.__base.base_address = value

        self.addressChangeNotifier.notifyObservers(arguments="base_address")

    @property
    def maximum_memory_address(self: T):
        return self.__maximum_memory_address

    @property
    def memory_unit_bits(self: T):
        """
        :return: The maximum number of bits for a register map location.
        :default: 8
        """
        return self.__base.memory_unit_bits

    @memory_unit_bits.setter
    def memory_unit_bits(self: T, value):
        if (not isinstance(value, int)) or (value < 1):
            raise ConfigurationError(
                "Memory unit bits must be specified as positive non-zero integer"
            )

        self.__base.memory_unit_bits = value

        if self.__base.page_size_memory_units is not None:
            self.addressChangeNotifier.notifyObservers(
                arguments="memory_unit_bits"
            )

    @property
    def page_size_memory_units(self: T):
        """
        By default, paging is disabled and page size is None.

        If paging is enabled, then the last N bits of the page are reserved for page addressing, where N is equal to
        memoryAddressBits.

        :return: The maximum number of memory units in a page.
        :default: None
        """
        return self.__base.page_size_memory_units

    @page_size_memory_units.setter
    def page_size_memory_units(self: T, new_page_size):
        if (new_page_size is not None) and (not isinstance(new_page_size, int)):
            raise ConfigurationError("Page size must be specified as integer")
        elif new_page_size is None:
            self.__base.page_size_memory_units = None
        else:
            # Must be an integer
            page_register_reserved_units = (
                self.__calculate_number_page_registers()
            )
            if (new_page_size - page_register_reserved_units) < 0:
                raise ConfigurationError(
                    "Bad page size, " + repr(new_page_size)
                )

            self.__base.page_size_memory_units = new_page_size

        self.addressChangeNotifier.notifyObservers(
            arguments="page_size_memory_units"
        )

    def __calculate_number_page_registers(self: T):
        page_register_reserved_units = math.ceil(
            float(self.__base.address_bits) / self.__base.memory_unit_bits
        )
        return page_register_reserved_units

    def __calculate_page_register_offsets(self: T):
        page_register_offsets = None
        if self.__base.page_size_memory_units is not None:
            number_page_registers = self.__calculate_number_page_registers()
            page_register_offsets = list()
            for offset in range(number_page_registers, 0, -1):
                page_register_offsets.append(
                    self.__base.page_size_memory_units - offset
                )
        return page_register_offsets

    def calculate_page_register_impact(self: T, proposed_address):
        if self.__base.page_size_memory_units is not None:
            if self.is_page_register(proposed_address):
                # Propose the first address of the next page.
                proposed_address = (
                    self.page_base_address(proposed_address)
                    + self.__base.page_size_memory_units
                )

        return proposed_address

    def is_page_register(self: T, address):
        """
        Determine if specified address is a page register.

        Always returns False if page size is not specified.

        :param address: Address to be evaluated
        :return: True if address is a page register.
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
        self: T, address: AddressIndex
    ) -> OptionalAddressIndex:
        """
        Determine base address of page for specified address.

        :param address:
        :return: Page base address, or None if page size is not specified.
        """
        this_page_base_address: OptionalAddressIndex = None
        if self.__base.page_size_memory_units is not None:
            this_page_base_address = (
                math.floor(float(address) / self.__base.page_size_memory_units)
                * self.__base.page_size_memory_units
            )
        return this_page_base_address

    @classmethod
    def from_yamlData(cls: typing.Type[T], yaml_data) -> T:
        memory_space = cls()
        good_result = memory_space.__decode_memory_space(yaml_data)

        if not good_result:
            raise ParseError(
                "Processing memory space data failed. Check log for details. "
                + repr(yaml_data)
            )

        return memory_space

    def __decode_memory_space(self: T, yaml_data):
        def record_base_address(value):
            nonlocal self
            self.__base.base_address = value

        def record_address_bits(value):
            nonlocal self
            self.__base.address_bits = value

        def record_memory_unit_bits(value):
            nonlocal self
            self.__base.memory_unit_bits = value

        def record_page_size_memory_units(value):
            nonlocal self
            self.__base.page_size_memory_units = value

        def get_parameters(this_data):
            this_good_result = ryp.integerParameter(
                this_data, "base_address", record_base_address, optional=True
            )
            this_good_result &= ryp.integerParameter(
                this_data, "address_bits", record_address_bits, optional=True
            )
            this_good_result &= ryp.integerParameter(
                this_data,
                "memory_unit_bits",
                record_memory_unit_bits,
                optional=True,
            )
            this_good_result &= ryp.integerParameter(
                this_data,
                "page_size_memory_units",
                record_page_size_memory_units,
                optional=True,
                noneValid=True,
            )

            return this_good_result

        return ryp.complexParameter(yaml_data, self.__key_name, get_parameters)

    def to_yamlData(self: T) -> dict:
        yaml_data = {self.__key_name: self.__base.model_dump()}

        return yaml_data
