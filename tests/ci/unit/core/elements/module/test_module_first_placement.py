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
"""
First placement of a module (start address None -> placed) must leave the
RegisterMap size and every following module correct, whatever path inserted
the module. Expected values are computed independently of the library as a
contiguous layout: each module occupies span * instances memory units starting
where the previous module ended.
"""

import pytest

import registermap
from registermap import RegisterMap
from registermap.core.elements.module import Module
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection

from .mocks import MockPreviousModule


def expected_layout(specs, base=0):
    """Return ([(base, [instance bases], end)], total span)."""
    modules = []
    cursor = base
    for span, instances in specs:
        bases = [cursor + i * span for i in range(instances)]
        end = cursor + span * instances - 1
        modules.append((cursor, bases, end))
        cursor += span * instances
    return modules, cursor - base


def add_span_register(module, name, span):
    """Give the module one register spanning `span` memory units (if > 0)."""
    if span > 0:
        register = module.add_register(name + "_r")
        register.add_field(name + "_f", (0, 8 * span - 1))


def add_module(this_map, name, span, instances=1, instances_first=False):
    module = this_map.add_module(name)
    if instances_first and instances != 1:
        module["instances"] = instances
    add_span_register(module, name, span)
    if (not instances_first) and instances != 1:
        module["instances"] = instances
    return module


def actual_layout(modules):
    """Return [(base, [instance bases], end)] read from the modules."""
    return [
        (m.base_address, m.instance_base_addresses, m.end_address)
        for m in modules
    ]


def build_map(specs, base=None):
    this_map = RegisterMap()
    if base is not None:
        this_map.memory.base_address = base
    for index, (span, instances) in enumerate(specs):
        add_module(this_map, "m{0}".format(index), span, instances)
    return this_map


def assert_map_matches(this_map, specs, base=0):
    expected, total = expected_layout(specs, base)
    modules = list(this_map["modules"].values())
    assert len(expected) == len(modules)
    assert expected == actual_layout(modules)
    assert total == this_map.span_memory_units


SPEC_SETS = {
    "single": [(2, 1)],
    "two": [(2, 1), (3, 1)],
    "multi_then_single": [(2, 3), (1, 1)],
    "single_then_multi": [(1, 1), (2, 3), (4, 1)],
    "zero_single": [(0, 1)],
    "zero_multi": [(0, 4)],
    "zero_multi_between": [(2, 1), (0, 3), (3, 2)],
    "zero_first_then_real": [(0, 2), (2, 2)],
    "multi_zero_multi": [(1, 2), (0, 2), (1, 2)],
    "multi_zero_single": [(2, 2), (0, 2), (1, 1)],
    "zero_multi_then_multi": [(0, 3), (2, 2)],
    "multi_zero_four_multi": [(2, 2), (0, 4), (1, 3)],
    "two_zero_spans": [(0, 2), (0, 2)],
}

CHAIN_SPEC_NAMES = [
    "two",
    "multi_then_single",
    "zero_first_then_real",
    "multi_zero_single",
    "zero_multi_between",
]

ROUNDTRIP_SPEC_NAMES = [
    "two",
    "zero_multi_then_multi",
    "multi_zero_four_multi",
    "two_zero_spans",
    "multi_zero_multi",
]


