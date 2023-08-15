# Copyright 2016 Russell Smiley
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

"""Define register map memory space parameters. 

These parameters typically relate to physical properties of underlying hardware.
"""

import math

from ...core.io_model import MemoryConfiguration as MemoryConfigurationBase
from ...core.observable import Observable
from ...exceptions import ConfigurationError, ParseError
from ...export.io import yaml
from ...export.io.yaml.parameters import encode as rye
from ...export.io.yaml.parameters import parse as ryp


class MemoryConfiguration(yaml.Export, yaml.Import):
    def __init__(self):
        super().__init__()

        self.addressChangeNotifier = Observable()
        self.sizeChangeNotifier = Observable()

        self.__base = MemoryConfigurationBase()

        self.__maximum_memory_address = pow(2, self.__base.address_bits)

    @property
    def address_bits(self):
        """
        :return: The maximum number of bits for register map addresses.
        :default: 32
        """
        return self.__base.address_bits

    @address_bits.setter
    def address_bits(self, value):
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

        if self.__base.page_size is not None:
            self.addressChangeNotifier.notifyObservers(arguments="address_bits")

    @property
    def base_address(self):
        """
        :return: The address of offset zero in the register map; the first address location.
        :default: 0x0
        """
        return self.__base.base_address

    @base_address.setter
    def base_address(self, value):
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
    def maximum_memory_address(self):
        return self.__maximum_memory_address

    @property
    def memory_unit_bits(self):
        """
        :return: The maximum number of bits for a register map location.
        :default: 8
        """
        return self.__base.memory_unit_bits

    @memory_unit_bits.setter
    def memory_unit_bits(self, value):
        if (not isinstance(value, int)) or (value < 1):
            raise ConfigurationError(
                "Memory unit bits must be specified as positive non-zero integer"
            )

        self.__base.memory_unit_bits = value

        if self.__base.page_size is not None:
            self.addressChangeNotifier.notifyObservers(
                arguments="memory_unit_bits"
            )

    @property
    def page_size(self):
        """
        By default, paging is disabled and page_size is None.

        If paging is enabled, then the last N bits of the page are reserved for page addressing, where N is equal to
        memoryAddressBits.

        :return: The maximum number of memory units in a page.
        :default: None
        """
        return self.__base.page_size

    @page_size.setter
    def page_size(self, new_page_size):
        if (new_page_size is not None) and (not isinstance(new_page_size, int)):
            raise ConfigurationError("Page size must be specified as integer")
        elif new_page_size is None:
            self.__base.page_size = None
        else:
            # Must be an integer
            page_register_reserved_units = (
                self.__calculate_number_page_registers()
            )
            if (new_page_size - page_register_reserved_units) < 0:
                raise ConfigurationError(
                    "Bad page size, " + repr(new_page_size)
                )

            self.__base.page_size = new_page_size

        self.addressChangeNotifier.notifyObservers(arguments="page_size")

    def __calculate_number_page_registers(self):
        page_register_reserved_units = math.ceil(
            float(self.__base.address_bits) / self.__base.memory_unit_bits
        )
        return page_register_reserved_units

    def __calculate_page_register_offsets(self):
        page_register_offsets = None
        if self.__base.page_size is not None:
            number_page_registers = self.__calculate_number_page_registers()
            page_register_offsets = list()
            for offset in range(number_page_registers, 0, -1):
                page_register_offsets.append(self.__base.page_size - offset)
        return page_register_offsets

    def calculate_page_register_impact(self, proposed_address):
        if self.__base.page_size is not None:
            if self.is_page_register(proposed_address):
                # Propose the first address of the next page.
                proposed_address = (
                    self.page_base_address(proposed_address)
                    + self.__base.page_size
                )

        return proposed_address

    def is_page_register(self, address):
        """
        Determine if specified address is a page register.

        Always returns False if page size is not specified.

        :param address: Address to be evaluated
        :return: True if address is a page register.
        """
        result = False
        if self.__base.page_size is not None:
            page_register_offsets = self.__calculate_page_register_offsets()

            if (address % self.__base.page_size) in page_register_offsets:
                result = True

        return result

    def page_base_address(self, address):
        """
        Determine base address of page for specified address.

        :param address:
        :return: Page base address, or None if page size is not specified.
        """
        this_page_base_address = None
        if self.__base.page_size is not None:
            this_page_base_address = (
                math.floor(float(address) / self.__base.page_size)
                * self.__base.page_size
            )
        return this_page_base_address

    @classmethod
    def from_yamlData(cls, yaml_data):
        memory_space = cls()
        good_result = memory_space.__decode_memory_space(yaml_data)

        if not good_result:
            raise ParseError(
                "Processing memory space data failed. Check log for details. "
                + repr(yaml_data)
            )

        return memory_space

    def __decode_memory_space(self, yaml_data):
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
            self.__base.page_size = value

        def get_parameters(thisData):
            this_good_result = ryp.integerParameter(
                thisData, "base_address", record_base_address, optional=True
            )
            this_good_result &= ryp.integerParameter(
                thisData, "address_bits", record_address_bits, optional=True
            )
            this_good_result &= ryp.integerParameter(
                thisData,
                "memory_unit_bits",
                record_memory_unit_bits,
                optional=True,
            )
            this_good_result &= ryp.integerParameter(
                thisData,
                "page_size_memory_units",
                record_page_size_memory_units,
                optional=True,
                noneValid=True,
            )

            return this_good_result

        key_name = "memory_space"

        return ryp.complexParameter(yaml_data, key_name, get_parameters)

    def to_yamlData(self):
        parameters = [
            rye.parameter("base_address", rye.HexInt(self.__base.base_address)),
            rye.parameter("address_bits", self.__base.address_bits),
            rye.parameter("memory_unit_bits", self.__base.memory_unit_bits),
            rye.parameter("page_size_memory_units", self.__base.page_size),
        ]

        key_name = "memory_space"
        yaml_data = {key_name: {}}

        for this_parameter in parameters:
            yaml_data[key_name].update(this_parameter)

        return yaml_data
