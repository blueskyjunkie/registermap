# Copyright (c) 2026 Russell Smiley
#
# This file is part of registerMap.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.

import pytest

from registermap.core._registermap import load, save
from registermap.exceptions import ConfigurationError, ConstraintError
from tests.ci.integration._atomic_helpers import (
    build_two_module_map,
    memory_observer_counts,
)

# Module.add_register must be atomic: when the size ripple rejects the new
# register (e.g. it pushes a following module past its fixed address) the
# register, its name and its structured-name index are removed again, the
# original exception propagates, its observers are detached, and the map
# still saves and loads.


def _build_map():
    this_map, modules = build_two_module_map()
    modules[1]["constraints"]["fixedAddress"] = 2
    return this_map, modules


def _state(modules):
    return [
        (
            m.base_address,
            m.end_address,
            m.span_memory_units,
            list(m["registers"]),
        )
        for m in modules
    ]


def _observer_state(this_map, modules):
    last = modules[0]["registers"]["r2"]
    return (
        memory_observer_counts(this_map),
        len(last.size_change_notifier.observers),
        len(last.address_change_notifier.observers),
        len(modules[0].size_change_notifier.observers),
    )


def test_rejected_add_register_raises_original_error():
    _, modules = _build_map()

    with pytest.raises(ConstraintError):
        modules[0].add_register("r3").add_field("z", (0, 7))


def test_rejected_add_register_leaves_module_unchanged():
    _, modules = _build_map()
    before = _state(modules)

    with pytest.raises(ConstraintError):
        modules[0].add_register("r3")

    assert before == _state(modules)


def test_name_is_not_burned_after_rejection():
    _, modules = _build_map()

    with pytest.raises(ConstraintError):
        modules[0].add_register("r3")

    # Same rejection again, not "names must be unique".
    with pytest.raises(ConstraintError):
        modules[0].add_register("r3")


def test_map_saves_and_reloads_equal_after_rejection(tmp_path):
    this_map, modules = _build_map()
    before = this_map.to_yaml_data()

    with pytest.raises(ConstraintError):
        modules[0].add_register("r3")

    path = tmp_path / "map.yml"
    save(str(path), this_map)
    assert before == this_map.to_yaml_data() == load(str(path)).to_yaml_data()


def test_valid_add_register_still_works_after_rejection():
    _, modules = _build_map()
    with pytest.raises(ConstraintError):
        modules[0].add_register("r3")

    modules[1]["constraints"]["fixedAddress"] = 8
    modules[0].add_register("r3").add_field("z", (0, 7))

    assert "r3" in modules[0]["registers"]


def test_rejected_register_leaves_no_observers():
    this_map, modules = _build_map()
    before = _observer_state(this_map, modules)

    with pytest.raises(ConstraintError):
        modules[0].add_register("r3")

    assert before == _observer_state(this_map, modules)


def test_previous_last_register_moves_module_end_after_rejection():
    _, modules = _build_map()
    with pytest.raises(ConstraintError):
        modules[0].add_register("r3")
    modules[1]["constraints"]["fixedAddress"] = 8

    # Growing the first register moves "r2", the last register again, to
    # address 2; the module must follow it.
    modules[0]["registers"]["r"].add_field("wide", (8, 15))

    assert modules[0]["registers"]["r2"].start_address == 2
    assert (modules[0].end_address, modules[0].span_memory_units) == (2, 3)


def test_duplicate_name_rejection_keeps_existing_register_and_observers():
    this_map, modules = _build_map()
    existing = modules[0]["registers"]["r"]
    before = _observer_state(this_map, modules)

    with pytest.raises(ConfigurationError, match="must be unique"):
        modules[0].add_register("r")

    assert existing is modules[0]["registers"]["r"]
    assert before == _observer_state(this_map, modules)


@pytest.mark.parametrize("bad_name", [123, b"x"])
def test_rejected_register_name_leaves_no_observers(bad_name):
    this_map, modules = _build_map()
    before = _observer_state(this_map, modules)

    with pytest.raises(ConfigurationError):
        modules[0].add_register(bad_name)

    assert before == _observer_state(this_map, modules)
