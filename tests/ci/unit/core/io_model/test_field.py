#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import pydantic
import pytest
import yaml

from registermap.core.io_model import (
    FieldCollection,
    FieldData,
    ModuleData,
    StructuredName,
)
from registermap.export.io.yaml.parameters.encode import HexInt


class TestFieldData:
    def test_default(self):
        under_test = FieldData(
            name="f0",
            structured_name="m0.r0.f0",
            parent="m0.r0",
            reset_value=0,
            size=8,
        )

        assert under_test.description == ""
        assert under_test.summary == ""

    def test_values(self):
        under_test = FieldData(
            description="a field",
            summary="short summary",
            name="f0",
            structured_name="m0.r0.f0",
            parent="m0.r0",
            reset_value=3,
            size=8,
        )

        assert under_test.description == "a field"
        assert under_test.summary == "short summary"
        assert under_test.name == "f0"
        assert isinstance(under_test.parent, StructuredName)
        assert str(under_test.parent) == "m0.r0"
        assert under_test.reset_value == 3
        assert under_test.size == 8

    def test_reset_value_exceeding_size_rejected(self):
        # specs/system/004-io-model-migration/ B3: a reset_value that
        # exceeds the field's capacity (2**size - 1) is out of range.
        with pytest.raises(pydantic.ValidationError):
            FieldData(
                name="f",
                structured_name="m0.r0.f0",
                parent="m0.r0",
                reset_value=5,
                size=2,
            )

    def test_reset_value_at_max_size_accepted(self):
        under_test = FieldData(
            name="f",
            structured_name="m0.r0.f0",
            parent="m0.r0",
            reset_value=3,
            size=2,
        )

        assert under_test.reset_value == 3

    def test_negative_reset_value_rejected(self):
        with pytest.raises(pydantic.ValidationError):
            FieldData(
                name="f",
                structured_name="m0.r0.f0",
                parent="m0.r0",
                reset_value=-1,
                size=2,
            )

    def test_negative_size_rejected(self):
        with pytest.raises(pydantic.ValidationError):
            FieldData(
                name="f",
                structured_name="m0.r0.f0",
                parent="m0.r0",
                reset_value=0,
                size=-1,
            )

    def test_accepts_legacy_camel_case_yaml_keys(self):
        # populate_by_name + alias: the on-disk legacy YAML uses camelCase
        # resetValue/structuredName; the model must accept them (mirrors
        # ConstraintCollection's aliasing, specs/system/004 spec).
        under_test = FieldData.model_validate(
            {
                "name": "f0",
                "structuredName": "m0.r0.f0",
                "parent": "m0.r0",
                "resetValue": 3,
                "size": 8,
            }
        )

        assert under_test.name == "f0"
        assert str(under_test.structured_name) == "m0.r0.f0"
        assert under_test.reset_value == 3

    def test_dumps_legacy_alias_keys(self):
        under_test = FieldData(
            name="f0",
            structured_name="m0.r0.f0",
            parent="m0.r0",
            reset_value=3,
            size=8,
        )

        dumped = under_test.model_dump(by_alias=True)

        assert dumped["resetValue"] == 3
        assert str(dumped["structuredName"]) == "m0.r0.f0"
        assert dumped["name"] == "f0"

    def test_from_dict(self):
        this_input = {
            "name": "f0",
            "structured_name": "m0.r0.f0",
            "parent": "m0.r0",
            "reset_value": 3,
            "size": 8,
        }

        under_test = FieldData.model_validate(this_input)

        assert under_test.name == "f0"
        assert str(under_test.parent) == "m0.r0"
        assert under_test.reset_value == 3
        assert under_test.size == 8

    def test_parent_rejects_field_level_name(self):
        with pytest.raises(pydantic.ValidationError):
            FieldData(
                name="f0",
                structured_name="m0.r0.f0",
                parent="m0.r0.f1",
                reset_value=0,
                size=8,
            )

    def test_parent_none_is_valid_for_global_field(self):
        # A global field has no parent -- see
        # docs/getting-started-using-yaml.rst ("A global field must not
        # define a parent property") and FR-2. This used to be rejected
        # (test_parent_rejects_none); that was the wrong behavior for the
        # documented global-field case, not a deliberate restriction this
        # feature needed to preserve.
        under_test = FieldData(
            name="my-global-field",
            structured_name="m1",
            parent=None,
            reset_value=0,
            size=8,
        )

        assert under_test.parent is None

    def test_parent_omitted_defaults_to_none(self):
        # B7.6 (specs/system/004-io-model-migration/): the legacy YAML
        # encoder omits the "parent" key entirely for a global field, so
        # model_validate of a real saved global-field document must
        # succeed with parent defaulting to None -- distinct from
        # test_parent_none_is_valid_for_global_field, which passes
        # parent=None explicitly.
        constructed = FieldData(name="g", reset_value=0, size=4)

        assert constructed.parent is None

        validated = FieldData.model_validate(
            {
                "name": "my-global-field",
                "structuredName": "m1",
                "resetValue": 0,
                "size": 8,
            }
        )

        assert validated.parent is None

    def test_parent_falls_back_to_plain_canonical_id_string(self):
        # B7 (specs/system/004-io-model-migration/): a local field's parent
        # register hasn't necessarily been assigned a structured_name yet
        # (no parent module) -- parent then falls back to the register's
        # legacy canonical_id, e.g. "register1", a plain string that
        # doesn't match STRUCTURED_NAME_PATTERN.
        under_test = FieldData(
            name="f0",
            structured_name=None,
            parent="register1",
            reset_value=0,
            size=8,
        )

        assert under_test.parent == "register1"
        assert not isinstance(under_test.parent, StructuredName)

    def test_reset_value_serializes_as_hex_int(self):
        # B7: legacy Field.__encode_core_parameters always wraps
        # resetValue in HexInt so it dumps to YAML as hex ("0x3", not
        # "3") -- FieldData.model_dump() must produce the same HexInt
        # wrapping so a future read-flip stays byte-identical.
        under_test = FieldData(
            name="f0",
            structured_name="m0.r0.f0",
            parent="m0.r0",
            reset_value=3,
            size=8,
        )

        dumped = under_test.model_dump(by_alias=True)

        assert isinstance(dumped["resetValue"], HexInt)
        assert dumped["resetValue"] == 3
        assert "0x3" in yaml.dump({"resetValue": dumped["resetValue"]})

    def test_dump_omits_parent_and_structured_name_when_none(self):
        # B7: legacy Field.__encode_core_parameters omits the "parent" key
        # entirely for a global field, and omits "structuredName" until
        # one has been assigned -- exclude_none=True must match that shape.
        under_test = FieldData(
            name="my-global-field",
            structured_name=None,
            parent=None,
            reset_value=0,
            size=8,
        )

        dumped = under_test.model_dump(by_alias=True, exclude_none=True)

        assert "parent" not in dumped
        assert "structuredName" not in dumped