class TestRegisterMapAddModule:
    @pytest.mark.parametrize("name", sorted(SPEC_SETS))
    @pytest.mark.parametrize("instances_first", [False, True])
    def test_build_in_order(self, name, instances_first):
        specs = SPEC_SETS[name]
        this_map = RegisterMap()
        for index, (span, instances) in enumerate(specs):
            add_module(
                this_map,
                "m{0}".format(index),
                span,
                instances,
                instances_first,
            )

        assert_map_matches(this_map, specs)

    def test_first_module_empty_no_instances_then_populated(self):
        this_map = RegisterMap()
        module = this_map.add_module("m0")
        assert 0 == this_map.span_memory_units
        assert [0] == module.instance_base_addresses

        r = module.add_register("r")
        r.add_field("f", (0, 15))

        assert_map_matches(this_map, [(2, 1)])

    def test_instances_set_before_any_register(self):
        this_map = RegisterMap()
        m0 = this_map.add_module("m0")
        m0["instances"] = 3
        assert_map_matches(this_map, [(0, 3)])

        m1 = this_map.add_module("m1")
        m1["instances"] = 2
        r = m1.add_register("r")
        r.add_field("f", (0, 7))
        assert_map_matches(this_map, [(0, 3), (1, 2)])

        r0 = m0.add_register("r0")
        r0.add_field("f0", (0, 15))
        assert_map_matches(this_map, [(2, 3), (1, 2)])

    def test_registers_added_to_earlier_module_after_later_module_exists(self):
        this_map = RegisterMap()
        m0 = this_map.add_module("m0")
        add_module(this_map, "m1", 2, 2)
        add_module(this_map, "m2", 1, 1)
        assert_map_matches(this_map, [(0, 1), (2, 2), (1, 1)])

        r = m0.add_register("r0")
        r.add_field("f0", (0, 23))
        assert_map_matches(this_map, [(3, 1), (2, 2), (1, 1)])

        m0["instances"] = 2
        assert_map_matches(this_map, [(3, 2), (2, 2), (1, 1)])

    def test_instance_count_changes_between_zero_span_and_populated(self):
        this_map = RegisterMap()
        m0 = add_module(this_map, "m0", 0, 1)
        add_module(this_map, "m1", 2, 1)
        for count in (2, 3, 5, 2, 1, 4, 1):
            m0["instances"] = count
            assert_map_matches(this_map, [(0, count), (2, 1)])

    def test_add_module_after_instances_grown_zero_span(self):
        this_map = RegisterMap()
        m0 = this_map.add_module("m0")
        m0["instances"] = 2
        m1 = this_map.add_module("m1")
        m2 = this_map.add_module("m2")
        for m in (m1, m2):
            r = m.add_register(m["name"] + "r")
            r.add_field(m["name"] + "f", (0, 7))
        assert_map_matches(this_map, [(0, 2), (1, 1), (1, 1)])


class TestConstraintsBeforePlacedPredecessor:
    def test_fixed_address_set_on_first_module_before_registers(self):
        this_map = RegisterMap()
        m0 = this_map.add_module("m0")
        m0["constraints"]["fixedAddress"] = 0x10
        m0["instances"] = 2
        r = m0.add_register("r")
        r.add_field("f", (0, 15))
        m1 = add_module(this_map, "m1", 1, 1)

        assert [0x10, 0x12] == m0.instance_base_addresses
        assert 0x14 == m1.base_address
        # Map spans from base 0 to the end of the last module.
        assert 0x15 == this_map.span_memory_units

    def test_fixed_address_set_on_second_module_before_registers(self):
        this_map = RegisterMap()
        add_module(this_map, "m0", 2, 1)
        m1 = this_map.add_module("m1")
        m1["constraints"]["fixedAddress"] = 0x20
        m1["instances"] = 3
        r = m1.add_register("r")
        r.add_field("f", (0, 7))
        m2 = add_module(this_map, "m2", 1, 1)

        assert [0x20, 0x21, 0x22] == m1.instance_base_addresses
        assert 0x23 == m2.base_address
        assert 0x24 == this_map.span_memory_units

    def test_alignment_set_on_module_before_registers(self):
        this_map = RegisterMap()
        add_module(this_map, "m0", 3, 1)
        m1 = this_map.add_module("m1")
        m1["constraints"]["alignmentMemoryUnits"] = 4
        m1["instances"] = 2
        r = m1.add_register("r")
        r.add_field("f", (0, 23))
        m2 = add_module(this_map, "m2", 1, 1)

        # m0 occupies [0..2]; m1 aligns to 4; instance stride aligns to 4.
        assert [4, 8] == m1.instance_base_addresses
        assert 10 == m1.end_address
        assert 11 == m2.base_address
        assert 12 == this_map.span_memory_units

    def test_fixed_address_on_zero_span_module_with_instances(self):
        this_map = RegisterMap()
        add_module(this_map, "m0", 1, 1)
        m1 = this_map.add_module("m1")
        m1["constraints"]["fixedAddress"] = 8
        m1["instances"] = 2
        m2 = add_module(this_map, "m2", 2, 1)

        assert [8, 8] == m1.instance_base_addresses
        assert 8 == m2.base_address
        assert 10 == this_map.span_memory_units

    def test_fixed_address_set_after_following_modules_exist(self):
        this_map = RegisterMap()
        m0 = add_module(this_map, "m0", 2, 2)
        m1 = add_module(this_map, "m1", 1, 1)
        m0["constraints"]["fixedAddress"] = 0x30

        assert [0x30, 0x32] == m0.instance_base_addresses
        assert 0x34 == m1.base_address
        assert 0x35 == this_map.span_memory_units


