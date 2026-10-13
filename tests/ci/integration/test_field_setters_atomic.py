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
from registermap.exceptions import ConfigurationError
from tests.ci.integration._atomic_helpers import build_two_module_map

# Field.__setitem__ must be atomic: when the new value is rejected (legacy
# Parameter validation or the pydantic FieldData reset_value-vs-size
# cross-field validation raises ConfigurationError) the legacy Parameter, the
# pydantic mirror (Field.data) and the size bookkeeping all keep their
# pre-attempt values, the original exception propagates unchanged, the map
# stays saveable, and size_change_notifier does not fire.


def _target(modules):
    return modules[0]["registers"]["r"]["fields"]["f"]


def _field_state(field):
    return {
        "size_item": field["size"],
        "size_bits": field.size_bits,
        "data": field.data.model_dump(),
        "core": dict(field.core_parameters),
        "user": dict(field.user_parameters),
    }


def _snapshot(modules):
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
                    tuple(
                        (fname, register["fields"][fname].size_bits)
                        for fname in register["fields"]
                    ),
                )
            )
        elements.append(
            (
                module.base_address,
                module.end_address,
                module.span_memory_units,
                registers,
            )
        )
    return elements


class _Case(typing.NamedTuple):
    setup: typing.Tuple[typing.Tuple[str, typing.Any], ...]
    key: str
    bad: typing.Any
    exc_type: type
    message: str
    valid: typing.Any


_STR_MSG = "Must be a string, not "

