#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import pydantic

from registermap.core.io_model.module import ModuleData, ModuleEncapsulation
from registermap.core.io_model.register import RegisterCollection


class TestModuleData:
    def test_default(self):
        under_test = ModuleData(
            name="m0",
            constraints={},
            instances=1,
            registers=[],
        )

        assert under_test.description == ""
        assert under_test.summary == ""

    def test_values(self):
        register_data = {
            "register": {
                "name": "r0",
                "constraints": {},
                "bit_fields": [],
                "bit_map": [],
            }
        }

        under_test = ModuleData(
            description="a module",
            summary="short summary",
            name="m0",
            constraints={"fixed_address": 0x10},
            instances=2,
            registers=[register_data],
        )

        assert under_test.description == "a module"
        assert under_test.summary == "short summary"
        assert under_test.name == "m0"
        assert under_test.constraints.fixed_address == 0x10
        assert under_test.instances == 2
        assert len(under_test.registers) == 1
        assert under_test.registers[0].register.name == "r0"

    def test_from_dict(self):
        this_input = {
            "name": "m0",
            "constraints": {},
            "instances": 1,
            "registers": [],
        }

        under_test = ModuleData.model_validate(this_input)

        assert under_test.name == "m0"
        assert under_test.instances == 1
        assert under_test.registers == []

    def test_registers_type_is_register_collection(self):
        assert (
            ModuleData.model_fields["registers"].annotation
            == RegisterCollection
        )


class TestModuleEncapsulation:
    def test_from_dict(self):
        this_input = {
            "module": {
                "name": "m0",
                "constraints": {},
                "instances": 1,
                "registers": [],
            }
        }

        under_test = ModuleEncapsulation.model_validate(this_input)

        assert under_test.module.name == "m0"

    def test_round_trip(self):
        ta = pydantic.TypeAdapter(ModuleEncapsulation)

        module_data = ModuleData(
            name="m0",
            constraints={},
            instances=1,
            registers=[],
        )
        under_test = ModuleEncapsulation(module=module_data)

        dumped = ta.dump_python(under_test)
        restored = ta.validate_python(dumped)

        assert restored == under_test
