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
from registermap.exporter import main

LANGUAGES = ["c", "c++", "rust", "svd"]


def _make_map(memory_unit_bits):
    this_map = RegisterMap()
    this_map.memory.memory_unit_bits = memory_unit_bits
    module = this_map.add_module("mod")
    register = module.add_register("reg")
    register.add_field("f1", (0, 3))
    return this_map


def _run_export(memory_unit_bits, language, tmp_path):
    yaml_path = tmp_path / "map.yml"
    output_directory = tmp_path / "out"
    output_directory.mkdir()
    save(str(yaml_path), _make_map(memory_unit_bits))

    def run():
        main(["-n", "myMap", str(yaml_path), language, str(output_directory)])

    return run, output_directory


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("memory_unit_bits", [8, 16, 32])
def test_byte_multiple_memory_unit_bits_exports(
    memory_unit_bits, language, tmp_path
):
    run, output_directory = _run_export(memory_unit_bits, language, tmp_path)

    run()

    assert any(output_directory.rglob("*"))


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("memory_unit_bits", [4, 12])
def test_non_byte_multiple_memory_unit_bits_is_rejected(
    memory_unit_bits, language, tmp_path
):
    run, output_directory = _run_export(memory_unit_bits, language, tmp_path)
    expected = (
        "{0} export requires memory_unit_bits to be a positive multiple "
        "of 8 "
        "(byte-addressed output); got memory_unit_bits={1}."
    ).format(language, memory_unit_bits)

    with pytest.raises(ConfigurationError, match=re.escape(expected)):
        run()

    assert [] == list(output_directory.iterdir())


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("memory_unit_bits", [0, -8])
def test_non_positive_memory_unit_bits_is_rejected(
    memory_unit_bits, language, tmp_path
):
    # YAML load bypasses the memory_unit_bits setter's lower bound. Only an
    # element-free map survives load with these values (modules/fields
    # raise ZeroDivisionError/RuntimeError during load), so use one.
    yaml_path = tmp_path / "map.yml"
    output_directory = tmp_path / "out"
    output_directory.mkdir()
    save(str(yaml_path), RegisterMap())
    yaml_path.write_text(
        yaml_path.read_text().replace(
            "memoryUnitBits: 8", "memoryUnitBits: {0}".format(memory_unit_bits)
        )
    )
    expected = (
        "{0} export requires memory_unit_bits to be a positive multiple "
        "of 8 "
        "(byte-addressed output); got memory_unit_bits={1}."
    ).format(language, memory_unit_bits)

    with pytest.raises(ConfigurationError, match=re.escape(expected)):
        main(["-n", "myMap", str(yaml_path), language, str(output_directory)])

    assert [] == list(output_directory.iterdir())


def test_non_byte_multiple_memory_unit_bits_yaml_round_trips(tmp_path):
    yaml_path = tmp_path / "map.yml"
    save(str(yaml_path), _make_map(12))

    reloaded = load(str(yaml_path))

    assert 12 == reloaded.memory.memory_unit_bits