class TestMemorySpaceBaseChange:
    def test_modules_added_after_base_change(self):
        specs = SPEC_SETS["multi_zero_single"]
        this_map = build_map(specs, base=0x100)

        assert_map_matches(this_map, specs, base=0x100)

    def test_base_change_after_modules_added(self):
        specs = SPEC_SETS["multi_zero_single"]
        this_map = build_map(specs)

        this_map.memory.base_address = 0x40

        assert_map_matches(this_map, specs, base=0x40)

    def test_module_added_after_base_change_on_populated_map(self):
        this_map = RegisterMap()
        add_module(this_map, "m0", 2, 1)
        this_map.memory.base_address = 0x10
        add_module(this_map, "m1", 0, 3)
        add_module(this_map, "m2", 1, 2)

        assert_map_matches(this_map, [(2, 1), (0, 3), (1, 2)], base=0x10)


class TestStandaloneModuleChains:
    @staticmethod
    def _module(name, span, instances, space, collection):
        module = Module(space, collection)
        module["name"] = name
        module["instances"] = instances
        add_span_register(module, name, span)
        return module

    @classmethod
    def _chain(cls, specs):
        space = MemoryConfiguration()
        collection = SetCollection()
        return [
            cls._module("m{0}".format(i), s, n, space, collection)
            for i, (s, n) in enumerate(specs)
        ]

    @pytest.mark.parametrize("name", CHAIN_SPEC_NAMES)
    def test_previous_element_attached_after_construction(self, name):
        specs = SPEC_SETS[name]
        modules = self._chain(specs)
        # Attach in forward order, last, after every module is fully built.
        previous = MockPreviousModule(end_address=0x0F)
        for module in modules:
            module.previous_element = previous
            previous = module

        expected, _ = expected_layout(specs, base=0x10)
        assert expected == actual_layout(modules)

    @pytest.mark.parametrize("name", CHAIN_SPEC_NAMES)
    def test_chain_attached_in_reverse_order(self, name):
        specs = SPEC_SETS[name]
        modules = self._chain(specs)
        # Link the tail first, so later modules have an unplaced predecessor.
        for index in range(len(modules) - 1, 0, -1):
            modules[index].previous_element = modules[index - 1]
        modules[0].previous_element = MockPreviousModule(end_address=0x0F)

        expected, _ = expected_layout(specs, base=0x10)
        assert expected == actual_layout(modules)

    def test_constraint_set_before_previous_attached(self):
        space = MemoryConfiguration()
        collection = SetCollection()
        m0 = self._module("m0", 2, 1, space, collection)
        m1 = self._module("m1", 1, 2, space, collection)
        m1["constraints"]["fixedAddress"] = 0x40
        m2 = self._module("m2", 1, 1, space, collection)

        m2.previous_element = m1
        m1.previous_element = m0
        m0.previous_element = MockPreviousModule(end_address=0x0F)

        assert 0x10 == m0.base_address
        assert [0x40, 0x41] == m1.instance_base_addresses
        assert 0x42 == m2.base_address

    def test_alignment_set_before_previous_attached(self):
        space = MemoryConfiguration()
        collection = SetCollection()
        m0 = self._module("m0", 3, 1, space, collection)
        m1 = self._module("m1", 3, 2, space, collection)
        m1["constraints"]["alignmentMemoryUnits"] = 4
        m2 = self._module("m2", 1, 1, space, collection)

        m2.previous_element = m1
        m1.previous_element = m0
        m0.previous_element = MockPreviousModule(end_address=0x0F)

        assert 0x10 == m0.base_address
        assert [0x14, 0x18] == m1.instance_base_addresses
        assert 0x1B == m2.base_address

    def test_registers_added_after_previous_attached(self):
        space = MemoryConfiguration()
        collection = SetCollection()
        m0 = Module(space, collection)
        m0["name"] = "m0"
        m1 = Module(space, collection)
        m1["name"] = "m1"
        m1.previous_element = m0
        m0.previous_element = MockPreviousModule(end_address=0x0F)
        m0["instances"] = 2
        m1["instances"] = 2

        assert [0x10, 0x10] == m0.instance_base_addresses
        assert [0x10, 0x10] == m1.instance_base_addresses

        r = m0.add_register("r")
        r.add_field("f", (0, 15))
        assert [0x10, 0x12] == m0.instance_base_addresses
        assert [0x14, 0x14] == m1.instance_base_addresses


