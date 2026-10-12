#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import re

import pytest

from registermap.core.io_model import MemoryConfiguration
from registermap.core.io_model._default_values import (
    DEFAULT_ADDRESS_BITS,
    DEFAULT_BASE_ADDRESS,
    DEFAULT_MEMORY_UNIT_BITS,
    DEFAULT_PAGE_SIZE_MEMORY_UNITS,
)
from registermap.exceptions import ConfigurationError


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


class TestMemoryConfigurationMemoryUnitBitsBound:
    @pytest.mark.parametrize("bad_value", [0, -8])
    @pytest.mark.parametrize(
        "build",
        [
            pytest.param(
                lambda v: MemoryConfiguration(memoryUnitBits=v), id="alias"
            ),
            pytest.param(
                lambda v: MemoryConfiguration(memory_unit_bits=v), id="name"
            ),
            pytest.param(
                lambda v: MemoryConfiguration.model_validate(
                    {"memoryUnitBits": v}
                ),
                id="model_validate_alias",
            ),
            pytest.param(
                lambda v: MemoryConfiguration.model_validate(
                    {"memory_unit_bits": v}
                ),
                id="model_validate_name",
            ),
        ],
    )
    def test_less_than_one_raises_configuration_error(self, build, bad_value):
        with pytest.raises(
            ConfigurationError,
            match=re.escape(
                f"Memory unit bits must be at least 1, not {bad_value}"
            ),
        ):
            build(bad_value)

    @pytest.mark.parametrize(
        "build",
        [
            pytest.param(
                lambda v: MemoryConfiguration(memoryUnitBits=v), id="alias"
            ),
            pytest.param(
                lambda v: MemoryConfiguration(memory_unit_bits=v), id="name"
            ),
        ],
    )
    def test_false_raises_configuration_error(self, build):
        with pytest.raises(
            ConfigurationError,
            match=re.escape("Memory unit bits must be at least 1, not 0"),
        ):
            build(False)

    @pytest.mark.parametrize(
        ("bad_value", "coerced"),
        [("0", 0), (0.0, 0), ("-8", -8), (-8.0, -8)],
    )
    @pytest.mark.parametrize("keyword", ["memoryUnitBits", "memory_unit_bits"])
    def test_coercible_less_than_one_raises_configuration_error(
        self, keyword, bad_value, coerced
    ):
        with pytest.raises(
            ConfigurationError,
            match=re.escape(
                f"Memory unit bits must be at least 1, not {coerced}"
            ),
        ):
            MemoryConfiguration(**{keyword: bad_value})

    @pytest.mark.parametrize("good_value", ["8", 8.0])
    @pytest.mark.parametrize("keyword", ["memoryUnitBits", "memory_unit_bits"])
    def test_coercible_valid_value_constructs(self, keyword, good_value):
        under_test = MemoryConfiguration(**{keyword: good_value})

        assert under_test.memory_unit_bits == 8

    @pytest.mark.parametrize("good_value", [1, 8, 12, 16, 32])
    def test_valid_value_round_trips(self, good_value):
        under_test = MemoryConfiguration(memory_unit_bits=good_value)

        dumped = under_test.model_dump(by_alias=True)

        assert MemoryConfiguration.model_validate(dumped).memory_unit_bits == (
            good_value
        )
