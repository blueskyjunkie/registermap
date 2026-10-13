# Copyright (c) 2026 Russell Smiley
#
# This file is part of registerMap.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.

import re

import pytest

from registermap.core._registermap import RegisterMap, load, save
from registermap.exceptions import ConstraintError

# A MemoryConfiguration setter whose observer ripple raises ConstraintError
# must be atomic: the previous value is restored, observers are re-notified so
# every element returns to its pre-set address/size, and the original
# exception propagates unchanged.

_PLACEMENT_PREFIX = (
    "Module address placement did not settle off a page register"
)
_FIXED_ADDRESS_PREFIX = (
    "Fixed address exceeded, 0x20 (current), 0x10 (constraint)"
)


def _build_map(address_bits, memory_unit_bits, page_size, module_count=1):
    this_map = RegisterMap()
    this_map.memory.memory_unit_bits = memory_unit_bits
    this_map.memory.address_bits = address_bits
    this_map.memory.page_size_memory_units = page_size
    modules = []
    for index in range(module_count):
        module = this_map.add_module("mod{0}".format(index))
        register = module.add_register("r")
        register.add_field("f", (0, 7))
        modules.append(module)
    return this_map, modules


def _snapshot(this_map, modules):
    memory = this_map.memory
    elements = []
    for module in modules:
        registers = []
        for name in module["registers"]:
            register = module["registers"][name]
            fields = [
                (field_name, register["fields"][field_name].size_bits)
                for field_name in register["fields"]
            ]
            registers.append(
                (
                    name,
                    register.start_address,
                    register.end_address,
                    register.size_memory_units,
                    register.size_bits,
                    register.offset,
                    fields,
                )
            )
        elements.append(
            (
                module.base_address,
                module.end_address,
                module.span_memory_units,
                module.assigned_memory_units,
                module.offset,
                registers,
            )
        )
    return {
        "memory": (
            memory.memory_unit_bits,
            memory.address_bits,
            memory.page_size_memory_units,
            memory.base_address,
            memory.maximum_memory_address,
        ),
        "elements": elements,
    }


def _assert_still_usable_and_round_trips(this_map, modules, tmp_path):
    expected = _snapshot(this_map, modules)

    new_module = this_map.add_module("extra_module")
    new_module.add_register("extra_reg").add_field("extra_f", (0, 7))
    modules[0].add_register("extra_reg_in_first").add_field("g", (0, 3))

    yaml_path = tmp_path / "map.yml"
    save(str(yaml_path), this_map)
    loaded = load(str(yaml_path))
    assert this_map.memory.address_bits == loaded.memory.address_bits
    assert this_map.memory.memory_unit_bits == loaded.memory.memory_unit_bits
    assert (
        this_map.memory.page_size_memory_units
        == loaded.memory.page_size_memory_units
    )
    assert this_map.memory.base_address == loaded.memory.base_address
    return expected, loaded


def _assert_round_trip_matches(this_map, tmp_path):
    yaml_path = tmp_path / "plain.yml"
    save(str(yaml_path), this_map)
    loaded = load(str(yaml_path))
    names = list(this_map["modules"])
    assert names == list(loaded["modules"])
    for name in names:
        original = this_map["modules"][name]
        reloaded = loaded["modules"][name]
        assert original.base_address == reloaded.base_address
        assert original.span_memory_units == reloaded.span_memory_units
    return loaded


def test_page_size_failure_restores_value_and_addresses(tmp_path):
    this_map, modules = _build_map(16, 8, 4)
    before = _snapshot(this_map, modules)

    with pytest.raises(ConstraintError, match=re.escape(_PLACEMENT_PREFIX)):
        this_map.memory.page_size_memory_units = 2

    assert 4 == this_map.memory.page_size_memory_units
    assert before == _snapshot(this_map, modules)

    this_map.memory.page_size_memory_units = 8
    assert 8 == this_map.memory.page_size_memory_units
    this_map.memory.page_size_memory_units = 4
    assert before == _snapshot(this_map, modules)

    _assert_still_usable_and_round_trips(this_map, modules, tmp_path)
    assert 4 == this_map.memory.page_size_memory_units


