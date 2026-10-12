# Copyright (c) 2026 Russell Smiley
#
# This file is part of registerMap.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.

import re

import pytest

from registermap.core._registermap import RegisterMap, load, save
from registermap.exceptions import ConfigurationError


def _build_map(memory_unit_bits, depth):
    """
    depth 0: element-free map; 1: module; 2: module+register+field.
    """
    this_map = RegisterMap()
    this_map.memory.memory_unit_bits = memory_unit_bits
    if depth >= 1:
        module = this_map.add_module("mod")
    if depth >= 2:
        register = module.add_register("reg")
        register.add_field("f1", (0, 0))
    return this_map


def _save_with_raw_bits(tmp_path, depth, raw_bits):
    yaml_path = tmp_path / "map.yml"
    save(str(yaml_path), _build_map(8, depth))
    text = yaml_path.read_text()
    assert "memoryUnitBits: 8" in text
    yaml_path.write_text(
        text.replace(
            "memoryUnitBits: 8", "memoryUnitBits: {0}".format(raw_bits)
        )
    )
    return yaml_path


@pytest.mark.parametrize("depth", [0, 1, 2])
@pytest.mark.parametrize("memory_unit_bits", [0, -8])
def test_load_rejects_non_positive_memory_unit_bits(
    memory_unit_bits, depth, tmp_path
):
    yaml_path = _save_with_raw_bits(tmp_path, depth, memory_unit_bits)
    expected = "Memory unit bits must be at least 1, not {0}".format(
        memory_unit_bits
    )

    with pytest.raises(ConfigurationError, match=re.escape(expected)):
        load(str(yaml_path))


@pytest.mark.parametrize("depth", [0, 1, 2])
@pytest.mark.parametrize(
    "raw_scalar, coerced",
    [
        ('"0"', 0),
        ("0.0", 0),
        ('"-8"', -8),
        ("-8.0", -8),
    ],
)
def test_load_rejects_quoted_or_float_non_positive_memory_unit_bits(
    raw_scalar, coerced, depth, tmp_path
):
    yaml_path = _save_with_raw_bits(tmp_path, depth, raw_scalar)
    expected = "Memory unit bits must be at least 1, not {0}".format(coerced)

    with pytest.raises(ConfigurationError, match=re.escape(expected)):
        load(str(yaml_path))


@pytest.mark.parametrize("memory_unit_bits", [1, 8, 12, 16, 32])
def test_load_accepts_and_round_trips_valid_memory_unit_bits(
    memory_unit_bits, tmp_path
):
    first_path = tmp_path / "first.yml"
    second_path = tmp_path / "second.yml"
    save(str(first_path), _build_map(memory_unit_bits, 2))

    loaded = load(str(first_path))
    save(str(second_path), loaded)
    reloaded = load(str(second_path))

    assert memory_unit_bits == loaded.memory.memory_unit_bits
    assert memory_unit_bits == reloaded.memory.memory_unit_bits