def _load_from_yaml_data(source, tmp_path):
    return RegisterMap.from_yaml_data(source.to_yaml_data())


def _load_from_data(source, tmp_path):
    return RegisterMap.from_data(source.data)


def _load_from_file(source, tmp_path):
    path = str(tmp_path / "map.yml")
    registermap.save(path, source)
    return registermap.load(path)


LOADERS = {
    "from_yaml_data": _load_from_yaml_data,
    "from_data": _load_from_data,
    "file": _load_from_file,
}


class TestLoadFromData:
    @pytest.mark.parametrize("name", ROUNDTRIP_SPEC_NAMES)
    @pytest.mark.parametrize("loader", sorted(LOADERS))
    def test_roundtrip(self, loader, name, tmp_path):
        specs = SPEC_SETS[name]
        source = build_map(specs)
        assert_map_matches(source, specs)

        loaded = LOADERS[loader](source, tmp_path)

        assert_map_matches(loaded, specs)

    @pytest.mark.parametrize("name", ROUNDTRIP_SPEC_NAMES)
    def test_loaded_map_accepts_further_modules(self, name, tmp_path):
        specs = SPEC_SETS[name]
        loaded = _load_from_file(build_map(specs), tmp_path)

        add_module(loaded, "extra", 2, 2)

        assert_map_matches(loaded, specs + [(2, 2)])

    def test_loaded_map_instance_change_shifts_following(self, tmp_path):
        loaded = _load_from_file(build_map([(2, 1), (0, 2), (1, 1)]), tmp_path)

        list(loaded["modules"].values())[0]["instances"] = 3

        assert_map_matches(loaded, [(2, 3), (0, 2), (1, 1)])

    def test_loaded_map_with_fixed_address_and_alignment(self, tmp_path):
        source = RegisterMap()
        m0 = add_module(source, "m0", 2, 2)
        m0["constraints"]["fixedAddress"] = 0x20
        m1 = add_module(source, "m1", 3, 2)
        m1["constraints"]["alignmentMemoryUnits"] = 4
        add_module(source, "m2", 0, 3)
        add_module(source, "m3", 1, 1)
        path = str(tmp_path / "map.yml")
        registermap.save(path, source)

        for loaded in (
            registermap.load(path),
            RegisterMap.from_yaml_data(source.to_yaml_data()),
        ):
            modules = list(loaded["modules"].values())
            assert [0x20, 0x22] == modules[0].instance_base_addresses
            assert [0x24, 0x28] == modules[1].instance_base_addresses
            assert [0x2B] * 3 == modules[2].instance_base_addresses
            assert 0x2B == modules[3].base_address
            assert 0x2C == loaded.span_memory_units

    def test_loaded_nondefault_base_address(self, tmp_path):
        specs = SPEC_SETS["multi_zero_single"]

        loaded = _load_from_file(build_map(specs, base=0x80), tmp_path)

        assert_map_matches(loaded, specs, base=0x80)
