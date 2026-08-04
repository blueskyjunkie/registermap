#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

from registermap.core.io_model.registermap import ModuleCollection, RegisterMap


class TestRegisterMap:
    def test_default(self):
        under_test = RegisterMap(
            memory_space={},
            modules=[],
        )

        assert under_test.description == ""
        assert under_test.summary == ""
        assert under_test.modules == []

    def test_values(self):
        module_data = {
            "module": {
                "name": "m0",
                "structured_name": "m0",
                "constraints": {},
                "instances": 1,
                "registers": [],
            }
        }

        under_test = RegisterMap(
            description="a register map",
            summary="short summary",
            memory_space={"memory_unit_bits": 16},
            modules=[module_data],
        )

        assert under_test.description == "a register map"
        assert under_test.summary == "short summary"
        assert under_test.memory_space.memory_unit_bits == 16
        assert len(under_test.modules) == 1
        assert under_test.modules[0].module.name == "m0"

    def test_from_dict(self):
        this_input = {
            "memory_space": {},
            "modules": [],
        }

        under_test = RegisterMap.model_validate(this_input)

        assert under_test.modules == []

    def test_modules_type_is_module_collection(self):
        assert (
            RegisterMap.model_fields["modules"].annotation == ModuleCollection
        )

    def test_next_module_global_field_index_defaults_to_zero(self):
        under_test = RegisterMap(
            memory_space={},
            modules=[],
        )

        assert under_test.next_module_global_field_index == 0
