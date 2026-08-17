"""
Unit test Module class
"""
#
# Copyright 2016 Russell Smiley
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

from registermap.core.elements.module import Module
from registermap.core.elements.module._parameters import RegistersParameter
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection
from registermap.exceptions import ConstraintError
from tests.ci.unit.core.elements.mock_observer import MockObserver

from .common import CommonModuleInterfaceTests
from .mocks import MockPreviousModule

log = logging.getLogger(__name__)


class TestFirstRegister:
    @pytest.fixture()
    def this_context(self):
        pass

    def test_get_end_address_property(self, this_context):
        expected_value = 0x10
        first_register = RegistersParameter.FirstRegister(
            end_address=expected_value
        )
        assert expected_value == first_register.end_address

    def test_set_end_address_property(self, this_context):
        expected_value = 0x10
        first_register = RegistersParameter.FirstRegister(end_address=0x20)
        assert first_register.end_address != expected_value

        first_register.end_address = expected_value

        assert expected_value == first_register.end_address


class TestModule:
    @pytest.fixture()
    def this_context(self):
        self.observer = MockObserver()
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)
        self.under_test["name"] = "module"

        self.under_test.size_change_notifier.add_observer(self.observer)
        self.under_test.address_change_notifier.add_observer(self.observer)

    def test_default_memory(self, this_context):
        assert 8 == self.under_test.memory.memory_unit_bits

        assert self.under_test.base_address is None
        assert self.under_test.end_address is None
        assert self.under_test.previous_element is None
        assert 0 == self.under_test.span_memory_units
        assert 0 == self.under_test.assigned_memory_units

    def test_add_single_register(self, this_context):
        assert 8 == self.under_test.memory.memory_unit_bits

        r = self.under_test.add_register("r1")

        assert self.under_test.base_address is None
        assert self.under_test.end_address is None
        assert self.under_test.previous_element is None
        assert 0 == self.under_test.span_memory_units
        assert 1 == self.under_test.assigned_memory_units
        assert "module.r1" == r.canonical_id

    def test_review_address_change_empty_module(self, this_context):
        under_test = Module(self.test_space, self.set_collection)

        assert 0 == len(under_test["registers"])

        # No exceptions should be thrown
        under_test.review_address_change()

        assert under_test.base_address is None

    def test_review_address_change_empty_module_from_yaml(self, this_context):
        under_test = Module(self.test_space, self.set_collection)

        assert 0 == len(under_test["registers"])

        yaml_data = under_test.to_yaml_data()
        generated_module = Module.from_yaml_data(
            yaml_data, self.test_space, self.set_collection
        )

        # No exceptions should be thrown
        generated_module.review_address_change()

        assert generated_module.base_address is None


class TestModuleWithPreviousModule:
    @pytest.fixture()
    def this_context(self):
        self.previous_module = MockPreviousModule(end_address=0x10)
        self.observer = MockObserver()
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)

        self.under_test.previous_element = self.previous_module

        self.under_test.size_change_notifier.add_observer(self.observer)
        self.under_test.address_change_notifier.add_observer(self.observer)

    def test_default_memory(self, this_context):
        assert 8 == self.under_test.memory.memory_unit_bits

        assert (
            self.previous_module.end_address + 1
        ) == self.under_test.base_address
        # size 0 implies the end address of the module must be "before" the base
        # address.
        assert (self.under_test.base_address - 1) == self.under_test.end_address
        assert 0 == self.under_test.span_memory_units
        assert 0 == self.under_test.assigned_memory_units

    def test_add_single_register(self, this_context):
        assert 8 == self.under_test.memory.memory_unit_bits

        self.under_test.add_register("r1")

        assert (
            self.previous_module.end_address + 1
        ) == self.under_test.base_address
        # size 1 implies the end address of the module must be the same as the
        # base address.
        assert self.under_test.base_address == self.under_test.end_address
        assert 1 == self.under_test.span_memory_units
        assert 1 == self.under_test.assigned_memory_units


