# Copyright (c) 2026 Russell Smiley
#
# This file is part of registerMap.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.

"""Shared builders for the *_atomic integration tests."""

from registermap.core._registermap import RegisterMap


def build_two_module_map():
    """Two 2-register, 1-byte-field modules in an 8-bit, 16-address-bit map."""
    this_map = RegisterMap()
    this_map.memory.memory_unit_bits = 8
    this_map.memory.address_bits = 16
    modules = []
    for index in range(2):
        module = this_map.add_module("m{0}".format(index))
        module.add_register("r").add_field("f", (0, 7))
        module.add_register("r2").add_field("g", (0, 7))
        modules.append(module)
    return this_map, modules


def memory_observer_counts(this_map):
    memory = this_map.memory
    return (
        len(memory.address_change_notifier.observers),
        len(memory.size_change_notifier.observers),
    )