def test_page_size_failure_restores_two_module_chain(tmp_path):
    this_map, modules = _build_map(16, 8, 4, module_count=2)
    before = _snapshot(this_map, modules)

    with pytest.raises(ConstraintError, match=re.escape(_PLACEMENT_PREFIX)):
        this_map.memory.page_size_memory_units = 2

    assert 4 == this_map.memory.page_size_memory_units
    assert before == _snapshot(this_map, modules)

    this_map.memory.page_size_memory_units = 8
    this_map.memory.page_size_memory_units = 4
    assert before == _snapshot(this_map, modules)

    _assert_still_usable_and_round_trips(this_map, modules, tmp_path)


def test_page_size_failure_round_trips_restored_state(tmp_path):
    this_map, modules = _build_map(16, 8, 4, module_count=2)

    with pytest.raises(ConstraintError):
        this_map.memory.page_size_memory_units = 2

    loaded = _assert_round_trip_matches(this_map, tmp_path)
    assert 4 == loaded.memory.page_size_memory_units


def test_address_bits_failure_restores_value_and_addresses(tmp_path):
    this_map, modules = _build_map(16, 8, 3)
    before = _snapshot(this_map, modules)
    assert 65536 == this_map.memory.maximum_memory_address

    with pytest.raises(ConstraintError, match=re.escape(_PLACEMENT_PREFIX)):
        this_map.memory.address_bits = 24

    assert 16 == this_map.memory.address_bits
    assert 65536 == this_map.memory.maximum_memory_address
    assert before == _snapshot(this_map, modules)

    this_map.memory.address_bits = 8
    assert 8 == this_map.memory.address_bits
    this_map.memory.address_bits = 16
    assert before == _snapshot(this_map, modules)

    _assert_still_usable_and_round_trips(this_map, modules, tmp_path)
    assert 16 == this_map.memory.address_bits


def test_address_bits_failure_round_trips_restored_state(tmp_path):
    this_map, _ = _build_map(16, 8, 3)

    with pytest.raises(ConstraintError):
        this_map.memory.address_bits = 24

    loaded = _assert_round_trip_matches(this_map, tmp_path)
    assert 16 == loaded.memory.address_bits


def test_memory_unit_bits_failure_restores_value_and_addresses(tmp_path):
    this_map, modules = _build_map(24, 16, 3)
    before = _snapshot(this_map, modules)

    with pytest.raises(ConstraintError, match=re.escape(_PLACEMENT_PREFIX)):
        this_map.memory.memory_unit_bits = 8

    assert 16 == this_map.memory.memory_unit_bits
    assert before == _snapshot(this_map, modules)

    this_map.memory.memory_unit_bits = 32
    assert 32 == this_map.memory.memory_unit_bits
    this_map.memory.memory_unit_bits = 16
    assert before == _snapshot(this_map, modules)

    _assert_still_usable_and_round_trips(this_map, modules, tmp_path)
    assert 16 == this_map.memory.memory_unit_bits


def test_memory_unit_bits_failure_round_trips_restored_state(tmp_path):
    this_map, _ = _build_map(24, 16, 3)

    with pytest.raises(ConstraintError):
        this_map.memory.memory_unit_bits = 8

    loaded = _assert_round_trip_matches(this_map, tmp_path)
    assert 16 == loaded.memory.memory_unit_bits


def _build_fixed_address_map():
    this_map = RegisterMap()
    this_map.memory.memory_unit_bits = 8
    this_map.memory.address_bits = 16
    module = this_map.add_module("mod")
    module.add_register("r").add_field("f", (0, 7))
    module["constraints"]["fixedAddress"] = 0x10
    return this_map, [module]


def test_base_address_failure_restores_value_and_addresses(tmp_path):
    this_map, modules = _build_fixed_address_map()
    before = _snapshot(this_map, modules)
    assert 0x10 == modules[0].base_address

    with pytest.raises(ConstraintError, match=re.escape(_FIXED_ADDRESS_PREFIX)):
        this_map.memory.base_address = 0x20

    assert 0 == this_map.memory.base_address
    assert before == _snapshot(this_map, modules)

    this_map.memory.base_address = 0x8
    assert 0x8 == this_map.memory.base_address
    this_map.memory.base_address = 0
    assert before == _snapshot(this_map, modules)

    _assert_still_usable_and_round_trips(this_map, modules, tmp_path)
    assert 0 == this_map.memory.base_address


def test_base_address_failure_round_trips_restored_state(tmp_path):
    this_map, modules = _build_fixed_address_map()

    with pytest.raises(ConstraintError):
        this_map.memory.base_address = 0x20

    loaded = _assert_round_trip_matches(this_map, tmp_path)
    assert 0 == loaded.memory.base_address
    assert 0x10 == loaded["modules"]["mod"].base_address
