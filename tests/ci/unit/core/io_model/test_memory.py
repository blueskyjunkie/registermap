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
            address_bits=16,
            base_address=0x400,
            memory_unit_bits=12,
            page_size_memory_units=128,
        )

        assert under_test.address_bits == 16
        assert under_test.base_address == 0x400
        assert under_test.memory_unit_bits == 12
        assert under_test.page_size_memory_units == 128

    def test_from_dict(self):
        this_input = {
            "address_bits": 16,
            "base_address": 0x400,
            "memory_unit_bits": 12,
            "page_size_memory_units": 128,
        }

        under_test = MemoryConfiguration.model_validate(this_input)

        assert under_test.address_bits == 16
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


class TestMemoryConfigurationAddressBitsBound:
    @pytest.mark.parametrize("bad_value", [0, -4])
    @pytest.mark.parametrize(
        "build",
        [
            pytest.param(
                lambda v: MemoryConfiguration(addressBits=v), id="alias"
            ),
            pytest.param(
                lambda v: MemoryConfiguration(address_bits=v), id="name"
            ),
            pytest.param(
                lambda v: MemoryConfiguration.model_validate(
                    {"addressBits": v}
                ),
                id="model_validate_alias",
            ),
            pytest.param(
                lambda v: MemoryConfiguration.model_validate(
                    {"address_bits": v}
                ),
                id="model_validate_name",
            ),
        ],
    )
    def test_out_of_range_raises_configuration_error(self, build, bad_value):
        with pytest.raises(
            ConfigurationError,
            match=re.escape(
                f"Memory address bits must be at least 1, not {bad_value}"
            ),
        ):
            build(bad_value)

    @pytest.mark.parametrize(
        ("bad_value", "coerced"),
        [("0", 0), (0.0, 0), ("-4", -4), (-4.0, -4)],
    )
    @pytest.mark.parametrize("keyword", ["addressBits", "address_bits"])
    def test_coercible_out_of_range_raises_configuration_error(
        self, keyword, bad_value, coerced
    ):
        with pytest.raises(
            ConfigurationError,
            match=re.escape(
                f"Memory address bits must be at least 1, not {coerced}"
            ),
        ):
            MemoryConfiguration(**{keyword: bad_value})

    @pytest.mark.parametrize("good_value", [1, 8, 64])
    @pytest.mark.parametrize("keyword", ["addressBits", "address_bits"])
    def test_valid_value_constructs(self, keyword, good_value):
        under_test = MemoryConfiguration(**{keyword: good_value})

        assert under_test.address_bits == good_value

    @pytest.mark.parametrize("good_value", ["8", 8.0])
    @pytest.mark.parametrize("keyword", ["addressBits", "address_bits"])
    def test_coercible_valid_value_constructs(self, keyword, good_value):
        under_test = MemoryConfiguration(**{keyword: good_value})

        assert under_test.address_bits == 8

    @pytest.mark.parametrize("keyword", ["addressBits", "address_bits"])
    def test_false_raises_configuration_error(self, keyword):
        with pytest.raises(
            ConfigurationError,
            match=re.escape("Memory address bits must be at least 1, not 0"),
        ):
            MemoryConfiguration(**{keyword: False})

    @pytest.mark.parametrize("keyword", ["addressBits", "address_bits"])
    def test_none_accepted(self, keyword):
        under_test = MemoryConfiguration(**{keyword: None})

        assert under_test.address_bits is None