class TestFieldDataUserDefinedParameters:
    """UD0 slice: legacy `Field` supports arbitrary user-defined YAML
    parameters via a declared `user_defined` dict. Direct `model_validate`
    calls ignore unknown keys; `RegisterMap.load()` sweeps them into
    `user_defined` pre-validate. Test the declared field.
    """

    def test_user_defined_dict_round_trips(self):
        data = {
            "name": "f0",
            "structured_name": "m0.r0.f0",
            "parent": "m0.r0",
            "reset_value": 0,
            "size": 8,
            "user_defined": {"my_custom_key": "custom value"},
        }

        under_test = FieldData.model_validate(data)
        dumped = under_test.model_dump()

        assert dumped["user_defined"]["my_custom_key"] == "custom value"


class TestFieldDataCreateGlobal:
    def test_first_global_field_gets_m0(self):
        field, next_index = FieldData.create_global(
            next_module_global_field_index=0,
            name="my-global-field",
            reset_value=0,
            size=8,
        )

        assert str(field.structured_name) == "m0"
        assert field.parent is None
        assert next_index == 1

    def test_shares_counter_with_modules(self):
        module1, next_index = ModuleData.create(
            next_module_global_field_index=0,
            name="module1",
            constraints={},
            instances=1,
            registers=[],
        )

        field, next_index = FieldData.create_global(
            next_module_global_field_index=next_index,
            name="my-global-field",
            reset_value=0,
            size=8,
        )

        module2, next_index = ModuleData.create(
            next_module_global_field_index=next_index,
            name="module2",
            constraints={},
            instances=1,
            registers=[],
        )

        assert str(module1.structured_name) == "m0"
        assert str(field.structured_name) == "m1"
        assert str(module2.structured_name) == "m2"


