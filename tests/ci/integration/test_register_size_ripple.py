# Copyright (c) 2026 Russell Smiley
#
# This file is part of registerMap.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.

from registermap.core._registermap import RegisterMap, load, save

# Growing a register that already belongs to a module must ripple to the
# module's span and end address, to the registers that follow it and to the
# modules that follow (specs/features/019-register-size-ripple-to-module/
# FR-1, FR-2, FR-3, FR-9).


def _build_ripple_map():
    """8-bit, 16-address-bit map: m0 holds r and r2, then m1 holds q."""
    this_map = RegisterMap()
    this_map.memory.memory_unit_bits = 8
    this_map.memory.address_bits = 16
    m0 = this_map.add_module("m0")
    m0.add_register("r").add_field("f", (0, 7))
    m0.add_register("r2").add_field("g", (0, 7))
    this_map.add_module("m1").add_register("q").add_field("h", (0, 7))
    return this_map


def _layout(this_map):
    """Addresses and spans of every module and register, keyed by name."""
    return {
        module_name: (
            module.base_address,
            module.end_address,
            module.span_memory_units,
            {
                register_name: (
                    register.start_address,
                    register.end_address,
                )
                for register_name, register in module["registers"].items()
            },
        )
        for module_name, module in this_map["modules"].items()
    }


def test_register_growth_ripples_to_module_and_following_addresses():
    this_map = _build_ripple_map()
    m0 = this_map["modules"]["m0"]
    m1 = this_map["modules"]["m1"]

    m0["registers"]["r"].add_field("wide", (8, 15))

    assert m0["registers"]["r2"].start_address == 2
    assert m0.span_memory_units == 3
    assert m0.end_address == 2
    assert m1.base_address == 3
    assert m1["registers"]["q"].start_address == 3


def test_register_growth_live_layout_equals_reloaded_layout(tmp_path):
    this_map = _build_ripple_map()
    this_map["modules"]["m0"]["registers"]["r"].add_field("wide", (8, 15))
    path = tmp_path / "map.yml"

    save(str(path), this_map)

    assert _layout(this_map) == _layout(load(str(path)))
