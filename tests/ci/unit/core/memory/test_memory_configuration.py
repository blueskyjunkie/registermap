"""
Unit tests for MemorySpace.
"""
#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

#
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
#

import logging

import pytest

from registermap.core.io_model._default_values import (
    DEFAULT_PAGE_SIZE_MEMORY_UNITS,
)
from registermap.core.io_model._memory import (
    MemoryConfiguration as MemoryConfigurationBase,
)
from registermap.core.memory import MemoryConfiguration
from registermap.exceptions import ConfigurationError
from tests.ci.unit.core.elements.mock_observer import MockObserver

log = logging.getLogger(__name__)


class TestBaseAddress:
    @pytest.fixture()
    def this_context(self):
        self.this_space = MemoryConfiguration()

        self.observer = MockObserver()
        self.this_space.address_change_notifier.add_observer(self.observer)
        self.this_space.size_change_notifier.add_observer(self.observer)

    def test_default_base_address(self, this_context):
        expected_base_address = 0
        actual_base_address = self.this_space.base_address

        assert isinstance(actual_base_address, int)
        assert actual_base_address == expected_base_address
        assert self.observer.update_count == 0

    def test_set_base_address_good_value(self, this_context):
        expected_base_address = 25

        # Don't test with the default value
        assert expected_base_address != self.this_space.base_address

        self.this_space.base_address = expected_base_address
        actual_base_address = self.this_space.base_address

        assert actual_base_address == expected_base_address
        assert self.observer.update_count == 1
        assert self.observer.arguments == "base_address"

    def test_non_int_raises(self, this_context):
        expected_base_address = "25"

        with pytest.raises(
            ConfigurationError,
            match="^Base address must be specified as non-negative integer",
        ):
            self.this_space.base_address = expected_base_address

    def test_negative_raises(self, this_context):
        with pytest.raises(
            ConfigurationError,
            match="^Base address must be specified as non-negative integer",
        ):
            self.this_space.base_address = -1

    def test_base_address_greater_than_memory_address_bits_raises(
        self, this_context
    ):
        self.this_space.address_bits = 4

        expected_base_address = 20

        with pytest.raises(
            ConfigurationError,
            match="^Base address must be less than maximum addressable memory",
        ):
            self.this_space.base_address = expected_base_address


class TestMaximumAddressableMemory:
    @pytest.fixture()
    def this_context(self):
        self.this_space = MemoryConfiguration()

    def test_default_maximum_addressable_memory(self, this_context):
        assert self.this_space.address_bits is None
        assert self.this_space.maximum_memory_address is None

    def test_set_number_of_address_bits(self, this_context):
        number_bits = 24
        assert self.this_space.address_bits != number_bits

        self.this_space.address_bits = number_bits

        assert self.this_space.address_bits == number_bits
        assert self.this_space.maximum_memory_address == pow(2, number_bits)


class TestMemoryAddress:
    @pytest.fixture()
    def this_context(self):
        self.this_space = MemoryConfiguration()

        self.observer = MockObserver()
        self.this_space.address_change_notifier.add_observer(self.observer)

    def test_default_memory_address_bits(self, this_context):
        assert self.this_space.address_bits is None

    def test_set_good_value(self, this_context):
        expected_memory_address_bits = 20

        assert expected_memory_address_bits != self.this_space.address_bits

        self.this_space.address_bits = expected_memory_address_bits
        actual_memory_address_bits = self.this_space.address_bits

        assert actual_memory_address_bits == expected_memory_address_bits

    def test_non_int_raises(self, this_context):
        with pytest.raises(
            ConfigurationError,
            match="^Memory address bits must be specified as positive "
            "non-zero integer",
        ):
            self.this_space.address_bits = "20"

    def test_zero_negative_raises(self, this_context):
        with pytest.raises(
            ConfigurationError,
            match="^Memory address bits must be specified as positive non-zero "
            "integer",
        ):
            self.this_space.address_bits = 0

    def test_set_memory_address_bits_less_than_base_address_raises(
        self, this_context
    ):
        self.this_space.base_address = 20
        expected_memory_address_bits = 4

        with pytest.raises(
            ConfigurationError,
            match="^Addressable memory must be greater than the base address",
        ):
            self.this_space.address_bits = expected_memory_address_bits

    def test_none_page_size_no_notify_on_change(self, this_context):
        assert self.this_space.page_size_memory_units is None
        assert self.observer.update_count == 0

        self.this_space.address_bits = 16

        assert self.observer.update_count == 0

    def test_assigned_page_size_notify_on_change(self, this_context):
        self.this_space.address_bits = 12
        self.this_space.memory_unit_bits = 8
        self.this_space.page_size_memory_units = 0x80
        # One notification for the page size change
        assert self.observer.update_count == 1
        assert self.observer.arguments == "page_size_memory_units"

        self.this_space.address_bits = 16

        assert self.observer.update_count == 2
        assert self.observer.arguments == "address_bits"


