# Copyright 2016 Russell Smiley
#
# This file is part of registermap.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

import logging

import pytest

from registermap.core._registermap import (
    ConfigurationError,
    Module,
    RegisterMap,
)

log = logging.getLogger(__name__)


@pytest.fixture()
def map_under_test() -> RegisterMap:
    return RegisterMap()


class TestDefaultModuleInstantiation:
    def test_default_values(self, map_under_test):
        assert map_under_test.span_memory_units is None
        assert map_under_test.assigned_memory_units == 0


class TestBaseAddress:
    def test_default_base_address(self, map_under_test):
        expected_base_address = 0
        actual_base_address = map_under_test.memory.base_address

        assert isinstance(actual_base_address, int)
        assert actual_base_address == expected_base_address

    def test_set_base_address_good_value(self, map_under_test):
        expected_base_address = 25

        # Don't test with the default value
        assert expected_base_address != map_under_test.memory.base_address

        map_under_test.memory.base_address = expected_base_address
        actual_base_address = map_under_test.memory.base_address

        assert actual_base_address == expected_base_address


class TestMemoryAddress:
    def test_default_memory_address_bits(self, map_under_test):
        actual_memory_address_bits = map_under_test.memory.address_bits

        assert actual_memory_address_bits is None

    def test_set_good_value(self, map_under_test):
        expected_memory_address_bits = 20

        assert (
            expected_memory_address_bits != map_under_test.memory.address_bits
        )

        map_under_test.memory.address_bits = expected_memory_address_bits
        actual_memory_address_bits = map_under_test.memory.address_bits

        assert actual_memory_address_bits == expected_memory_address_bits


class TestMemoryUnit:
    def test_default_memory_unit_bits(self, map_under_test):
        expected_memory_unit_bits = 8
        actual_memory_unit_bits = map_under_test.memory.memory_unit_bits

        assert isinstance(actual_memory_unit_bits, int)
        assert actual_memory_unit_bits == expected_memory_unit_bits


class TestPageSize:
    def test_default_page_size(self, map_under_test):
        actual_page_size = map_under_test.memory.page_size_memory_units

        assert actual_page_size is None

    def test_page_size_assignment(self, map_under_test):
        expected_page_size = 128

        map_under_test.memory.address_bits = 20
        assert (
            map_under_test.memory.page_size_memory_units != expected_page_size
        )

        map_under_test.memory.page_size_memory_units = expected_page_size
        actual_page_size = map_under_test.memory.page_size_memory_units

        assert actual_page_size == expected_page_size


class TestRegisterMapModules:
    def test_default_modules(self, map_under_test):
        assert isinstance(map_under_test["modules"], dict)
        assert len(map_under_test["modules"]) == 0


class TestAddModule:
    def test_add_single_module(self, map_under_test):
        assert map_under_test.span_memory_units is None
        assert 0 == map_under_test.assigned_memory_units
        assert 0 == len(map_under_test["modules"])

        new_module = map_under_test.add_module("m1")

        assert 0 == map_under_test.span_memory_units
        assert 0 == map_under_test.assigned_memory_units
        assert 1 == len(map_under_test["modules"])
        assert isinstance(new_module, Module)

        assert new_module.base_address == map_under_test.memory.base_address

    def test_add_duplicate_module_name_raises(self, map_under_test):
        assert map_under_test.span_memory_units is None
        assert 0 == map_under_test.assigned_memory_units
        assert 0 == len(map_under_test["modules"])

        map_under_test.add_module("m1")

        with pytest.raises(
            ConfigurationError,
            match="^Created module names must be unique within a register map",
        ):
            map_under_test.add_module("m1")


