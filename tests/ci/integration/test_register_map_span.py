#  Copyright (c) 2018 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import pytest

from registermap.core._registermap import RegisterMap


@pytest.fixture()
def map_under_test() -> RegisterMap:
    return RegisterMap()


class TestRegisterMapSpan:
    def test_contiguous_register_span(self, map_under_test):
        m1 = map_under_test.add_module("m1")

        # Two byte register
        r1 = m1.add_register("r1")
        r1.add_field("f1", (0, 11))

        assert 2 == r1.size_memory_units
        expected_module_size = r1.size_memory_units
        assert expected_module_size == m1.span_memory_units

        # Single byte register
        r2 = m1.add_register("r2")
        r2.add_field("f1", (0, 3))
        r2.add_field("f2", (4, 6))

        assert 1 == r2.size_memory_units

        expected_module_size = r1.size_memory_units + r2.size_memory_units
        assert expected_module_size == m1.span_memory_units

        assert expected_module_size == map_under_test.span_memory_units

    def test_contiguous_register_span_multiple_modules(self, map_under_test):
        m1 = map_under_test.add_module("m1")

        # Two byte register
        r1 = m1.add_register("r1")
        r1.add_field("f1", (0, 11))

        assert 2 == r1.size_memory_units
        expected_module_size = r1.size_memory_units
        assert expected_module_size == m1.span_memory_units

        m2 = map_under_test.add_module("m2")

        # Single byte register
        r2 = m2.add_register("r2")
        r2.add_field("f1", (0, 3))
        r2.add_field("f2", (4, 6))

        assert 1 == r2.size_memory_units

        expected_m1_size = r1.size_memory_units
        assert expected_m1_size == m1.span_memory_units

        expected_m2_size = r2.size_memory_units
        assert expected_m2_size == m2.span_memory_units

        expected_map_size = expected_m1_size + expected_m2_size

        assert expected_map_size == map_under_test.span_memory_units

    def test_discontiguous_register_span(self, map_under_test):
        m1 = map_under_test.add_module("m1")

        # Two byte register
        r1 = m1.add_register("r1")
        r1.add_field("f1", (0, 11))

        assert 2 == r1.size_memory_units
        expected_module_size = r1.size_memory_units
        assert expected_module_size == m1.span_memory_units

        # Three byte register
        r2 = m1.add_register("r2")
        r2.add_field("f1", (0, 3))
        r2.add_field("f2", (4, 17))

        assert 3 == r2.size_memory_units

        r2["constraints"]["fixedAddress"] = 0x15

        expected_module_size = r2.size_memory_units + r2.offset
        assert expected_module_size == m1.span_memory_units

        assert expected_module_size == map_under_test.span_memory_units

    def test_discontiguous_register_span_multiple_modules(self, map_under_test):
        expected_m2_address_offset = 0x15

        assert 0 == map_under_test.memory.base_address

        m1 = map_under_test.add_module("m1")

        # Two byte register
        r1 = m1.add_register("r1")
        r1.add_field("f1", (0, 11))

        assert 2 == r1.size_memory_units
        expected_module_size = r1.size_memory_units
        assert expected_module_size == m1.span_memory_units

        m2 = map_under_test.add_module("m2")
        m2["constraints"]["fixedAddress"] = expected_m2_address_offset

        # Single byte register
        r2 = m2.add_register("r2")
        r2.add_field("f1", (0, 3))
        r2.add_field("f2", (4, 6))

        assert 1 == r2.size_memory_units

        expected_m1_size = r1.size_memory_units
        assert expected_m1_size == m1.span_memory_units

        expected_m2_size = r2.size_memory_units
        assert expected_m2_size == m2.span_memory_units

        expected_map_size = expected_m2_address_offset + expected_m2_size

        assert expected_map_size == map_under_test.span_memory_units