class TestMemoryUnit:
    @pytest.fixture()
    def this_context(self):
        self.this_space = MemoryConfiguration()

        self.observer = MockObserver()
        self.this_space.address_change_notifier.add_observer(self.observer)

    def test_default_memory_unit_bits(self, this_context):
        expected_memory_unit_bits = 8
        actual_memory_unit_bits = self.this_space.memory_unit_bits

        assert isinstance(actual_memory_unit_bits, int)
        assert actual_memory_unit_bits == expected_memory_unit_bits

    def test_direct_assignment(self, this_context):
        expected_value = 16
        assert expected_value != self.this_space.memory_unit_bits

        self.this_space.memory_unit_bits = expected_value

        assert self.this_space.memory_unit_bits == expected_value

    def test_non_int_raises(self, this_context):
        with pytest.raises(
            ConfigurationError,
            match="^Memory unit bits must be specified as positive non-zero "
            "integer",
        ):
            self.this_space.memory_unit_bits = "5"

    def test_zero_raises(self, this_context):
        with pytest.raises(
            ConfigurationError,
            match="^Memory unit bits must be specified as positive non-zero "
            "integer",
        ):
            self.this_space.memory_unit_bits = 0

    def test_negative_raises(self, this_context):
        with pytest.raises(
            ConfigurationError,
            match="^Memory unit bits must be specified as positive non-zero "
            "integer",
        ):
            self.this_space.memory_unit_bits = -1

    def test_none_page_size_no_notify_on_change(self, this_context):
        assert self.this_space.page_size_memory_units is None
        assert self.observer.update_count == 0

        self.this_space.memory_unit_bits = 16

        assert self.observer.update_count == 0

    def test_assigned_page_size_notify_on_change(self, this_context):
        self.this_space.address_bits = 16
        self.this_space.page_size_memory_units = 0x80
        # One notification for the page size change
        assert self.observer.update_count == 1
        assert self.observer.arguments == "page_size_memory_units"

        self.this_space.memory_unit_bits = 16

        assert self.observer.update_count == 2
        assert self.observer.arguments == "memory_unit_bits"


class TestPageSize:
    @pytest.fixture()
    def this_context(self):
        self.this_space = MemoryConfiguration()

        self.observer = MockObserver()
        self.this_space.address_change_notifier.add_observer(self.observer)
        self.this_space.address_bits = 16

    def test_default_page_size(self, this_context):
        actual_page_size = self.this_space.page_size_memory_units

        assert actual_page_size == DEFAULT_PAGE_SIZE_MEMORY_UNITS

    def test_page_size_assignment(self, this_context):
        self.this_space.address_bits = 16
        expected_page_size = 128

        assert expected_page_size != self.this_space.page_size_memory_units

        self.this_space.page_size_memory_units = expected_page_size
        actual_page_size = self.this_space.page_size_memory_units

        assert actual_page_size == expected_page_size

    def test_non_int_raises(self, this_context):
        with pytest.raises(
            ConfigurationError, match="^Page size must be specified as integer"
        ):
            self.this_space.page_size_memory_units = "5"

    def test_none_okay(self, this_context):
        self.this_space.page_size_memory_units = None

        assert self.this_space.page_size_memory_units is None

    def test_page_size_less_than_memory_address_raises(self, this_context):
        self.this_space.address_bits = 32
        expected_page_size = 3

        assert self.this_space.memory_unit_bits == 8

        with pytest.raises(ConfigurationError, match="^Bad page size"):
            self.this_space.page_size_memory_units = expected_page_size

    def test_change_page_size_notifies_observer(self, this_context):
        assert self.observer.update_count == 0

        self.this_space.page_size_memory_units = 0x80

        assert self.observer.update_count == 1
        assert self.observer.arguments == "page_size_memory_units"


