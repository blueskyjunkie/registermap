# Copyright (c) 2026 Russell Smiley
#
# This file is part of registerMap.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.

import re
import typing

import pytest

from registermap.core._registermap import load, save
from registermap.exceptions import ConstraintError
from tests.ci.integration._atomic_helpers import (
    build_two_module_map,
    memory_observer_counts,
)

# ConstraintTable.__setitem__ must be atomic: when the new constraint is
# rejected (own validation or the observer ripple raises ConstraintError) the
# previous entry is restored (or the key removed if it was absent), observers
# are re-notified so every element returns to its pre-set address/size, the
# original exception propagates unchanged, and constraints_change_notifier does
# not fire.

_KEYS = ("alignmentMemoryUnits", "fixedAddress", "fixedSizeMemoryUnits")


def _constraints(target):
    return target["constraints"]


def _constraint_state(target):
    table = _constraints(target)
    state = {}
    for key in _KEYS:
        try:
            state[key] = table[key]
        except ConstraintError:
            state[key] = "ABSENT"
    return state


def _snapshot(this_map, modules):
    elements = []
    for module in modules:
        registers = []
        for name in module["registers"]:
            register = module["registers"][name]
            registers.append(
                (
                    name,
                    register.start_address,
                    register.end_address,
                    register.size_memory_units,
                    register.size_bits,
                    _constraint_state(register),
                )
            )
        elements.append(
            (
                module.base_address,
                module.end_address,
                module.span_memory_units,
                _constraint_state(module),
                registers,
            )
        )
    return elements


# Each row: id, setup(modules), target(modules) -> element, key, bad value,
# expected message, previous stored value (None -> key absent before), a
# valid follow-up value for the same key.
class _Case(typing.NamedTuple):
    setup: typing.Callable
    target: typing.Callable
    key: str
    bad: int
    message: str
    previous: typing.Optional[int]
    valid: int


def _noop(modules):
    pass


def _m1_fixed_0x10(modules):
    modules[1]["constraints"]["fixedAddress"] = 0x10


def _m0_fixed_0x10(modules):
    modules[0]["constraints"]["fixedAddress"] = 0x10


def _m1_fixed_4(modules):
    modules[1]["constraints"]["fixedAddress"] = 0x4


def _m0_fixed_size_4(modules):
    modules[0]["constraints"]["fixedSizeMemoryUnits"] = 4


def _r_wide(modules):
    modules[0]["registers"]["r"].add_field("wide", (8, 15))


def _r2_fixed_0x10(modules):
    modules[0]["registers"]["r2"]["constraints"]["fixedAddress"] = 0x10


def _r(modules):
    return modules[0]["registers"]["r"]


def _r2(modules):
    return modules[0]["registers"]["r2"]


_CASES = {
    "module_fixed_size_too_small": _Case(
        _noop,
        lambda m: m[0],
        "fixedSizeMemoryUnits",
        1,
        "Fixed size exceeded, 2 (current), 1 (constraint)",
        None,
        4,
    ),
    "module_fixed_address_overlaps_previous": _Case(
        _noop,
        lambda m: m[1],
        "fixedAddress",
        0,
        "Fixed address exceeded, 0x2 (current), 0x0 (constraint)",
        None,
        0x10,
    ),
    "module_fixed_address_pushes_past_next_fixed": _Case(
        _m1_fixed_0x10,
        lambda m: m[0],
        "fixedAddress",
        0x20,
        "Fixed address exceeded, 0x22 (current), 0x10 (constraint)",
        None,
        0x8,
    ),
    "module_alignment_conflicts_fixed_address": _Case(
        _m0_fixed_0x10,
        lambda m: m[0],
        "alignmentMemoryUnits",
        3,
        "Address constraints conflict",
        None,
        4,
    ),
    "module_alignment_conflicts_next_fixed": _Case(
        _m1_fixed_4,
        lambda m: m[1],
        "alignmentMemoryUnits",
        8,
        "Address constraints conflict",
        None,
        2,
    ),
    "module_replace_valid_fixed_size_restores_previous": _Case(
        _m0_fixed_size_4,
        lambda m: m[0],
        "fixedSizeMemoryUnits",
        1,
        "Fixed size exceeded, 2 (current), 1 (constraint)",
        4,
        8,
    ),
    "register_fixed_size_zero": _Case(
        _noop,
        _r,
        "fixedSizeMemoryUnits",
        0,
        "Fixed size exceeded, 1 (current), 0 (constraint)",
        None,
        2,
    ),
    "register_fixed_size_too_small": _Case(
        _r_wide,
        _r,
        "fixedSizeMemoryUnits",
        1,
        "Fixed size exceeded, 2 (current), 1 (constraint)",
        None,
        2,
    ),
    "register_fixed_address_pushes_past_next_module_fixed": _Case(
        _m1_fixed_0x10,
        _r2,
        "fixedAddress",
        0x30,
        "Fixed address exceeded, 0x31 (current), 0x10 (constraint)",
        None,
        0x8,
    ),
    "register_alignment_conflicts_fixed_address": _Case(
        _r2_fixed_0x10,
        _r2,
        "alignmentMemoryUnits",
        3,
        "Address constraints conflict",
        None,
        4,
    ),
    "register_fixed_address_overlaps_previous": _Case(
        _noop,
        _r2,
        "fixedAddress",
        0,
        "Fixed address exceeded, 0x1 (current), 0x0 (constraint)",
        None,
        0x4,
    ),
}


class _Counter:
    def __init__(self):
        self.count = 0

    def update(self, observable, arguments):
        self.count += 1