class TestMemoryConfigurationPageSizeBound:
    @pytest.mark.parametrize("bad_value", [0, -1])
    @pytest.mark.parametrize(
        "build",
        [
            pytest.param(
                lambda v: MemoryConfiguration(pageSizeMemoryUnits=v), id="alias"
            ),
            pytest.param(
                lambda v: MemoryConfiguration(page_size_memory_units=v),
                id="name",
            ),
            pytest.param(
                lambda v: MemoryConfiguration.model_validate(
                    {"pageSizeMemoryUnits": v}
                ),
                id="model_validate_alias",
            ),
            pytest.param(
                lambda v: MemoryConfiguration.model_validate(
                    {"page_size_memory_units": v}
                ),
                id="model_validate_name",
            ),
        ],
    )
    def test_out_of_range_raises_configuration_error(self, build, bad_value):
        with pytest.raises(
            ConfigurationError,
            match=re.escape(f"Page size must be at least 1, not {bad_value}"),
        ):
            build(bad_value)

    @pytest.mark.parametrize(
        ("bad_value", "coerced"),
        [("0", 0), (0.0, 0), ("-1", -1), (-1.0, -1)],
    )
    @pytest.mark.parametrize(
        "keyword", ["pageSizeMemoryUnits", "page_size_memory_units"]
    )
    def test_coercible_out_of_range_raises_configuration_error(
        self, keyword, bad_value, coerced
    ):
        with pytest.raises(
            ConfigurationError,
            match=re.escape(f"Page size must be at least 1, not {coerced}"),
        ):
            MemoryConfiguration(**{keyword: bad_value})

    @pytest.mark.parametrize("good_value", [8, 1048576])
    @pytest.mark.parametrize(
        "keyword", ["pageSizeMemoryUnits", "page_size_memory_units"]
    )
    def test_valid_value_constructs(self, keyword, good_value):
        under_test = MemoryConfiguration(
            address_bits=64, **{keyword: good_value}
        )

        assert under_test.page_size_memory_units == good_value

    @pytest.mark.parametrize("good_value", ["8", 8.0])
    @pytest.mark.parametrize(
        "keyword", ["pageSizeMemoryUnits", "page_size_memory_units"]
    )
    def test_coercible_valid_value_constructs(self, keyword, good_value):
        under_test = MemoryConfiguration(
            address_bits=64, **{keyword: good_value}
        )

        assert under_test.page_size_memory_units == 8

    @pytest.mark.parametrize(
        "keyword", ["pageSizeMemoryUnits", "page_size_memory_units"]
    )
    def test_false_raises_configuration_error(self, keyword):
        with pytest.raises(
            ConfigurationError,
            match=re.escape("Page size must be at least 1, not 0"),
        ):
            MemoryConfiguration(**{keyword: False})

    @pytest.mark.parametrize(
        "keyword", ["pageSizeMemoryUnits", "page_size_memory_units"]
    )
    def test_none_accepted(self, keyword):
        under_test = MemoryConfiguration(**{keyword: None})

        assert under_test.page_size_memory_units is None


class TestMemoryConfigurationBaseAddressBound:
    @pytest.mark.parametrize("bad_value", [-1])
    @pytest.mark.parametrize(
        "build",
        [
            pytest.param(
                lambda v: MemoryConfiguration(baseAddress=v), id="alias"
            ),
            pytest.param(
                lambda v: MemoryConfiguration(base_address=v), id="name"
            ),
            pytest.param(
                lambda v: MemoryConfiguration.model_validate(
                    {"baseAddress": v}
                ),
                id="model_validate_alias",
            ),
            pytest.param(
                lambda v: MemoryConfiguration.model_validate(
                    {"base_address": v}
                ),
                id="model_validate_name",
            ),
        ],
    )
    def test_out_of_range_raises_configuration_error(self, build, bad_value):
        with pytest.raises(
            ConfigurationError,
            match=re.escape(
                f"Base address must be non-negative, not {bad_value}"
            ),
        ):
            build(bad_value)

    @pytest.mark.parametrize(
        ("bad_value", "coerced"),
        [(-1.0, -1), ("-1", -1)],
    )
    @pytest.mark.parametrize("keyword", ["baseAddress", "base_address"])
    def test_coercible_out_of_range_raises_configuration_error(
        self, keyword, bad_value, coerced
    ):
        with pytest.raises(
            ConfigurationError,
            match=re.escape(
                f"Base address must be non-negative, not {coerced}"
            ),
        ):
            MemoryConfiguration(**{keyword: bad_value})

    @pytest.mark.parametrize("good_value", [0, 4294967295])
    @pytest.mark.parametrize("keyword", ["baseAddress", "base_address"])
    def test_valid_value_constructs(self, keyword, good_value):
        under_test = MemoryConfiguration(**{keyword: good_value})

        assert under_test.base_address == good_value

    @pytest.mark.parametrize("good_value", ["8", 8.0])
    @pytest.mark.parametrize("keyword", ["baseAddress", "base_address"])
    def test_coercible_valid_value_constructs(self, keyword, good_value):
        under_test = MemoryConfiguration(**{keyword: good_value})

        assert under_test.base_address == 8

    @pytest.mark.parametrize("keyword", ["baseAddress", "base_address"])
    @pytest.mark.parametrize("good_value", [False, "0", 0.0])
    def test_zero_variants_accepted(self, keyword, good_value):
        under_test = MemoryConfiguration(**{keyword: good_value})

        assert under_test.base_address == 0