class TestPageRegisters:
    @pytest.fixture()
    def this_context(self):
        self.this_space = MemoryConfiguration()

    def test_page_registers(self, this_context):
        self.this_space.address_bits = 32
        self.this_space.memory_unit_bits = 8

        expected_number_page_registers = int(
            self.this_space.address_bits / self.this_space.memory_unit_bits
        )

        self.this_space.page_size_memory_units = 0x80
        expected_page_register_test = [True, True, True, True, False, False]
        actual_page_register_test = list()
        for offset in range(expected_number_page_registers, 0, -1):
            this_address = (self.this_space.page_size_memory_units * 3) - offset

            actual_page_register_test.append(
                self.this_space.is_page_register(this_address)
            )

        actual_page_register_test.append(
            self.this_space.is_page_register(
                5 * self.this_space.page_size_memory_units
            )
        )
        actual_page_register_test.append(
            self.this_space.is_page_register(
                (self.this_space.page_size_memory_units * 4) - 5
            )
        )

        assert actual_page_register_test == expected_page_register_test

    def test_page_base_address(self, this_context):
        self.this_space.address_bits = 16
        self.this_space.page_size_memory_units = 0x80

        expected_page_base_addresses = [
            self.this_space.page_size_memory_units * 2,
            self.this_space.page_size_memory_units * 4,
            self.this_space.page_size_memory_units * 7,
        ]

        test_addresses = [
            expected_page_base_addresses[0],
            expected_page_base_addresses[1] + 0x7F,
            expected_page_base_addresses[2] + 3,
        ]

        for this_address, page_base_address in zip(
            test_addresses, expected_page_base_addresses
        ):
            actual_page_base_address = self.this_space.page_base_address(
                this_address
            )

            assert actual_page_base_address == page_base_address


class TestCalculatePageRegisterImpact:
    @pytest.fixture()
    def this_context(self):
        self.this_space = MemoryConfiguration()
        self.this_space.address_bits = 32
        self.this_space.page_size_memory_units = 0x80

    def test_no_shift_non_page_register(self, this_context):
        assert self.this_space.memory_unit_bits == 8

        expected_address = 0x27B
        actual_address = self.this_space.calculate_page_register_impact(
            expected_address
        )

        assert actual_address == expected_address

    def test_shift_on_page_register(self, this_context):
        assert self.this_space.memory_unit_bits == 8

        expected_address = 0x400
        input_address = 0x3FC
        actual_address = self.this_space.calculate_page_register_impact(
            input_address
        )

        assert actual_address == expected_address


