#  Copyright (c) 2017 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import pytest

from registermap.core._registermap import RegisterMap


@pytest.fixture()
def map_under_test() -> RegisterMap:
    m = RegisterMap()

    assert len(m) == 0

    return m


class TestRegisterMapLen:
    def test_module_len1(self, map_under_test):
        map_under_test.add_module("myModule")

        assert len(map_under_test) == 1

    def test_register_len2(self, map_under_test):
        my_module = map_under_test.add_module("myModule")

        my_module.add_register("myRegister")

        assert len(map_under_test) == 2

    def test_field_len3(self, map_under_test):
        my_module = map_under_test.add_module("myModule")

        my_register = my_module.add_register("myRegister")

        my_register.add_field("myField", [0, 3])

        assert len(map_under_test) == 3

    def test_second_local_field_len4(self, map_under_test):
        my_module = map_under_test.add_module("myModule")

        my_register = my_module.add_register("myRegister")

        my_register.add_field("myField", [0, 3])
        my_register.add_field("myOtherField", [0, 3])

        assert len(map_under_test) == 4

    def test_global_field_len3(self, map_under_test):
        my_module = map_under_test.add_module("myModule")

        my_register = my_module.add_register("myRegister")

        my_register.add_field("myField", [0, 3], (0, 3), is_global=True)
        my_register.add_field("myField", [4, 6], (4, 6), is_global=True)

        assert len(map_under_test) == 3
