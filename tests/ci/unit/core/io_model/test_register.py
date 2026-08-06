#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import pydantic
import pytest

from registermap.core.io_model._names import StructuredName
from registermap.core.io_model.register import (
    Modes,
    RegisterData,
    RegisterEncapsulation,
)


class TestModes:
    def test_values(self):
        assert Modes.R == "r"
        assert Modes.W == "w"
        assert Modes.RW == "rw"


class TestRegisterData:
    def test_default(self):
        under_test = RegisterData(
            name="r0",
            structured_name="m0.r0",
            constraints={},
            bit_fields=[],
            bit_map=[],
        )

        assert under_test.description == ""
        assert under_test.summary == ""
        assert under_test.is_global is False
        assert under_test.is_public is True
        assert under_test.mode == Modes.RW
        assert under_test.next_field_index == 0

    def test_values(self):
        field_data = {
            "field": {
                "name": "f0",
                "structured_name": "m0.r0.f0",
                "parent": "m0.r0",
                "reset_value": 0,
                "size": 8,
            }
        }
        bit_map_data = {
            "destination_id": "m0.r0.f0",
            "destination": [0, 3],
            "source": [4, 7],
        }

        under_test = RegisterData(
            description="a register",
            summary="short summary",
            name="r0",
            structured_name="m0.r0",
            constraints={"fixed_size": 8},
            bit_fields=[field_data],
            bit_map=[bit_map_data],
            is_global=True,
            is_public=False,
            mode="r",
        )

        assert under_test.description == "a register"
        assert under_test.summary == "short summary"
        assert under_test.name == "r0"
        assert under_test.constraints.fixed_size == 8
        assert len(under_test.bit_fields) == 1
        assert under_test.bit_fields[0].field.name == "f0"
        assert len(under_test.bit_map) == 1
        assert under_test.bit_map[0].destination == (0, 3)
        assert under_test.is_global is True
        assert under_test.is_public is False
        assert under_test.mode == Modes.R

    def test_from_dict(self):
        this_input = {
            "name": "r0",
            "structured_name": "m0.r0",
            "constraints": {},
            "bit_fields": [],
            "bit_map": [],
            "mode": "w",
        }

        under_test = RegisterData.model_validate(this_input)

        assert under_test.name == "r0"
        assert under_test.mode == Modes.W

    def test_invalid_mode_rejected(self):
        with pytest.raises(pydantic.ValidationError):
            RegisterData(
                name="r0",
                structured_name="m0.r0",
                constraints={},
                bit_fields=[],
                bit_map=[],
                mode="rwx",
            )


class TestRegisterDataCreate:
    def test_first_register_gets_r0(self):
        module = StructuredName("m2")

        register, next_index = RegisterData.create(
            module_global_field=module,
            next_register_index=0,
            name="r0",
            constraints={},
            bit_fields=[],
            bit_map=[],
        )

        assert str(register.structured_name) == "m2.r0"
        assert next_index == 1

    def test_registers_in_different_modules_can_both_be_r0(self):
        module1 = StructuredName("m0")
        module2 = StructuredName("m1")

        register1, _ = RegisterData.create(
            module_global_field=module1,
            next_register_index=0,
            name="r0",
            constraints={},
            bit_fields=[],
            bit_map=[],
        )
        register2, _ = RegisterData.create(
            module_global_field=module2,
            next_register_index=0,
            name="r0",
            constraints={},
            bit_fields=[],
            bit_map=[],
        )

        assert str(register1.structured_name) == "m0.r0"
        assert str(register2.structured_name) == "m1.r0"

    def test_deleting_highest_register_does_not_reuse_its_index(self):
        # Same regression case as
        # test_module.py::test_deleting_highest_module_does_not_reuse_its_index,
        # scoped to a module's register counter.
        module = StructuredName("m0")

        _, next_index = RegisterData.create(
            module_global_field=module,
            next_register_index=0,
            name="r0",
            constraints={},
            bit_fields=[],
            bit_map=[],
        )
        highest, next_index = RegisterData.create(
            module_global_field=module,
            next_register_index=next_index,
            name="r1",
            constraints={},
            bit_fields=[],
            bit_map=[],
        )
        assert str(highest.structured_name) == "m0.r1"

        # "Delete" r1: simply not referenced further.

        replacement, next_index = RegisterData.create(
            module_global_field=module,
            next_register_index=next_index,
            name="r2",
            constraints={},
            bit_fields=[],
            bit_map=[],
        )

        assert str(replacement.structured_name) == "m0.r2"
        assert next_index == 3


class TestRegisterEncapsulation:
    def test_from_dict(self):
        this_input = {
            "register": {
                "name": "r0",
                "structured_name": "m0.r0",
                "constraints": {},
                "bit_fields": [],
                "bit_map": [],
            }
        }

        under_test = RegisterEncapsulation.model_validate(this_input)

        assert under_test.register.name == "r0"
