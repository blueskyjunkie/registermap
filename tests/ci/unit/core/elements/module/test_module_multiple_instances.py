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

    def test_instance_change_notifies_observers(self, this_context):
        assert 4 == self.size_observer.update_count
        assert 1 == self.address_observer.update_count

        size_count_before = self.size_observer.update_count
        address_count_before = self.address_observer.update_count

        self.under_test["instances"] = 10

        assert 40 == self.under_test.span_memory_units

        # Changing instances 1 -> 10 grows the span, so the end address moves
        # and a chained module must be told exactly once. The module's start
        # address does not move, so address observers are not notified.
        assert size_count_before + 1 == self.size_observer.update_count
        assert address_count_before == self.address_observer.update_count


class TestModuleInstancesFollowingModule:
    def test_following_module_base_address_follows_instances_change(self):
        previous_module = MockPreviousModule(end_address=0x10)
        set_collection = SetCollection()
        test_space = MemoryConfiguration()

        module = Module(test_space, set_collection)
        module["name"] = "m1"
        module.previous_element = previous_module

        r1 = module.add_register("r1")
        r1.add_field("r1f1", (2, 4))
        r1.add_field("r1f2", (5, 7))
        r2 = module.add_register("r2")
        r2.add_field("r2f1", (2, 9))
        r2.add_field("r2f2", (13, 18))

        m2 = Module(test_space, set_collection)
        m2["name"] = "m2"
        m2.previous_element = module

        # m1 starts at 0x11 and spans 4 units, so m2 starts at 0x15.
        assert 0x11 == module.base_address
        assert 4 == module.span_memory_units
        assert 0x15 == m2.base_address

        module["instances"] = 10

        # m1 now spans 10 * 4 = 40 units, 0x11..0x38, so m2 starts at 0x39.
        assert 0x39 == m2.base_address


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


class TestStandalonePlacementDoesNotNotifySize:
    def test_previous_end_becoming_known_does_not_notify_size_observers(self):
        # Deliberate rule: the first placement (None -> placed) of a footprint
        # is not an end-address move that the module notifies; the owning
        # container re-reviews its size when it inserts the module. A module
        # with no registers has an unchanged (zero) span, so only that rule
        # applies here.
        previous_module = MockPreviousModule(end_address=None)
        module = Module(MemoryConfiguration(), SetCollection())
        module["name"] = "module"
        module.previous_element = previous_module

        observer = MockObserver()
        module.size_change_notifier.add_observer(observer)
        count_before = observer.update_count

        previous_module.end_address = 0x10

        assert count_before == observer.update_count