class TestMemoryConfigurationInterFieldConsistency:
    @pytest.mark.parametrize(
        ("address_key", "base_key"),
        [("addressBits", "baseAddress"), ("address_bits", "base_address")],
    )
    def test_base_address_above_maximum_raises(self, address_key, base_key):
        with pytest.raises(
            ConfigurationError,
            match=re.escape(
                "Base address must be less than maximum addressable memory, "
                "0x11 < 0x10"
            ),
        ):
            MemoryConfiguration(**{address_key: 4, base_key: 17})

    def test_base_address_above_maximum_raises_via_model_validate(self):
        with pytest.raises(
            ConfigurationError,
            match=re.escape(
                "Base address must be less than maximum addressable memory, "
                "0x11 < 0x10"
            ),
        ):
            MemoryConfiguration.model_validate(
                {"addressBits": 4, "baseAddress": 17}
            )

    def test_base_address_equal_to_maximum_accepted(self):
        under_test = MemoryConfiguration(address_bits=4, base_address=16)

        assert under_test.base_address == 16

    def test_base_address_without_address_bits_accepted(self):
        under_test = MemoryConfiguration(base_address=0xFFFF_FFFF)

        assert under_test.base_address == 0xFFFF_FFFF

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"pageSizeMemoryUnits": 128},
            {"page_size_memory_units": 128},
            {"pageSizeMemoryUnits": 128, "addressBits": None},
        ],
    )
    def test_page_size_without_address_bits_raises(self, kwargs):
        with pytest.raises(
            ConfigurationError,
            match=re.escape("Must specify address size before page size"),
        ):
            MemoryConfiguration(**kwargs)

    def test_page_size_with_address_bits_accepted(self):
        under_test = MemoryConfiguration(
            address_bits=16, page_size_memory_units=128
        )

        assert under_test.page_size_memory_units == 128


class TestValidatePageSizeCoversPageRegisters:
    @pytest.fixture()
    def function_under_test(self):
        from registermap.core.io_model._memory import (
            validate_page_size_covers_page_registers,
        )

        return validate_page_size_covers_page_registers

    @pytest.mark.parametrize(
        ("page_size", "address_bits", "memory_unit_bits"),
        [
            (2, 16, 8),  # exactly ceil
            (3, 17, 8),  # non-divisible, ceil == 3
            (128, 16, 8),
            (None, 16, 8),  # paging disabled
            (None, None, 8),
            (1, None, 8),  # no address bits, no-op
        ],
    )
    def test_accepted(
        self, function_under_test, page_size, address_bits, memory_unit_bits
    ):
        function_under_test(page_size, address_bits, memory_unit_bits)

    @pytest.mark.parametrize(
        ("page_size", "address_bits", "memory_unit_bits"),
        [(1, 16, 8), (2, 17, 8), (3, 24, 4)],
    )
    def test_too_small_raises(
        self, function_under_test, page_size, address_bits, memory_unit_bits
    ):
        with pytest.raises(ConfigurationError, match="^Bad page size, "):
            function_under_test(page_size, address_bits, memory_unit_bits)


class TestMemoryConfigurationPageSizeCoversPageRegisters:
    @pytest.mark.parametrize(
        "build",
        [
            pytest.param(
                lambda p: MemoryConfiguration(
                    address_bits=16,
                    memory_unit_bits=8,
                    page_size_memory_units=p,
                ),
                id="name",
            ),
            pytest.param(
                lambda p: MemoryConfiguration(
                    addressBits=16, memoryUnitBits=8, pageSizeMemoryUnits=p
                ),
                id="alias",
            ),
            pytest.param(
                lambda p: MemoryConfiguration.model_validate(
                    {
                        "addressBits": 16,
                        "memoryUnitBits": 8,
                        "pageSizeMemoryUnits": p,
                    }
                ),
                id="model_validate_alias",
            ),
            pytest.param(
                lambda p: MemoryConfiguration.model_validate(
                    {
                        "address_bits": 16,
                        "memory_unit_bits": 8,
                        "page_size_memory_units": p,
                    }
                ),
                id="model_validate_name",
            ),
        ],
    )
    def test_page_size_below_ceil_raises(self, build):
        with pytest.raises(ConfigurationError, match="^Bad page size"):
            build(1)

    @pytest.mark.parametrize("page_size", [2, 3, 128])
    def test_page_size_at_or_above_ceil_accepted(self, page_size):
        under_test = MemoryConfiguration(
            address_bits=16,
            memory_unit_bits=8,
            page_size_memory_units=page_size,
        )

        assert under_test.page_size_memory_units == page_size

    def test_non_divisible_ceil_one_below_raises(self):
        # ceil(10 / 8) == 2
        with pytest.raises(ConfigurationError, match="^Bad page size"):
            MemoryConfiguration(
                address_bits=10, memory_unit_bits=8, page_size_memory_units=1
            )

    def test_non_divisible_ceil_accepted(self):
        under_test = MemoryConfiguration(
            address_bits=10, memory_unit_bits=8, page_size_memory_units=2
        )

        assert under_test.page_size_memory_units == 2

    def test_page_size_none_accepted(self):
        under_test = MemoryConfiguration(
            address_bits=16, memory_unit_bits=8, page_size_memory_units=None
        )

        assert under_test.page_size_memory_units is None

    def test_address_bits_none_page_none_accepted(self):
        under_test = MemoryConfiguration(
            address_bits=None, page_size_memory_units=None
        )

        assert under_test.address_bits is None