class TestModuleConstraints(CommonModuleInterfaceTests.TestModuleConstraints):
    def construct_instance_under_test(self):
        under_test = Module(self.mock_memory, self.mock_set_collection)
        self.mock_observer = MockObserver()

        under_test.size_change_notifier.add_observer(self.mock_observer)
        under_test.address_change_notifier.add_observer(self.mock_observer)

        return under_test

    def test_add_register_over_fixed_size_raises(self, this_context):
        assert 0 == self.under_test.span_memory_units
        assert 0 == self.under_test.assigned_memory_units
        assert 8 == self.mock_memory.memory_unit_bits

        self.mock_previous_element.end_address = 0x10

        self.under_test["constraints"]["fixedSizeMemoryUnits"] = 3

        r1 = self.under_test.add_register("r1")
        r1.add_field("f1", [0, 10], (0, 10))
        self.under_test.add_register("r2")

        assert 3 == self.under_test.span_memory_units

        with pytest.raises(ConstraintError, match="^Fixed size exceeded"):
            # A register has a size of one memory unit even if it has no bit
            # fields. So adding a third register must exceed the size limit
            self.under_test.add_register("r3")


class TestModuleDescription:
    @pytest.fixture()
    def this_context(self):
        self.observer = MockObserver()
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)

        self.under_test.size_change_notifier.add_observer(self.observer)
        self.under_test.address_change_notifier.add_observer(self.observer)

    def test_default_value(self, this_context):
        assert "" == self.under_test["description"]


class TestModuleNameParameter(
    CommonModuleInterfaceTests.TestModuleNameParameter
):
    def construct_instance_under_test(self):
        under_test = Module(self.mock_memory, self.set_collection)

        self.observer = MockObserver()
        under_test.size_change_notifier.add_observer(self.observer)
        under_test.address_change_notifier.add_observer(self.observer)

        return under_test


class TestModuleOffsetProperty(
    CommonModuleInterfaceTests.TestModuleOffsetProperty
):
    def construct_instance_under_test(self):
        under_test = Module(self.mock_memory, self.set_collection)

        under_test.add_register("r1")

        return under_test


class TestModulePageRegisterInteraction:
    @pytest.fixture()
    def this_context(self):
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)

        self.previous_module = MockPreviousModule(end_address=0)
        self.under_test.previous_element = self.previous_module

    def test_module_on_page_register(self, this_context):
        self.test_space.address_bits = 32
        assert 8 == self.test_space.memory_unit_bits

        self.previous_module.end_address = 0x27B

        log.debug(
            "Mock previous module end address: "
            + hex(self.previous_module.end_address)
        )
        assert 0x27B == self.previous_module.end_address
        log.debug(
            "Test module start address no page size: "
            + hex(self.under_test.base_address)
        )
        log.debug(
            "Test module end address no page size: "
            + hex(self.under_test.end_address)
        )
        assert 0x27C == self.under_test.base_address

        self.test_space.page_size_memory_units = 0x80
        log.debug(
            "Test module start address page size {0}: {1}".format(
                hex(self.test_space.page_size_memory_units),
                hex(self.under_test.base_address),
            )
        )
        log.debug(
            "Test module end address page size {0}: {1}".format(
                hex(self.test_space.page_size_memory_units),
                hex(self.under_test.end_address),
            )
        )
        assert 0x280 == self.under_test.base_address


class TestModulePreviousModule(
    CommonModuleInterfaceTests.TestModulePreviousElementProperty
):
    def construct_instance_under_test(self):
        under_test = Module(self.mock_memory, self.set_collection)

        self.observer = MockObserver()
        under_test.size_change_notifier.add_observer(self.observer)
        under_test.address_change_notifier.add_observer(self.observer)

        return under_test


