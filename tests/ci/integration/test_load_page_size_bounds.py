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

_REJECTION_PREFIX = "Bad page size, "

# A bad page size is rejected with ConfigurationError at model validation,
# before any module placement, so rejection is observable at every depth.
# Without that validation a placement ConstraintError
# (Module.__place_address) would surface at depth 1 and 2 instead.
_REJECTION_DEPTHS = [0, 1, 2]


def _build_map(depth, address_bits, memory_unit_bits, page_size):
    """
    depth 0: element-free map; 1: module; 2: module+register+field.

    Callers must pass a combination that is valid under the page size
    invariant; invalid combinations are produced by editing the saved YAML.
    """
    this_map = RegisterMap()
    this_map.memory.memory_unit_bits = memory_unit_bits
    this_map.memory.address_bits = address_bits
    this_map.memory.page_size_memory_units = page_size
    if depth >= 1:
        module = this_map.add_module("mod")
    if depth >= 2:
        register = module.add_register("reg")
        register.add_field("f1", (0, 0))
    return this_map


def _save_with_replacements(tmp_path, this_map, replacements):
    yaml_path = tmp_path / "map.yml"
    save(str(yaml_path), this_map)
    text = yaml_path.read_text()
    for old, new in replacements:
        assert old in text
        text = text.replace(old, new)
    yaml_path.write_text(text)
    return yaml_path


def _expect_rejected(yaml_path):
    with pytest.raises(ConfigurationError, match=re.escape(_REJECTION_PREFIX)):
        load(str(yaml_path))


def _assert_round_trips_identically(first_path, tmp_path):
    second_path = tmp_path / "second.yml"
    third_path = tmp_path / "third.yml"

    loaded = load(str(first_path))
    save(str(second_path), loaded)
    reloaded = load(str(second_path))
    save(str(third_path), reloaded)

    assert second_path.read_text() == third_path.read_text()
    return loaded, reloaded


@pytest.mark.parametrize("depth", _REJECTION_DEPTHS)
def test_load_rejects_page_size_below_address_width(depth, tmp_path):
    yaml_path = _save_with_replacements(
        tmp_path,
        _build_map(depth, 16, 8, 256),
        [("pageSizeMemoryUnits: 256", "pageSizeMemoryUnits: 1")],
    )
    _expect_rejected(yaml_path)


@pytest.mark.parametrize("depth", _REJECTION_DEPTHS)
def test_load_rejects_address_bits_increase_beyond_page_size(depth, tmp_path):
    # ceil(8 / 8) = 1 <= 2 valid; ceil(24 / 8) = 3 > 2 invalid.
    yaml_path = _save_with_replacements(
        tmp_path,
        _build_map(depth, 8, 8, 2),
        [("addressBits: 8", "addressBits: 24")],
    )
    _expect_rejected(yaml_path)


@pytest.mark.parametrize("depth", _REJECTION_DEPTHS)
def test_load_rejects_memory_unit_bits_decrease_beyond_page_size(
    depth, tmp_path
):
    # ceil(16 / 8) = 2 <= 3 valid; ceil(16 / 4) = 4 > 3 invalid.
    yaml_path = _save_with_replacements(
        tmp_path,
        _build_map(depth, 16, 8, 3),
        [("memoryUnitBits: 8", "memoryUnitBits: 4")],
    )
    _expect_rejected(yaml_path)


@pytest.mark.parametrize("depth", _REJECTION_DEPTHS)
@pytest.mark.parametrize(
    "address_bits, memory_unit_bits, minimum_page",
    [(16, 8, 2), (24, 8, 3), (17, 8, 3), (10, 4, 3)],
)
def test_load_rejects_page_size_one_below_minimum(
    address_bits, memory_unit_bits, minimum_page, depth, tmp_path
):
    yaml_path = _save_with_replacements(
        tmp_path,
        _build_map(depth, address_bits, memory_unit_bits, 256),
        [
            (
                "pageSizeMemoryUnits: 256",
                "pageSizeMemoryUnits: {0}".format(minimum_page - 1),
            )
        ],
    )
    _expect_rejected(yaml_path)


@pytest.mark.parametrize("depth", [0, 1, 2])
@pytest.mark.parametrize(
    "address_bits, memory_unit_bits, minimum_page",
    [(16, 8, 2), (24, 8, 3), (17, 8, 3), (8, 8, 1), (10, 4, 3)],
)
def test_load_accepts_smallest_placeable_page_size_and_round_trips(
    address_bits, memory_unit_bits, minimum_page, depth, tmp_path
):
    # An element-free map accepts exactly ceil(address_bits / unit_bits).
    # Once a module is present the page register consumes one further unit,
    # so the smallest page size that loads is ceil + 1 (module placement
    # does not settle below that).
    page_size = minimum_page if 0 == depth else minimum_page + 1
    yaml_path = _save_with_replacements(
        tmp_path,
        _build_map(depth, address_bits, memory_unit_bits, 256),
        [
            (
                "pageSizeMemoryUnits: 256",
                "pageSizeMemoryUnits: {0}".format(page_size),
            )
        ],
    )

    loaded, reloaded = _assert_round_trips_identically(yaml_path, tmp_path)

    for candidate in (loaded, reloaded):
        assert address_bits == candidate.memory.address_bits
        assert memory_unit_bits == candidate.memory.memory_unit_bits
        assert page_size == candidate.memory.page_size_memory_units


@pytest.mark.parametrize("depth", [0, 1, 2])
@pytest.mark.parametrize(
    "address_bits, memory_unit_bits",
    [(16, 8), (64, 8), (1, 8), (24, 4), (None, 8)],
)
def test_load_accepts_null_page_size_with_any_bits(
    address_bits, memory_unit_bits, depth, tmp_path
):
    this_map = _build_map(depth, 16, memory_unit_bits, None)
    replacements = []
    if address_bits is None:
        replacements.append(("addressBits: 16", "addressBits: null"))
    else:
        replacements.append(
            ("addressBits: 16", "addressBits: {0}".format(address_bits))
        )
    yaml_path = _save_with_replacements(tmp_path, this_map, replacements)

    loaded, reloaded = _assert_round_trips_identically(yaml_path, tmp_path)

    for candidate in (loaded, reloaded):
        assert candidate.memory.page_size_memory_units is None
        assert address_bits == candidate.memory.address_bits


@pytest.mark.parametrize("depth", [0, 1, 2])
def test_valid_map_with_page_size_round_trips(depth, tmp_path):
    first_path = tmp_path / "first.yml"
    save(str(first_path), _build_map(depth, 16, 8, 256))

    loaded, reloaded = _assert_round_trips_identically(first_path, tmp_path)

    for candidate in (loaded, reloaded):
        assert 16 == candidate.memory.address_bits
        assert 8 == candidate.memory.memory_unit_bits
        assert 256 == candidate.memory.page_size_memory_units
