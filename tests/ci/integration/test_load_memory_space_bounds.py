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


def _build_map(depth, address_bits=16, base_address=0, page_size=256):
    """
    depth 0: element-free map; 1: module; 2: module+register+field.
    """
    this_map = RegisterMap()
    if address_bits is not None:
        this_map.memory.address_bits = address_bits
    this_map.memory.base_address = base_address
    this_map.memory.page_size_memory_units = page_size
    if depth >= 1:
        module = this_map.add_module("mod")
    if depth >= 2:
        register = module.add_register("reg")
        register.add_field("f1", (0, 0))
    return this_map


def _save_with_replacement(tmp_path, this_map, old, new):
    yaml_path = tmp_path / "map.yml"
    save(str(yaml_path), this_map)
    text = yaml_path.read_text()
    assert old in text
    yaml_path.write_text(text.replace(old, new))
    return yaml_path


def _expect_rejected(yaml_path, expected):
    with pytest.raises(ConfigurationError, match=re.escape(expected)):
        load(str(yaml_path))


@pytest.mark.parametrize("depth", [0, 1, 2])
@pytest.mark.parametrize(
    "raw_scalar, coerced",
    [("0", 0), ("-4", -4), ('"0"', 0), ('"-4"', -4), ("0.0", 0), ("-4.0", -4)],
)
def test_load_rejects_non_positive_address_bits(
    raw_scalar, coerced, depth, tmp_path
):
    yaml_path = _save_with_replacement(
        tmp_path,
        _build_map(depth),
        "addressBits: 16",
        "addressBits: {0}".format(raw_scalar),
    )
    _expect_rejected(
        yaml_path,
        "Memory address bits must be at least 1, not {0}".format(coerced),
    )


@pytest.mark.parametrize("depth", [0, 1, 2])
@pytest.mark.parametrize(
    "raw_scalar, coerced", [("-1", -1), ('"-1"', -1), ("-1.0", -1)]
)
def test_load_rejects_negative_base_address(
    raw_scalar, coerced, depth, tmp_path
):
    yaml_path = _save_with_replacement(
        tmp_path,
        _build_map(depth),
        "baseAddress: 0",
        "baseAddress: {0}".format(raw_scalar),
    )
    _expect_rejected(
        yaml_path,
        "Base address must be non-negative, not {0}".format(coerced),
    )


@pytest.mark.parametrize("depth", [0, 1, 2])
@pytest.mark.parametrize(
    "raw_scalar, coerced",
    [
        ("0", 0),
        ("-1", -1),
        ('"0"', 0),
        ('"-1"', -1),
        ("0.0", 0),
        ("-1.0", -1),
    ],
)
def test_load_rejects_non_positive_page_size(
    raw_scalar, coerced, depth, tmp_path
):
    yaml_path = _save_with_replacement(
        tmp_path,
        _build_map(depth),
        "pageSizeMemoryUnits: 256",
        "pageSizeMemoryUnits: {0}".format(raw_scalar),
    )
    _expect_rejected(
        yaml_path, "Page size must be at least 1, not {0}".format(coerced)
    )


@pytest.mark.parametrize("depth", [0, 1, 2])
def test_load_rejects_base_address_beyond_address_space(depth, tmp_path):
    yaml_path = _save_with_replacement(
        tmp_path,
        _build_map(depth, base_address=1000, page_size=None),
        "addressBits: 16",
        "addressBits: 8",
    )
    _expect_rejected(
        yaml_path,
        "Base address must be less than maximum addressable memory, "
        "{0} < {1}".format(hex(1000), hex(2**8)),
    )


@pytest.mark.parametrize("depth", [0, 1, 2])
def test_load_rejects_page_size_without_address_bits(depth, tmp_path):
    yaml_path = _save_with_replacement(
        tmp_path,
        _build_map(depth),
        "addressBits: 16",
        "addressBits: null",
    )
    _expect_rejected(yaml_path, "Must specify address size before page size")


@pytest.mark.parametrize(
    "address_bits, base_address, page_size",
    [
        (None, 0, None),  # library default address bits
        (16, 0, None),
        (16, 0x100, None),
        (1, 0, None),
        (64, 0, None),
        (16, 0, 256),
    ],
)
def test_load_accepts_and_round_trips_valid_bounds(
    address_bits, base_address, page_size, tmp_path
):
    first_path = tmp_path / "first.yml"
    second_path = tmp_path / "second.yml"
    this_map = _build_map(2, address_bits, base_address, page_size)
    save(str(first_path), this_map)

    loaded = load(str(first_path))
    save(str(second_path), loaded)
    reloaded = load(str(second_path))

    for candidate in (loaded, reloaded):
        if address_bits is not None:
            assert address_bits == candidate.memory.address_bits
        assert base_address == candidate.memory.base_address
        assert page_size == candidate.memory.page_size_memory_units


@pytest.mark.parametrize("depth", [0, 1, 2])
def test_load_accepts_and_round_trips_null_address_bits(depth, tmp_path):
    first_path = _save_with_replacement(
        tmp_path,
        _build_map(depth, page_size=None),
        "addressBits: 16",
        "addressBits: null",
    )
    second_path = tmp_path / "second.yml"

    loaded = load(str(first_path))
    save(str(second_path), loaded)
    reloaded = load(str(second_path))

    assert loaded.memory.address_bits is None
    assert reloaded.memory.address_bits is None