class TestModuleSizePreviousConcreteAddresses:
    # Module size is the number of memory units spanned by registers from the
    # lowest memory unit to the highest memory unit. - If a module has a fixed
    # address then the lowest memory unit is always the fixed address. - If a
    # page size is specified, then register addresses must miss paging registers
    # (a fixed address on a page register must raise).
    @pytest.fixture()
    def this_context(self):
        self.observer = MockObserver()
        self.previous_module = MockPreviousModule(end_address=0x10)
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)

        self.under_test.previous_element = self.previous_module

        self.under_test.size_change_notifier.add_observer(self.observer)
        self.under_test.address_change_notifier.add_observer(self.observer)

    def test_default_value(self, this_context):
        assert 0 == self.under_test.span_memory_units
        assert 0 == self.under_test.assigned_memory_units

    def test_contiguous_registers(self, this_context):
        assert 0 == self.under_test.span_memory_units
        assert 0 == self.under_test.assigned_memory_units
        assert 8 == self.test_space.memory_unit_bits

        r1 = self.under_test.add_register("r1")
        assert 1 == self.under_test.span_memory_units
        assert 1 == self.under_test.assigned_memory_units

        r1.add_field("f1", [0, 10], [0, 10])
        assert 2 == self.under_test.span_memory_units
        assert 2 == self.under_test.assigned_memory_units

        self.under_test.add_register("r2")

        assert 3 == self.under_test.span_memory_units
        assert 3 == self.under_test.assigned_memory_units

    def test_discontiguous_registers(self, this_context):
        assert 0 == self.under_test.span_memory_units
        assert 0 == self.under_test.assigned_memory_units
        assert 8 == self.test_space.memory_unit_bits
        assert (
            self.previous_module.end_address + 1
        ) == self.under_test.base_address

        r1 = self.under_test.add_register("r1")
        r1.add_field("f1", [0, 10], (0, 10))
        assert 2 == self.under_test.span_memory_units
        assert 2 == self.under_test.assigned_memory_units

        r2 = self.under_test.add_register("r2")
        assert 1 == r2.size_memory_units
        assert 3 == self.under_test.span_memory_units
        assert 3 == self.under_test.assigned_memory_units

        expected_address = 0x15
        r2["constraints"]["fixedAddress"] = expected_address

        assert r2.start_address == expected_address
        assert (
            expected_address - self.under_test.base_address + 1
        ) == self.under_test.span_memory_units
        assert 3 == self.under_test.assigned_memory_units

    def test_discontiguous_registers_with_multiunit_register(
        self, this_context
    ):
        assert 0 == self.under_test.span_memory_units
        assert 0 == self.under_test.assigned_memory_units
        assert 8 == self.test_space.memory_unit_bits
        assert (
            self.previous_module.end_address + 1
        ) == self.under_test.base_address

        self.under_test.add_register("r1")
        assert 1 == self.under_test.span_memory_units

        r2 = self.under_test.add_register("r2")
        r2.add_field("f1", [0, 10], (0, 10))
        assert 2 == r2.size_memory_units
        assert 3 == self.under_test.span_memory_units
        assert 3 == self.under_test.assigned_memory_units

        expected_address = 0x15
        r2["constraints"]["fixedAddress"] = expected_address

        assert expected_address == r2.start_address
        assert 6 == self.under_test.span_memory_units
        assert 3 == self.under_test.assigned_memory_units


class TestModuleSizePreviousNoneAddresses:
    @pytest.fixture()
    def this_context(self):
        self.observer = MockObserver()
        self.previous_module = MockPreviousModule(end_address=None)
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)

        self.under_test.previous_element = self.previous_module

        self.under_test.size_change_notifier.add_observer(self.observer)
        self.under_test.address_change_notifier.add_observer(self.observer)

    def test_discontiguous_registers(self, this_context):
        assert 0 == self.under_test.span_memory_units
        assert 0 == self.under_test.assigned_memory_units
        assert 8 == self.test_space.memory_unit_bits
        assert self.under_test.base_address is None

        r1 = self.under_test.add_register("r1")
        r1.add_field("f1", [0, 10], (0, 10))
        assert 0 == self.under_test.span_memory_units
        assert 2 == self.under_test.assigned_memory_units

        r2 = self.under_test.add_register("r2")
        assert 1 == r2.size_memory_units
        assert 0 == self.under_test.span_memory_units
        assert 3 == self.under_test.assigned_memory_units

        expected_address = 0x15
        r2["constraints"]["fixedAddress"] = expected_address

        assert r2.start_address == expected_address
        assert 0 == self.under_test.span_memory_units
        assert 3 == self.under_test.assigned_memory_units


class TestModuleSpanPreviousAddressChange:
    @pytest.fixture()
    def this_context(self):
        self.previous_module = MockPreviousModule(end_address=0x0)
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)

        self.under_test.previous_element = self.previous_module

        self.observer = MockObserver()
        self.under_test.size_change_notifier.add_observer(self.observer)
        self.under_test.address_change_notifier.add_observer(self.observer)

    def test_span_after_previous_address_change(self, this_context):
        r1 = self.under_test.add_register("r1")
        r1["constraints"]["fixedAddress"] = 0x15

        self.previous_module.end_address = 0x10
        # Because of the fixedAddress constraint on the register, the module
        # span is implicitly a function of the base address and the fixed
        # address constraint.
        assert 0x11 == self.under_test.base_address
        assert 5 == self.under_test.span_memory_units