class TestYamlLoadSave:
    @pytest.fixture()
    def this_context(self):
        self.this_space = MemoryConfiguration()

    def test_encode_decode(self, this_context):
        encoded_yaml_data = self.this_space.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))
        decoded_memory_space = MemoryConfiguration.from_yaml_data(
            encoded_yaml_data
        )

        assert decoded_memory_space.address_bits == self.this_space.address_bits
        assert decoded_memory_space.base_address == self.this_space.base_address
        assert (
            decoded_memory_space.memory_unit_bits
            == self.this_space.memory_unit_bits
        )
        assert (
            decoded_memory_space.page_size_memory_units
            == self.this_space.page_size_memory_units
        )

    def test_non_default_values(self, this_context):
        self.this_space.base_address = 0x10
        self.this_space.address_bits = 24
        self.this_space.memory_unit_bits = 16
        self.this_space.page_size_memory_units = 128

        encoded_yaml_data = self.this_space.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))
        decoded_memory_space = MemoryConfiguration.from_yaml_data(
            encoded_yaml_data
        )

        assert decoded_memory_space.address_bits == self.this_space.address_bits
        assert decoded_memory_space.base_address == self.this_space.base_address
        assert (
            decoded_memory_space.memory_unit_bits
            == self.this_space.memory_unit_bits
        )
        assert (
            decoded_memory_space.page_size_memory_units
            == self.this_space.page_size_memory_units
        )

    def test_encode_uses_camel_case_keys(self, this_context):
        self.this_space.base_address = 0x10
        self.this_space.address_bits = 24
        self.this_space.memory_unit_bits = 16
        self.this_space.page_size_memory_units = 128

        encoded_yaml_data = self.this_space.to_yaml_data()["memory_space"]

        assert encoded_yaml_data == {
            "addressBits": 24,
            "baseAddress": 0x10,
            "memoryUnitBits": 16,
            "pageSizeMemoryUnits": 128,
        }

    def test_optional_address_bits(self, this_context):
        yaml_data = {
            "memory_space": {
                "base_address": 0x10,
                "memory_unit_bits": 16,
                "page_size_memory_units": 128,
            }
        }
        decoded_memory_space = MemoryConfiguration.from_yaml_data(yaml_data)

        assert decoded_memory_space.address_bits is None
        assert decoded_memory_space.base_address == 0x10
        assert decoded_memory_space.memory_unit_bits == 16
        assert decoded_memory_space.page_size_memory_units == 128

    def test_optional_base_address(self, this_context):
        yaml_data = {
            "memory_space": {
                "address_bits": 24,
                "memory_unit_bits": 16,
                "page_size_memory_units": 128,
            }
        }
        decoded_memory_space = MemoryConfiguration.from_yaml_data(yaml_data)

        assert decoded_memory_space.address_bits == 24
        assert decoded_memory_space.base_address == 0
        assert decoded_memory_space.memory_unit_bits == 16
        assert decoded_memory_space.page_size_memory_units == 128

    def test_optional_memory_unit_bits(self, this_context):
        yaml_data = {
            "memory_space": {
                "address_bits": 24,
                "base_address": 0x10,
                "page_size_memory_units": 128,
            }
        }
        decoded_memory_space = MemoryConfiguration.from_yaml_data(yaml_data)

        assert decoded_memory_space.address_bits == 24
        assert decoded_memory_space.base_address == 0x10
        assert decoded_memory_space.memory_unit_bits == 8
        assert decoded_memory_space.page_size_memory_units == 128

    def test_optional_page_size_memory_units(self, this_context):
        yaml_data = {
            "memory_space": {
                "address_bits": 24,
                "memory_unit_bits": 16,
                "base_address": 0x10,
            }
        }
        decoded_memory_space = MemoryConfiguration.from_yaml_data(yaml_data)

        assert decoded_memory_space.address_bits == 24
        assert decoded_memory_space.base_address == 0x10
        assert decoded_memory_space.memory_unit_bits == 16
        assert decoded_memory_space.page_size_memory_units is None


class TestWrap:
    def test_wrap_recomputes_maximum_memory_address_from_wrapped_model(
        self,
    ):
        """``_wrap`` must swap in the already-validated model by identity
        (``.data is model``), expose its ordinary properties, and — the
        point of this test — recompute the cached
        ``maximum_memory_address`` from the wrapped model's
        ``address_bits`` rather than leaving the ``cls()`` default (``None``)
        stale. A naive ``_wrap`` that swaps ``__base`` without recomputing
        the cache would pass the identity/read-through assertions but fail
        the ``maximum_memory_address`` assertions below (specs/system/004
        RM5.0).
        """
        model_with_address_bits = MemoryConfigurationBase(
            base_address=0x10, memory_unit_bits=16, address_bits=16
        )

        wrapped = MemoryConfiguration._wrap(model_with_address_bits)

        assert wrapped.data is model_with_address_bits
        assert wrapped.base_address == model_with_address_bits.base_address
        assert (
            wrapped.memory_unit_bits == model_with_address_bits.memory_unit_bits
        )
        assert wrapped.maximum_memory_address == pow(2, 16)

        model_without_address_bits = MemoryConfigurationBase()

        wrapped_without_address_bits = MemoryConfiguration._wrap(
            model_without_address_bits
        )

        assert wrapped_without_address_bits.data is model_without_address_bits
        assert wrapped_without_address_bits.maximum_memory_address is None
