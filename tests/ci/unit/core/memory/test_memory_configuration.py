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
            match="^Base address must be non-negative, not -1$",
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

    def test_zero_raises(self, this_context):
        with pytest.raises(
            ConfigurationError,
            match="^Memory address bits must be at least 1, not 0$",
        ):
            self.this_space.address_bits = 0

    def test_negative_raises(self, this_context):
        with pytest.raises(
            ConfigurationError,
            match="^Memory address bits must be at least 1, not -4$",
        ):
            self.this_space.address_bits = -4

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
            match="^Memory unit bits must be at least 1, not 0$",
        ):
            self.this_space.memory_unit_bits = 0

    def test_negative_raises(self, this_context):
        with pytest.raises(
            ConfigurationError,
            match="^Memory unit bits must be at least 1, not -1$",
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

    def test_zero_raises(self, this_context):
        with pytest.raises(
            ConfigurationError,
            match="^Page size must be at least 1, not 0$",
        ):
            self.this_space.page_size_memory_units = 0

    def test_negative_raises(self, this_context):
        with pytest.raises(
            ConfigurationError,
            match="^Page size must be at least 1, not -1$",
        ):
            self.this_space.page_size_memory_units = -1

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


class TestPageSizeCoversPageRegistersAfterPageSize:
    """Page size invariant (page_size >= ceil(address_bits / unit bits))
    holds when address/unit bits are changed after the page size is set."""

    @pytest.fixture()
    def this_context(self):
        self.this_space = MemoryConfiguration()
        self.this_space.address_bits = 16
        self.this_space.memory_unit_bits = 8
        self.this_space.page_size_memory_units = 2

        self.observer = MockObserver()
        self.this_space.address_change_notifier.add_observer(self.observer)

    def test_memory_unit_bits_violating_page_size_raises(self, this_context):
        with pytest.raises(ConfigurationError, match="^Bad page size"):
            self.this_space.memory_unit_bits = 4

    def test_memory_unit_bits_unchanged_after_rejection(self, this_context):
        with pytest.raises(ConfigurationError):
            self.this_space.memory_unit_bits = 4

        assert self.this_space.memory_unit_bits == 8

    def test_address_bits_violating_page_size_raises(self, this_context):
        with pytest.raises(ConfigurationError, match="^Bad page size"):
            self.this_space.address_bits = 24

    def test_address_bits_unchanged_after_rejection(self, this_context):
        with pytest.raises(ConfigurationError):
            self.this_space.address_bits = 24

        assert self.this_space.address_bits == 16

    def test_rejected_memory_unit_bits_no_notification(self, this_context):
        with pytest.raises(ConfigurationError):
            self.this_space.memory_unit_bits = 4

        assert self.observer.update_count == 0

    def test_rejected_address_bits_no_notification(self, this_context):
        with pytest.raises(ConfigurationError):
            self.this_space.address_bits = 24

        assert self.observer.update_count == 0

    def test_valid_memory_unit_bits_change_accepted(self, this_context):
        self.this_space.memory_unit_bits = 16

        assert self.this_space.memory_unit_bits == 16

    def test_valid_address_bits_change_accepted(self, this_context):
        self.this_space.address_bits = 8

        assert self.this_space.address_bits == 8

    def test_address_bits_at_ceil_boundary_accepted(self, this_context):
        # ceil(24 / 8) == 3
        self.this_space.page_size_memory_units = 3
        self.this_space.address_bits = 24

        assert self.this_space.address_bits == 24

    def test_address_bits_one_below_ceil_boundary_raises(self, this_context):
        # ceil(24 / 8) == 3 > 2
        self.this_space.page_size_memory_units = 2

        with pytest.raises(ConfigurationError, match="^Bad page size"):
            self.this_space.address_bits = 24

    def test_memory_unit_bits_at_ceil_boundary_accepted(self, this_context):
        # ceil(16 / 5) == 4
        self.this_space.page_size_memory_units = 4
        self.this_space.memory_unit_bits = 5

        assert self.this_space.memory_unit_bits == 5

    def test_memory_unit_bits_one_below_ceil_boundary_raises(
        self, this_context
    ):
        # ceil(16 / 5) == 4 > 3
        self.this_space.page_size_memory_units = 3

        with pytest.raises(ConfigurationError, match="^Bad page size"):
            self.this_space.memory_unit_bits = 5

    def test_non_divisible_address_bits_rounds_up(self, this_context):
        # ceil(17 / 8) == 3 > 2, floor would be 2 and wrongly accept
        with pytest.raises(ConfigurationError, match="^Bad page size"):
            self.this_space.address_bits = 17

    def test_none_page_size_bits_changes_unaffected(self, this_context):
        self.this_space.page_size_memory_units = None

        self.this_space.memory_unit_bits = 1
        self.this_space.address_bits = 64

        assert self.this_space.memory_unit_bits == 1
        assert self.this_space.address_bits == 64


class _BadValueError(Exception):
    """Distinct from ConfigurationError so propagation of the *original*
    exception object is unambiguous."""


class _RaisesOnValueObserver:
    """Raise when notified while ``property_name`` holds ``bad_value``."""

    def __init__(self, space, property_name, bad_value):
        self.space = space
        self.property_name = property_name
        self.bad_value = bad_value
        self.raised = []

    def update(self, observable, arguments):
        if getattr(self.space, self.property_name) == self.bad_value:
            error = _BadValueError("rejected " + str(self.bad_value))
            self.raised.append(error)
            raise error


class _RecordingObserver:
    """Record the notification argument and the property value visible at
    the moment of each notification."""

    def __init__(self, space, property_name):
        self.space = space
        self.property_name = property_name
        self.calls = []

    def update(self, observable, arguments):
        self.calls.append((arguments, getattr(self.space, self.property_name)))


class _RaisesEveryTimeObserver:
    """Raise a different message on each successive notification."""

    def __init__(self):
        self.count = 0
        self.raised = []

    def update(self, observable, arguments):
        self.count += 1
        error = _BadValueError("failure " + str(self.count))
        self.raised.append(error)
        raise error


# (property, previous value, rejected value, later valid value)
_SETTER_CASES = [
    ("page_size_memory_units", 4, 8, 6),
    ("address_bits", 16, 24, 20),
    ("memory_unit_bits", 8, 16, 4),
    ("base_address", 0, 4, 8),
]
_SETTER_IDS = [case[0] for case in _SETTER_CASES]


class TestSettersAreAtomicOnObserverFailure:
    """A setter whose notification raises leaves the previous value in
    place, re-notifies observers with the restored value, and propagates the
    original exception."""

    @pytest.fixture()
    def this_context(self):
        self.this_space = MemoryConfiguration()
        self.this_space.address_bits = 16
        self.this_space.memory_unit_bits = 8
        self.this_space.page_size_memory_units = 4
        self.this_space.base_address = 0

    @pytest.mark.parametrize(
        "name, previous, rejected, later", _SETTER_CASES, ids=_SETTER_IDS
    )
    def test_original_exception_propagates(
        self, this_context, name, previous, rejected, later
    ):
        raiser = _RaisesOnValueObserver(self.this_space, name, rejected)
        self.this_space.address_change_notifier.add_observer(raiser)

        with pytest.raises(_BadValueError, match="^rejected " + str(rejected)):
            setattr(self.this_space, name, rejected)

    @pytest.mark.parametrize(
        "name, previous, rejected, later", _SETTER_CASES, ids=_SETTER_IDS
    )
    def test_previous_value_restored(
        self, this_context, name, previous, rejected, later
    ):
        raiser = _RaisesOnValueObserver(self.this_space, name, rejected)
        self.this_space.address_change_notifier.add_observer(raiser)

        with pytest.raises(_BadValueError):
            setattr(self.this_space, name, rejected)

        assert getattr(self.this_space, name) == previous

    def test_address_bits_maximum_memory_address_restored(self, this_context):
        raiser = _RaisesOnValueObserver(self.this_space, "address_bits", 24)
        self.this_space.address_change_notifier.add_observer(raiser)

        with pytest.raises(_BadValueError):
            self.this_space.address_bits = 24

        assert self.this_space.maximum_memory_address == pow(2, 16)

    def test_base_address_maximum_memory_address_unchanged(self, this_context):
        raiser = _RaisesOnValueObserver(self.this_space, "base_address", 4)
        self.this_space.address_change_notifier.add_observer(raiser)

        with pytest.raises(_BadValueError):
            self.this_space.base_address = 4

        assert self.this_space.maximum_memory_address == pow(2, 16)

    @pytest.mark.parametrize(
        "name, previous, rejected, later", _SETTER_CASES, ids=_SETTER_IDS
    )
    def test_valid_set_after_failure_works(
        self, this_context, name, previous, rejected, later
    ):
        raiser = _RaisesOnValueObserver(self.this_space, name, rejected)
        self.this_space.address_change_notifier.add_observer(raiser)
        with pytest.raises(_BadValueError):
            setattr(self.this_space, name, rejected)

        setattr(self.this_space, name, later)

        assert getattr(self.this_space, name) == later

    @pytest.mark.parametrize(
        "name, previous, rejected, later", _SETTER_CASES, ids=_SETTER_IDS
    )
    def test_valid_set_after_failure_notifies(
        self, this_context, name, previous, rejected, later
    ):
        raiser = _RaisesOnValueObserver(self.this_space, name, rejected)
        self.this_space.address_change_notifier.add_observer(raiser)
        with pytest.raises(_BadValueError):
            setattr(self.this_space, name, rejected)
        recorder = _RecordingObserver(self.this_space, name)
        self.this_space.address_change_notifier.add_observer(recorder)

        setattr(self.this_space, name, later)

        assert recorder.calls == [(name, later)]

    @pytest.mark.parametrize(
        "name, previous, rejected, later", _SETTER_CASES, ids=_SETTER_IDS
    )
    def test_restore_renotifies_observers_with_restored_value(
        self, this_context, name, previous, rejected, later
    ):
        # Registered before the raiser, so it sees both notifications.
        recorder = _RecordingObserver(self.this_space, name)
        self.this_space.address_change_notifier.add_observer(recorder)
        raiser = _RaisesOnValueObserver(self.this_space, name, rejected)
        self.this_space.address_change_notifier.add_observer(raiser)

        with pytest.raises(_BadValueError):
            setattr(self.this_space, name, rejected)

        assert recorder.calls == [(name, rejected), (name, previous)]

    @pytest.mark.parametrize(
        "name, previous, rejected, later", _SETTER_CASES, ids=_SETTER_IDS
    )
    def test_successful_set_notifies_exactly_once(
        self, this_context, name, previous, rejected, later
    ):
        recorder = _RecordingObserver(self.this_space, name)
        self.this_space.address_change_notifier.add_observer(recorder)

        setattr(self.this_space, name, later)

        assert recorder.calls == [(name, later)]

    @pytest.mark.parametrize(
        "name, previous, rejected, later", _SETTER_CASES, ids=_SETTER_IDS
    )
    def test_restore_failure_does_not_mask_original_exception(
        self, this_context, name, previous, rejected, later
    ):
        failing = _RaisesEveryTimeObserver()
        self.this_space.address_change_notifier.add_observer(failing)

        with pytest.raises(_BadValueError, match="^failure 1$"):
            setattr(self.this_space, name, rejected)

    @pytest.mark.parametrize(
        "name, previous, rejected, later", _SETTER_CASES, ids=_SETTER_IDS
    )
    def test_restore_failure_still_restores_previous_value(
        self, this_context, name, previous, rejected, later
    ):
        failing = _RaisesEveryTimeObserver()
        self.this_space.address_change_notifier.add_observer(failing)

        with pytest.raises(_BadValueError):
            setattr(self.this_space, name, rejected)

        assert getattr(self.this_space, name) == previous
