#
# Copyright 2018 Russell Smiley
#
# This file is part of registerMap.
#
# registerMap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registerMap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
#

import pytest

from registermap import RegisterMap
from registermap.core.elements.module import Module
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection
from tests.ci.unit.core.elements.mock_observer import MockObserver

from .mocks import MockPreviousModule


class TestModuleMultipleInstances:
    @pytest.fixture()
    def this_context(self):
        self.previous_module = MockPreviousModule(end_address=0x10)

        self.size_observer = MockObserver()
        self.address_observer = MockObserver()
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)
        self.under_test["name"] = "module"

        self.under_test.size_change_notifier.add_observer(self.size_observer)
        self.under_test.address_change_notifier.add_observer(
            self.address_observer
        )

        self.under_test.previous_element = self.previous_module

        r1 = self.under_test.add_register("r1")

        r1.add_field("r1f1", (2, 4))
        r1.add_field("r1f2", (5, 7))

        r2 = self.under_test.add_register("r2")

        r2.add_field("r2f1", (2, 9))
        r2.add_field("r2f2", (13, 18))

    def test_single_instance_span(self, this_context):
        assert 1 == self.under_test["instances"]

        expected_size = 4

        assert expected_size == self.under_test.span_memory_units

    def test_multiple_instance_continuous_span(self, this_context):
        # Module in the series are immediately adjacent to each other.
        assert 1 == self.under_test["instances"]

        single_instance_size = self.under_test.span_memory_units

        self.under_test["instances"] = 4
        assert 4 == self.under_test["instances"]

        expected_multiple_instance_size = (
            self.under_test["instances"] * single_instance_size
        )

        assert (
            expected_multiple_instance_size == self.under_test.span_memory_units
        )

    @pytest.mark.xfail(
        strict=True,
        reason=(
            "Real defect: changing `instances` grows span_memory_units (4 -> "
            "40) but Module.review_size_change only notifies when the "
            "single-instance size changes, so size/address observers (and "
            "the following module's base_address) are not updated."
        ),
    )
    def test_instance_change_notifies_observers(self, this_context):
        assert 4 == self.size_observer.update_count
        assert 1 == self.address_observer.update_count

        self.under_test["instances"] = 10

        assert 5 == self.size_observer.update_count
        assert 2 == self.address_observer.update_count


class TestModuleInstanceAddresses:
    @pytest.fixture()
    def this_context(self):
        self.previous_module = MockPreviousModule(end_address=0x10)

        self.observer = MockObserver()
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)
        self.under_test["name"] = "m1"

        self.under_test.size_change_notifier.add_observer(self.observer)
        self.under_test.address_change_notifier.add_observer(self.observer)

        self.under_test.previous_element = self.previous_module

        self.m2 = Module(self.test_space, self.set_collection)
        self.m2.previous_element = self.under_test

    def test_default_multiple_instance_address(self, this_context):
        """
        Since a module has no size until registers are added, changing the
        number of instances consumes doesn't change the addresses.
        """
        assert 0x11 == self.under_test.base_address
        assert 0x11 == self.m2.base_address

        self.under_test["instances"] = 4

        assert 0x11 == self.under_test.base_address
        assert 0x11 == self.m2.base_address


class TestModuleInstancesSetBeforeRegisters:
    def test_instances_set_on_empty_module_in_register_map(self):
        register_map = RegisterMap()
        module = register_map.add_module("m1")

        module["instances"] = 3

        r1 = module.add_register("r1")
        r1.add_field("r1f1", (0, 7))

        base = module.base_address
        single_instance_span = module.span_memory_units // 3

        assert [
            base,
            base + single_instance_span,
            base + 2 * single_instance_span,
        ] == module.instance_base_addresses
        assert 3 * single_instance_span == register_map.span_memory_units

    def test_zero_span_instances_realized_before_following_module(self):
        register_map = RegisterMap()
        module = register_map.add_module("m1")

        module["instances"] = 3

        # Adding a following module re-reviews the register map size, which
        # reads the end address of every module.
        register_map.add_module("m2")

        assert None not in module.instance_base_addresses


class TestModuleInstancesConstraints:
    @pytest.fixture()
    def this_context(self):
        self.mock_previous_module = MockPreviousModule(end_address=0x10)

        self.observer = MockObserver()
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)
        self.under_test["name"] = "module"

        self.under_test.size_change_notifier.add_observer(self.observer)
        self.under_test.address_change_notifier.add_observer(self.observer)

        self.under_test.previous_element = self.mock_previous_module

        r1 = self.under_test.add_register("r1")

        r1.add_field("r1f1", (2, 4))
        r1.add_field("r1f2", (5, 7))

        r2 = self.under_test.add_register("r2")

        r2.add_field("r2f1", (2, 10))

        assert 3 == self.under_test.span_memory_units

    def test_alignment_constrained_instances_span(self, this_context):
        assert 0x10 == self.mock_previous_module.end_address

        # Prior to instances or alignment the span is the size of a single
        # module.
        assert 3 == self.under_test.span_memory_units

        number_instances = 4

        # Applying instances and the size is the instance multiple of the single
        # module size.

        self.under_test["instances"] = number_instances

        assert 12 == self.under_test.span_memory_units

        alignment = 4

        self.under_test["constraints"]["alignmentMemoryUnits"] = alignment

        # 15 = (3 * 4 [span caused by alignment]) + 3 [last instance span]
        expected_instances_span = 15
        assert expected_instances_span == self.under_test.span_memory_units

    def test_fixed_size_constrained_instances_span(self, this_context):
        expected_module_size = 10
        number_instances = 4

        self.under_test["constraints"]["fixedSizeMemoryUnits"] = (
            expected_module_size
        )

        assert expected_module_size == self.under_test.span_memory_units

        self.under_test["instances"] = number_instances

        expected_instances_span = expected_module_size * number_instances
        assert expected_instances_span == self.under_test.span_memory_units

    def test_fixed_size_and_alignment_instances_span(self, this_context):
        number_instances = 4
        expected_module_size = 5

        self.under_test["constraints"]["alignmentMemoryUnits"] = 4
        self.under_test["constraints"]["fixedSizeMemoryUnits"] = (
            expected_module_size
        )

        # Expect 8 memory units to be consumed by each module in the series,
        # except the last module. The next module could start at the next
        # available memory unit, unless it also has an alignment constraint
        # (which would be sensible, but not necessary).

        assert expected_module_size == self.under_test.span_memory_units

        self.under_test["instances"] = number_instances

        expected_instances_span = (
            8 * (number_instances - 1) + expected_module_size
        )
        assert expected_instances_span == self.under_test.span_memory_units
