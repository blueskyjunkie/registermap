#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import importlib.util
import warnings

import pydantic
import pytest

import registermap.core.io_model._register as register_module
from registermap.core.io_model import (
    BitRangeData,
    ConstraintCollection,
    RegisterData,
    RegisterEncapsulation,
    StructuredName,
)
from registermap.core.io_model._register import (
    Modes,
)


class TestModes:
    def test_values(self):
        # specs/system/004-io-model-migration/ RN3: aligned to the legacy
        # ModeParameter valid set.
        assert Modes.RO == "ro"
        assert Modes.RW == "rw"
        assert Modes.WO == "wo"
        assert Modes.W1C == "w1c"
        assert Modes.W0C == "w0c"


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

    def test_accepts_legacy_camel_case_yaml_keys(self):
        # populate_by_name + alias: the on-disk legacy register YAML uses
        # camelCase keys; the model must accept them (mirrors
        # ConstraintCollection/FieldData aliasing, specs/system/004 spec).
        under_test = RegisterData.model_validate(
            {
                "name": "r0",
                "structuredName": "m0.r0",
                "constraints": {},
                "bitFields": [],
                "bitmap": [],
                "global": True,
                "public": False,
                "mode": "rw",
                "nextFieldIndex": 3,
            }
        )

        assert under_test.name == "r0"
        assert str(under_test.structured_name) == "m0.r0"
        assert under_test.is_global is True
        assert under_test.is_public is False
        assert under_test.mode == Modes.RW
        assert under_test.next_field_index == 3

    def test_dumps_legacy_alias_keys(self):
        under_test = RegisterData(
            name="r0",
            structured_name="m0.r0",
            constraints={},
            bit_fields=[],
            bit_map=[],
            is_global=True,
            is_public=False,
            next_field_index=3,
        )

        dumped = under_test.model_dump(by_alias=True)

        assert str(dumped["structuredName"]) == "m0.r0"
        assert dumped["global"] is True
        assert dumped["public"] is False
        assert dumped["nextFieldIndex"] == 3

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
            "destination": "[0:3]",
            "source": "[4:7]",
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
            mode="ro",
        )

        assert under_test.description == "a register"
        assert under_test.summary == "short summary"
        assert under_test.name == "r0"
        assert under_test.constraints.fixed_size == 8
        assert len(under_test.bit_fields) == 1
        assert under_test.bit_fields[0].field.name == "f0"
        assert len(under_test.bit_map) == 1
        assert under_test.bit_map[0].destination == BitRangeData.from_indices(
            0, 3
        )
        assert under_test.is_global is True
        assert under_test.is_public is False
        assert under_test.mode == Modes.RO

    def test_from_dict(self):
        this_input = {
            "name": "r0",
            "structured_name": "m0.r0",
            "constraints": {},
            "bit_fields": [],
            "bit_map": [],
            "mode": "wo",
        }

        under_test = RegisterData.model_validate(this_input)

        assert under_test.name == "r0"
        assert under_test.mode == Modes.WO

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


class TestRegisterDataLegacyOmitGuard:
    """Guards that model_validate of the minimal legacy register dict keeps
    working: constraints / bit_fields / bit_map have no pydantic defaults,
    but legacy Register always emits `constraints: {}`, `bitFields: []` and
    `bitmap: []`. Regression guard, expected to pass -- not a RED test.
    specs/system/004-io-model-migration/ Slice B7.6 sub-task 2.3.
    """

    def test_minimal_legacy_register_dict_validates(self):
        # Exactly what Register(memory, set_collection).to_yaml_data()
        # emits for a freshly constructed register (verified: bare Register
        # dumps `global: True`, `name: None`).
        legacy_minimal = {
            "_size_memory_units": 1,
            "bitFields": [],
            "bitmap": [],
            "constraints": {},
            "description": "",
            "global": True,
            "mode": "rw",
            "name": None,
            "nextFieldIndex": 0,
            "public": True,
            "summary": "",
        }

        under_test = RegisterData.model_validate(legacy_minimal)

        assert under_test.constraints == ConstraintCollection()
        assert under_test.bit_fields == []
        assert under_test.bit_map == []
        assert under_test.mode == Modes.RW
        assert under_test.is_public is True
        assert under_test.next_field_index == 0


class TestRegisterDataUserDefinedParameters:
    """UD0 slice: legacy `Register` supports arbitrary user-defined YAML
    parameters via a declared `user_defined` dict. Direct `model_validate`
    calls ignore unknown keys; `RegisterMap.load()` sweeps them into
    `user_defined` pre-validate. Test the declared field.
    """

    def test_user_defined_dict_round_trips(self):
        data = {
            "name": "r0",
            "structured_name": "m0.r0",
            "constraints": {},
            "bit_fields": [],
            "bit_map": [],
            "user_defined": {"my_custom_key": "custom value"},
        }

        under_test = RegisterData.model_validate(data)
        dumped = under_test.model_dump()

        assert dumped["user_defined"]["my_custom_key"] == "custom value"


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

    def test_register_field_name_preserved(self):
        # The `register` field name shadows `abc.ABCMeta.register`, reached
        # via pydantic's metaclass. The shadowing is suppressed at the class
        # definition, so guard that the field survives it intact.
        assert "register" in RegisterEncapsulation.model_fields

        register_data = RegisterData(
            name="r0",
            structured_name="m0.r0",
            constraints={},
            bit_fields=[],
            bit_map=[],
        )

        under_test = RegisterEncapsulation(register=register_data)

        assert under_test.register.name == "r0"
        assert "register" in under_test.model_dump()

    def test_definition_emits_no_shadowing_warning(self):
        # Guards the warning filter in register.py against going stale if
        # pydantic reworks the message it raises. The module is executed as
        # a throwaway copy -- never entered into sys.modules -- so the
        # canonical RegisterEncapsulation other tests hold is untouched.
        spec = importlib.util.spec_from_file_location(
            "registermap.core.io_model._register_warning_probe",
            register_module.__file__,
        )
        probe = importlib.util.module_from_spec(spec)

        with warnings.catch_warnings():
            warnings.simplefilter("error", UserWarning)

            spec.loader.exec_module(probe)

        assert "register" in probe.RegisterEncapsulation.model_fields