class TestFieldDataCreateLocal:
    def test_first_local_field_gets_m0_r0_f0(self):
        register = StructuredName("m0.r0")

        field, next_index = FieldData.create_local(
            register=register,
            next_field_index=0,
            name="f0",
            reset_value=0,
            size=8,
        )

        assert str(field.structured_name) == "m0.r0.f0"
        assert next_index == 1

    def test_parent_is_set_to_the_register(self):
        register = StructuredName("m0.r0")

        field, _ = FieldData.create_local(
            register=register,
            next_field_index=0,
            name="f0",
            reset_value=0,
            size=8,
        )

        assert field.parent == register

    def test_fields_in_different_registers_can_both_be_f0(self):
        register1 = StructuredName("m0.r0")
        register2 = StructuredName("m0.r1")

        field1, _ = FieldData.create_local(
            register=register1,
            next_field_index=0,
            name="f0",
            reset_value=0,
            size=8,
        )
        field2, _ = FieldData.create_local(
            register=register2,
            next_field_index=0,
            name="f0",
            reset_value=0,
            size=8,
        )

        assert str(field1.structured_name) == "m0.r0.f0"
        assert str(field2.structured_name) == "m0.r1.f0"

    def test_deleting_highest_local_field_does_not_reuse_its_index(self):
        # Same regression case as
        # test_module.py::test_deleting_highest_module_does_not_reuse_its_index,
        # scoped to a register's local-field counter.
        register = StructuredName("m0.r0")

        _, next_index = FieldData.create_local(
            register=register,
            next_field_index=0,
            name="f0",
            reset_value=0,
            size=8,
        )
        highest, next_index = FieldData.create_local(
            register=register,
            next_field_index=next_index,
            name="f1",
            reset_value=0,
            size=8,
        )
        assert str(highest.structured_name) == "m0.r0.f1"

        # "Delete" f1: simply not referenced further.

        replacement, next_index = FieldData.create_local(
            register=register,
            next_field_index=next_index,
            name="f2",
            reset_value=0,
            size=8,
        )

        assert str(replacement.structured_name) == "m0.r0.f2"
        assert next_index == 3


class TestFieldDataCreateGlobalDeletion:
    def test_deleting_highest_global_field_does_not_reuse_its_index(self):
        # Cross-class variant: global fields and modules share one counter
        # (FR-2, proven independently of deletion by
        # test_shares_counter_with_modules above), so deleting the
        # highest-indexed *global field* must not let a subsequently
        # created *module* reuse its index either.
        _, next_index = ModuleData.create(
            next_module_global_field_index=0,
            name="m0",
            constraints={},
            instances=1,
            registers=[],
        )
        highest, next_index = FieldData.create_global(
            next_module_global_field_index=next_index,
            name="my-global-field",
            reset_value=0,
            size=8,
        )
        assert str(highest.structured_name) == "m1"

        # "Delete" the global field: simply not referenced further.

        replacement, next_index = ModuleData.create(
            next_module_global_field_index=next_index,
            name="m2",
            constraints={},
            instances=1,
            registers=[],
        )

        assert str(replacement.structured_name) == "m2"
        assert next_index == 3


class TestFieldEncapsulation:
    def test_from_dict(self):
        this_input = {
            "field": {
                "name": "f0",
                "structured_name": "m0.r0.f0",
                "parent": "m0.r0",
                "reset_value": 3,
                "size": 8,
            }
        }

        ta = pydantic.TypeAdapter(FieldCollection)
        result = ta.validate_python([this_input])

        assert len(result) == 1
        assert result[0].field.name == "f0"