class TestModuleAddresses:
    def test_base_address_update(self, map_under_test):
        assert map_under_test.span_memory_units is None
        assert 0 == map_under_test.assigned_memory_units
        assert 0 == len(map_under_test["modules"])

        m1 = map_under_test.add_module("m1")
        assert 0 == map_under_test.span_memory_units
        assert 0 == map_under_test.assigned_memory_units
        assert 1 == len(map_under_test["modules"])
        assert map_under_test.memory.base_address == m1.base_address

        r1 = m1.add_register("r1")
        assert 1 == map_under_test.span_memory_units
        assert 1 == map_under_test.assigned_memory_units
        assert 1 == len(map_under_test["modules"])
        assert map_under_test.memory.base_address == r1.start_address

        map_under_test.memory.base_address = 0x10

        # Existing register and module must reflect the base address change.
        assert map_under_test.memory.base_address == m1.base_address
        assert map_under_test.memory.base_address == r1.start_address

    def test_module_sequential_addresses(self, map_under_test):
        assert map_under_test.span_memory_units is None
        assert 0 == map_under_test.assigned_memory_units
        assert 0 == len(map_under_test["modules"])

        m1 = map_under_test.add_module("m1")
        assert 0 == map_under_test.span_memory_units
        assert 0 == map_under_test.assigned_memory_units
        assert 1 == len(map_under_test["modules"])
        assert map_under_test.memory.base_address == m1.base_address

        r1 = m1.add_register("r1")
        assert 1 == map_under_test.span_memory_units
        assert 1 == map_under_test.assigned_memory_units
        assert 1 == len(map_under_test["modules"])
        assert map_under_test.memory.base_address == r1.start_address

        m2 = map_under_test.add_module("m2")
        r2 = m2.add_register("r2")

        map_under_test.memory.base_address = 0x10

        # Existing registers and modules must reflect the base address change.
        assert map_under_test.memory.base_address == m1.base_address
        assert map_under_test.memory.base_address == r1.start_address
        assert (map_under_test.memory.base_address + 1) == m2.base_address
        assert (map_under_test.memory.base_address + 1) == r2.start_address

    def test_assigned_count(self, map_under_test):
        assert 8 == map_under_test.memory.memory_unit_bits
        assert map_under_test.span_memory_units is None
        assert 0 == map_under_test.assigned_memory_units
        assert 0 == len(map_under_test["modules"])

        m1 = map_under_test.add_module("m1")
        r1 = m1.add_register("r1")
        m2 = map_under_test.add_module("m2")
        r2 = m2.add_register("r2")
        r2.add_field("f2", [3, 10], (3, 10))
        r2["constraints"]["fixedAddress"] = 0x15

        log.debug("m1 address before base assigment: " + hex(m1.base_address))
        log.debug("m2 address before base assigment: " + hex(m2.base_address))
        log.debug("r1 address before base assigment: " + hex(r1.start_address))
        log.debug("r2 address before base assigment: " + hex(r2.start_address))

        assert 3 == map_under_test.assigned_memory_units
        assert 23 == map_under_test.span_memory_units

        log.debug("register map base address assignment")
        map_under_test.memory.base_address = 0x10

        log.debug("m1 address after base assigment: " + hex(m1.base_address))
        log.debug("m2 address after base assigment: " + hex(m2.base_address))
        log.debug("r1 address after base assigment: " + hex(r1.start_address))
        log.debug("r2 address after base assigment: " + hex(r2.start_address))

        assert 1 == m1.span_memory_units
        assert 6 == m2.span_memory_units

        expected_register_map_span = m1.span_memory_units + m2.span_memory_units

        assert 3 == map_under_test.assigned_memory_units
        assert expected_register_map_span == map_under_test.span_memory_units


class TestElementLookup:
    """RegisterMap wires its "element" parameter with the RegisterMap's own
    set_collection so that elements can be found by canonical ID. There is no
    public accessor for it, so these tests reach into the private
    ``__data`` dict directly.
    """

    def test_module_found_by_canonical_id(self, map_under_test):
        new_module = map_under_test.add_module("m1")

        element_parameter = map_under_test._RegisterMap__data["element"]
        found = element_parameter[new_module.canonical_id]

        assert found is new_module

    def test_unknown_id_returns_none(self, map_under_test):
        map_under_test.add_module("m1")

        element_parameter = map_under_test._RegisterMap__data["element"]
        found = element_parameter["not-an-element"]

        assert found is None


class TestStructuredNameInterleaving:
    """Modules and global fields draw from one shared, interleaved
    structured_name counter (specs/features/
    006-legacy-layer-structured-name-wiring/, `005` FR-2). This mirrors
    `005`'s own cross-class interleaving test
    (tests/ci/unit/core/io_model/test_registermap.py), one layer up, at the
    legacy public API (RegisterMap.add_module / Module.addRegister /
    Register.addField) instead of io_model.RegisterMap.load.
    """

    def test_module_field_module_assigned_in_sequence(self, map_under_test):
        module1 = map_under_test.add_module("module1")
        register1 = module1.add_register("register1")
        field = register1.add_field("myGlobalField", [7, 0], is_global=True)
        module2 = map_under_test.add_module("module2")

        assert str(module1.structured_name) == "m0"
        assert str(field.structured_name) == "m1"
        assert str(module2.structured_name) == "m2"
        assert map_under_test.set_collection.next_module_global_field_index == 3
