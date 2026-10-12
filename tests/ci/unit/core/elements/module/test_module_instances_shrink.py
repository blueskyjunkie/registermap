#
# Copyright 2026 Russell Smiley
#
# This file is part of registermap.
#
# registermap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registermap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#

import gc
import weakref

import pytest

from registermap import RegisterMap
from registermap.core.elements.module import Module
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection
from tests.ci.unit.core.elements.mock_observer import MockObserver

from .mocks import MockPreviousModule


class TestModuleInstancesShrink:
    @pytest.fixture()
    def this_context(self):
        self.previous_module = MockPreviousModule(end_address=0x10)

        self.size_observer = MockObserver()
        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)
        self.under_test["name"] = "module"

        self.under_test.size_change_notifier.add_observer(self.size_observer)

        self.under_test.previous_element = self.previous_module

        r1 = self.under_test.add_register("r1")
        r1.add_field("r1f1", (2, 4))
        r1.add_field("r1f2", (5, 7))

        r2 = self.under_test.add_register("r2")
        r2.add_field("r2f1", (2, 9))
        r2.add_field("r2f2", (13, 18))

        self.single_instance_span = self.under_test.span_memory_units

    def test_shrink_to_single_instance(self, this_context):
        self.under_test["instances"] = 3

        self.under_test["instances"] = 1

        assert 1 == self.under_test["instances"]
        assert 1 == len(self.under_test.instance_base_addresses)
        assert self.single_instance_span == self.under_test.span_memory_units

    def test_shrink_keeps_ascending_remaining_addresses(self, this_context):
        self.under_test["instances"] = 4

        self.under_test["instances"] = 2

        base = self.under_test.base_address
        assert [
            base,
            base + self.single_instance_span,
        ] == self.under_test.instance_base_addresses

    def test_following_module_moves_back_after_shrink(self, this_context):
        m2 = Module(self.test_space, self.set_collection)
        m2["name"] = "m2"
        m2.previous_element = self.under_test

        self.under_test["instances"] = 3
        assert 0x11 + 3 * self.single_instance_span == m2.base_address

        self.under_test["instances"] = 1

        assert 0x11 + self.single_instance_span == m2.base_address

    def test_following_register_map_module_moves_back_after_shrink(self):
        register_map = RegisterMap()
        m1 = register_map.add_module("m1")
        r1 = m1.add_register("r1")
        r1.add_field("r1f1", (0, 7))
        m2 = register_map.add_module("m2")

        single_instance_span = m1.span_memory_units
        m1_base = m1.base_address

        m1["instances"] = 3
        assert m1_base + 3 * single_instance_span == m2.base_address

        m1["instances"] = 1

        assert m1_base + single_instance_span == m2.base_address

    def test_shrink_notifies_size_observers_once(self, this_context):
        self.under_test["instances"] = 3
        count_before = self.size_observer.update_count

        self.under_test["instances"] = 1

        assert count_before + 1 == self.size_observer.update_count

    def test_grow_after_shrink(self, this_context):
        self.under_test["instances"] = 1
        self.under_test["instances"] = 3
        self.under_test["instances"] = 2
        self.under_test["instances"] = 4

        base = self.under_test.base_address
        span = self.single_instance_span

        assert 4 == self.under_test["instances"]
        assert [
            base,
            base + span,
            base + 2 * span,
            base + 3 * span,
        ] == self.under_test.instance_base_addresses

    def test_yaml_round_trip_preserves_shrunk_instances(self):
        register_map = RegisterMap()
        module = register_map.add_module("m1")
        r1 = module.add_register("r1")
        r1.add_field("r1f1", (0, 7))

        module["instances"] = 3
        module["instances"] = 1

        loaded = RegisterMap.from_yaml_data(register_map.to_yaml_data())

        assert 1 == loaded["modules"]["m1"]["instances"]


class TestModuleInstancesShrinkObserverLeak:
    @pytest.fixture()
    def this_context(self):
        self.previous_module = MockPreviousModule(end_address=0x10)

        self.set_collection = SetCollection()
        self.test_space = MemoryConfiguration()
        self.under_test = Module(self.test_space, self.set_collection)
        self.under_test["name"] = "module"
        self.under_test.previous_element = self.previous_module

        r1 = self.under_test.add_register("r1")
        r1.add_field("r1f1", (2, 4))

    def test_removed_instance_elements_are_released_on_shrink(
        self, this_context
    ):
        # Instance elements are not exposed by the public API (only their
        # start addresses are), so reach the private element dict by its
        # name-mangled attribute, solely to take weak references to the
        # elements about to be dropped. A removed element that is still
        # registered as an observer of the module's shared instance size
        # object stays reachable, so its weakref survives gc.collect().
        element_map = self.under_test._Module__element
        dropped = []

        for _ in range(20):
            self.under_test["instances"] = 5
            dropped.extend(weakref.ref(element_map[x]) for x in range(1, 5))
            self.under_test["instances"] = 1

        gc.collect()

        alive = [ref for ref in dropped if ref() is not None]
        assert 0 == len(alive)