_CASES = {
    # --- size shrunk below an existing resetValue: pydantic cross-field
    # validation fires AFTER the legacy Parameter was already written.
    "size_below_reset_value_0xff_to_4": _Case(
        (("resetValue", 0xFF),),
        "size",
        4,
        ConfigurationError,
        "reset value cannot exceed field capacity (15)",
        8,
    ),
    "size_below_reset_value_0x1f_to_4": _Case(
        (("resetValue", 0x1F),),
        "size",
        4,
        ConfigurationError,
        "reset value cannot exceed field capacity (15)",
        5,
    ),
    "size_below_reset_value_0xff_to_7": _Case(
        (("resetValue", 0xFF),),
        "size",
        7,
        ConfigurationError,
        "reset value cannot exceed field capacity (127)",
        8,
    ),
    # --- rejected cleanly by the legacy Parameter before any write
    # (regression guards for the same code path).
    "reset_value_exceeds_size": _Case(
        (("size", 4),),
        "resetValue",
        0xFF,
        ConfigurationError,
        "Reset value cannot exceed number of bits of field, "
        "15 maximum, 255 specified",
        0xF,
    ),
    "reset_value_negative": _Case(
        (),
        "resetValue",
        -1,
        ConfigurationError,
        "Must be a positive int, not -1",
        5,
    ),
    "reset_value_str": _Case(
        (),
        "resetValue",
        "x",
        ConfigurationError,
        "Must be an int, not x",
        5,
    ),
    "reset_value_float": _Case(
        (),
        "resetValue",
        1.5,
        ConfigurationError,
        "Must be an int, not 1.5",
        5,
    ),
    "reset_value_none": _Case(
        (),
        "resetValue",
        None,
        ConfigurationError,
        "Must be an int, not None",
        5,
    ),
    "size_negative": _Case(
        (),
        "size",
        -1,
        ConfigurationError,
        "Size must be positive int, -1",
        4,
    ),
    "size_str": _Case(
        (),
        "size",
        "4",
        ConfigurationError,
        "Size must be positive int, 4",
        4,
    ),
    "size_float": _Case(
        (),
        "size",
        4.0,
        ConfigurationError,
        "Size must be positive int, 4.0",
        4,
    ),
    "size_none": _Case(
        (),
        "size",
        None,
        ConfigurationError,
        "Size must be positive int, None",
        4,
    ),
    "name_int": _Case(
        (),
        "name",
        5,
        ConfigurationError,
        _STR_MSG + "<class 'int'>",
        "renamed",
    ),
    "name_none": _Case(
        (),
        "name",
        None,
        ConfigurationError,
        _STR_MSG + "<class 'NoneType'>",
        "renamed",
    ),
    "description_int": _Case(
        (),
        "description",
        5,
        ConfigurationError,
        _STR_MSG + "<class 'int'>",
        "some text",
    ),
    "description_list": _Case(
        (),
        "description",
        ["a"],
        ConfigurationError,
        _STR_MSG + "<class 'list'>",
        "some text",
    ),
    "summary_int": _Case(
        (),
        "summary",
        5,
        ConfigurationError,
        _STR_MSG + "<class 'int'>",
        "some text",
    ),
    "summary_none": _Case(
        (),
        "summary",
        None,
        ConfigurationError,
        _STR_MSG + "<class 'NoneType'>",
        "some text",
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
    field_before: typing.Any
    value_before: typing.Any
    snapshot_before: typing.Any
    yaml_before: typing.Any
    round_trip_yaml_before: typing.Any
    error: typing.Optional[BaseException]
    notifications: int


def _prepare(case):
    this_map, modules = build_two_module_map()
    field = _target(modules)
    for key, value in case.setup:
        field[key] = value
    return this_map, modules, field


@pytest.fixture(params=sorted(_CASES))
def attempt(request, tmp_path):
    case = _CASES[request.param]
    this_map, modules, field = _prepare(case)

    field_before = _field_state(field)
    value_before = field[case.key]
    snapshot_before = _snapshot(modules)
    yaml_before = this_map.to_yaml_data()
    # Baseline is a reload: Register.add_field growth does not ripple to the
    # module (separate known bug), so the live yaml can hold stale addresses.
    baseline_path = tmp_path / "before.yml"
    save(str(baseline_path), this_map)
    round_trip_yaml_before = load(str(baseline_path)).to_yaml_data()

    counter = _Counter()
    field.size_change_notifier.add_observer(counter)

    error = None
    try:
        field[case.key] = case.bad
    except ConfigurationError as e:
        error = e
    return _Attempt(
        this_map,
        modules,
        case,
        field_before,
        value_before,
        snapshot_before,
        yaml_before,
        round_trip_yaml_before,
        error,
        counter.count,
    )


def test_original_exception_propagates(attempt):
    assert attempt.error is not None, "setter did not raise"
    assert isinstance(attempt.error, attempt.case.exc_type)
    assert re.search(re.escape(attempt.case.message), str(attempt.error))


def test_rejected_value_not_stored(attempt):
    field = _target(attempt.modules)
    assert attempt.value_before == field[attempt.case.key]


def test_field_state_equals_pre_attempt(attempt):
    field = _target(attempt.modules)
    assert attempt.field_before == _field_state(field)


def test_addresses_and_spans_equal_pre_attempt(attempt):
    assert attempt.snapshot_before == _snapshot(attempt.modules)


def test_to_yaml_data_succeeds_and_equals_pre_attempt(attempt):
    assert attempt.yaml_before == attempt.this_map.to_yaml_data()


def test_save_load_round_trip_equals_pre_attempt(attempt, tmp_path):
    yaml_path = tmp_path / "map.yml"
    save(str(yaml_path), attempt.this_map)
    loaded = load(str(yaml_path))
    assert attempt.round_trip_yaml_before == loaded.to_yaml_data()


def test_failed_set_does_not_fire_size_change_notifier(attempt):
    assert 0 == attempt.notifications


def test_subsequent_valid_set_of_same_key_works(attempt):
    field = _target(attempt.modules)
    case = attempt.case

    field[case.key] = case.valid

    assert case.valid == field[case.key]
    assert case.valid == field.core_parameters[case.key]
    if case.key == "size":
        assert case.valid == field.size_bits
    # The map must remain saveable after the valid mutation.
    attempt.this_map.to_yaml_data()


@pytest.mark.parametrize(
    "case_name", sorted(k for k, c in _CASES.items() if c.key == "size")
)
def test_valid_size_set_notifies_once(case_name):
    case = _CASES[case_name]
    _, _, field = _prepare(case)
    counter = _Counter()
    field.size_change_notifier.add_observer(counter)

    field["size"] = case.valid

    assert 1 == counter.count
    assert case.valid == field.size_bits


class _RaisingObserver:
    def update(self, observable, arguments):
        raise ValueError("size observer rejected")


@pytest.mark.parametrize("key,value", [("size", 16)])
def test_size_observer_failure_restores_field(key, value):
    _, modules = build_two_module_map()
    field = _target(modules)
    before = _field_state(field)
    observer = _RaisingObserver()
    field.size_change_notifier.add_observer(observer)

    with pytest.raises(ValueError, match="size observer rejected"):
        field[key] = value

    field.size_change_notifier.remove_observer(observer)
    assert before == _field_state(field)