class _Attempt(typing.NamedTuple):
    this_map: typing.Any
    modules: typing.Any
    case: _Case
    before: typing.Any
    before_yaml: typing.Any
    before_round_trip_yaml: typing.Any
    error: typing.Optional[BaseException]
    notifications: int
    observers_before: typing.Tuple[int, int]
    observers_after: typing.Tuple[int, int]


@pytest.fixture(params=sorted(_CASES))
def attempt(request, tmp_path):
    case = _CASES[request.param]
    this_map, modules = build_two_module_map()
    case.setup(modules)
    before = _snapshot(this_map, modules)
    before_yaml = this_map.to_yaml_data()
    # Baseline is a reload: Register.add_field growth does not ripple to the
    # module (separate known bug), so the live yaml can hold stale addresses.
    baseline_path = tmp_path / "before.yml"
    save(str(baseline_path), this_map)
    before_round_trip_yaml = load(str(baseline_path)).to_yaml_data()

    counter = _Counter()
    table = _constraints(case.target(modules))
    table.constraints_change_notifier.add_observer(counter)

    observers_before = memory_observer_counts(this_map)
    error = None
    try:
        table[case.key] = case.bad
    except ConstraintError as e:
        error = e
    return _Attempt(
        this_map,
        modules,
        case,
        before,
        before_yaml,
        before_round_trip_yaml,
        error,
        counter.count,
        observers_before,
        memory_observer_counts(this_map),
    )


def test_original_exception_propagates(attempt):
    assert attempt.error is not None, "setter did not raise"
    assert re.search(re.escape(attempt.case.message), str(attempt.error))


def test_rejected_value_not_stored(attempt):
    case = attempt.case
    table = _constraints(case.target(attempt.modules))
    if case.previous is None:
        with pytest.raises(ConstraintError, match="Constraint not applied"):
            table[case.key]
    else:
        assert case.previous == table[case.key]


def test_addresses_and_sizes_equal_pre_attempt(attempt):
    assert attempt.before == _snapshot(attempt.this_map, attempt.modules)


def test_to_yaml_data_succeeds_and_equals_pre_attempt(attempt):
    assert attempt.before_yaml == attempt.this_map.to_yaml_data()


def test_save_load_round_trip_equals_pre_attempt(attempt, tmp_path):
    yaml_path = tmp_path / "map.yml"
    save(str(yaml_path), attempt.this_map)
    loaded = load(str(yaml_path))
    assert attempt.before_round_trip_yaml == loaded.to_yaml_data()


def test_failed_set_does_not_fire_constraints_change_notifier(attempt):
    assert 0 == attempt.notifications


def test_rejected_set_leaves_no_ghost_observers(attempt):
    assert attempt.observers_before == attempt.observers_after


def test_map_still_usable_after_failed_set(attempt):
    this_map = attempt.this_map
    first = attempt.modules[0]
    first.add_register("extra_reg_in_first").add_field("g", (0, 3))
    # Appending a module after this point must not move earlier modules.
    untouched_before = _snapshot(this_map, [attempt.modules[1]])
    new_module = this_map.add_module("extra_module")
    new_module.add_register("extra_reg").add_field("extra_f", (0, 7))

    assert "extra_module" in this_map["modules"]
    assert "extra_reg" in new_module["registers"]
    assert "extra_reg_in_first" in first["registers"]
    assert "extra_f" in new_module["registers"]["extra_reg"]["fields"]
    assert untouched_before == _snapshot(this_map, [attempt.modules[1]])
    this_map.to_yaml_data()


def test_subsequent_valid_set_of_same_kind_works(attempt):
    case = attempt.case
    table = _constraints(case.target(attempt.modules))
    table[case.key] = case.valid
    assert case.valid == table[case.key]
    # The map must remain saveable after the valid mutation.
    attempt.this_map.to_yaml_data()


@pytest.mark.parametrize("case_name", sorted(_CASES))
def test_valid_set_notifies_once_and_map_stays_consistent(case_name, tmp_path):
    case = _CASES[case_name]
    this_map, modules = build_two_module_map()
    case.setup(modules)
    table = _constraints(case.target(modules))
    counter = _Counter()
    table.constraints_change_notifier.add_observer(counter)

    table[case.key] = case.valid

    assert 1 == counter.count
    assert case.valid == table[case.key]
    # The post-set map saves and reloads to a stable representation.
    first_path = tmp_path / "first.yml"
    save(str(first_path), this_map)
    reloaded = load(str(first_path))
    second_path = tmp_path / "second.yml"
    save(str(second_path), reloaded)
    assert reloaded.to_yaml_data() == load(str(second_path)).to_yaml_data()


# Constructor-level rejection: the constraint ctor attaches its observer before
# validating the value, so even a ctor that raises must not leave a ghost.
_CTOR_CASES = {
    "module_fixed_address_negative": (
        lambda m: m[0],
        "fixedAddress",
        -1,
        ConstraintError,
    ),
    "module_alignment_zero": (
        lambda m: m[0],
        "alignmentMemoryUnits",
        0,
        ConstraintError,
    ),
    "register_fixed_size_negative": (
        _r,
        "fixedSizeMemoryUnits",
        -1,
        ConstraintError,
    ),
}


@pytest.mark.parametrize("case_name", sorted(_CTOR_CASES))
def test_constructor_rejection_leaves_no_ghost_observers(case_name):
    target, key, bad, exception_type = _CTOR_CASES[case_name]
    this_map, modules = build_two_module_map()
    table = _constraints(target(modules))
    before = memory_observer_counts(this_map)

    with pytest.raises(exception_type):
        table[key] = bad

    assert before == memory_observer_counts(this_map)
    with pytest.raises(ConstraintError, match="Constraint not applied"):
        table[key]
