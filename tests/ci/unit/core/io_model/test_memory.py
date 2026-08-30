#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.


from registermap.core.io_model import MemoryConfiguration
from registermap.core.io_model._default_values import (
    DEFAULT_ADDRESS_BITS,
    DEFAULT_BASE_ADDRESS,
    DEFAULT_MEMORY_UNIT_BITS,
    DEFAULT_PAGE_SIZE_MEMORY_UNITS,
)


class TestMemoryConfiguration:
    def test_default(self):
        under_test = MemoryConfiguration()

        assert under_test.address_bits == DEFAULT_ADDRESS_BITS
        assert under_test.base_address == DEFAULT_BASE_ADDRESS
        assert under_test.memory_unit_bits == DEFAULT_MEMORY_UNIT_BITS
        assert (
            under_test.page_size_memory_units == DEFAULT_PAGE_SIZE_MEMORY_UNITS
        )

    def test_values(self):
        under_test = MemoryConfiguration(
            address_bits=8,
            base_address=0x400,
            memory_unit_bits=12,
            page_size_memory_units=128,
        )

        assert under_test.address_bits == 8
        assert under_test.base_address == 0x400
        assert under_test.memory_unit_bits == 12
        assert under_test.page_size_memory_units == 128

    def test_from_dict(self):
        this_input = {
            "address_bits": 8,
            "base_address": 0x400,
            "memory_unit_bits": 12,
            "page_size_memory_units": 128,
        }

        under_test = MemoryConfiguration.model_validate(this_input)

        assert under_test.address_bits == 8
        assert under_test.base_address == 0x400
        assert under_test.memory_unit_bits == 12
        assert under_test.page_size_memory_units == 128


class TestMemoryConfigurationLegacyOmitGuard:
    """Guards that MemoryConfiguration tolerates the minimal legacy-shaped
    dict so a future required-field addition can't silently break
    model_validate of real saved documents (RM0/RM5). Regression guard,
    expected to pass -- not a RED test.
    specs/system/004-io-model-migration/ Slice B7.6 sub-task 2.3.
    """

    def test_empty_dict_validates(self):
        # All four fields carry defaults, so the empty dict (legacy-omit
        # shape, nothing emitted) still validates.
        under_test = MemoryConfiguration.model_validate({})

        assert under_test.address_bits == DEFAULT_ADDRESS_BITS
        assert under_test.base_address == DEFAULT_BASE_ADDRESS
        assert under_test.memory_unit_bits == DEFAULT_MEMORY_UNIT_BITS
        assert (
            under_test.page_size_memory_units == DEFAULT_PAGE_SIZE_MEMORY_UNITS
        )

    def test_legacy_minimal_camel_case_dict_validates(self):
        # Exactly what core.memory.MemoryConfiguration.to_yaml_data() emits
        # for a default MemoryConfiguration (its model_dump(by_alias=True)):
        # every key is emitted unconditionally, addressBits/pageSizeMemoryUnits
        # as None.
        legacy_minimal = {
            "addressBits": None,
            "baseAddress": 0,
            "memoryUnitBits": 8,
            "pageSizeMemoryUnits": None,
        }

        under_test = MemoryConfiguration.model_validate(legacy_minimal)

        assert under_test.address_bits is None
        assert under_test.base_address == 0
        assert under_test.memory_unit_bits == 8
        assert under_test.page_size_memory_units is None
