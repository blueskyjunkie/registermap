# Copyright (c) 2018 Russell Smiley
#
# This file is part of registerMap.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.

from registermap.core._registermap import RegisterMap


def _build_map(three_unit_register=False):
    """m1 (one register with a field), followed by m2."""
    this_map = RegisterMap()

    m1 = this_map.add_module("m1")
    r1 = m1.add_register("r1")
    # 24 bits -> 3 memory units, 16 bits -> 2 memory units (8 bit units).
    r1.add_field("f1", (0, 23) if three_unit_register else (0, 15))

    m2 = this_map.add_module("m2")
    r2 = m2.add_register("r2")
    r2.add_field("f2", (0, 7))

    return this_map, m1, m2


class TestInstancesOnlyChangeShiftsFollowingModule:
    def test_following_module_follows_last_instance(self):
        _, m1, m2 = _build_map()
        m1_span = m1.span_memory_units
        assert 2 == m1_span
        assert m1_span == m2.base_address

        # Set after the registers were added.
        m1["instances"] = 3

        assert m1_span * 3 == m2.base_address

    def test_register_map_span_reflects_instances(self):
        this_map, m1, m2 = _build_map()
        m1_span = m1.span_memory_units
        m2_span = m2.span_memory_units

        m1["instances"] = 3

        assert m1_span * 3 + m2_span == this_map.span_memory_units


class TestAlignmentSetAfterFixedAddressAndInstances:
    @staticmethod
    def _constrained_map():
        this_map, m1, m2 = _build_map(three_unit_register=True)
        m1["constraints"]["fixedAddress"] = 0x40
        m1["instances"] = 3
        # Alignment applied last.
        m1["constraints"]["alignmentMemoryUnits"] = 4
        return this_map, m1, m2

    def test_instances_use_aligned_stride_from_fixed_address(self):
        _, m1, m2 = self._constrained_map()

        assert [0x40, 0x44, 0x48] == m1.instance_base_addresses

    def test_following_module_follows_last_aligned_instance(self):
        this_map, m1, m2 = self._constrained_map()

        # Last instance starts at 0x48 and spans 3 memory units.
        assert 0x48 + 3 == m2.base_address
