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
            structured_name="m0",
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
                "structured_name": "m0.r0",
                "constraints": {},
                "bit_fields": [],
                "bit_map": [],
            }
        }

        under_test = ModuleData(
            description="a module",
            summary="short summary",
            name="m0",
            structured_name="m0",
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
            "structured_name": "m0",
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

    def test_next_register_index_defaults_to_zero(self):
        under_test = ModuleData(
            name="m0",
            structured_name="m0",
            constraints={},
            instances=1,
            registers=[],
        )

        assert under_test.next_register_index == 0


class TestModuleDataUserDefinedParameters:
    """`012` minimal slice: legacy `Module` supports arbitrary user-defined
    YAML parameters (`docs/user-defined-parameters.rst`) that round-trip
    verbatim. `ModuleData` must not silently drop them on
    `model_validate`/`model_dump` -- pydantic v2's default `extra="ignore"`
    would do exactly that.
    """

    def test_extra_key_round_trips(self):
        data = {
            "name": "m0",
            "structured_name": "m0",
            "constraints": {},
            "instances": 1,
            "registers": [],
            "my_custom_key": "custom value",
        }

        under_test = ModuleData.model_validate(data)
        dumped = under_test.model_dump()

        assert dumped["my_custom_key"] == "custom value"


class TestModuleDataCreate:
    def test_first_module_gets_m0(self):
        module, next_index = ModuleData.create(
            next_module_global_field_index=0,
            name="m0",
            constraints={},
            instances=1,
            registers=[],
        )

        assert str(module.structured_name) == "m0"
        assert next_index == 1

    def test_second_module_gets_m1(self):
        _, next_index = ModuleData.create(
            next_module_global_field_index=0,
            name="m0",
            constraints={},
            instances=1,
            registers=[],
        )

        second_module, next_index = ModuleData.create(
            next_module_global_field_index=next_index,
            name="m1",
            constraints={},
            instances=1,
            registers=[],
        )

        assert str(second_module.structured_name) == "m1"
        assert next_index == 2

    def test_deleting_highest_module_does_not_reuse_its_index(self):
        # Regression test for the correctness case in design.md's "Why
        # counter state must be persisted explicitly, not derived by
        # scanning": the counter is a plain int the caller threads through
        # create() -- nothing derives it from `modules`, so discarding the
        # highest-numbered module (simulated here by simply not keeping a
        # reference to it, since core/io_model has no delete operation of
        # its own yet) cannot roll the counter backward.
        _, next_index = ModuleData.create(
            next_module_global_field_index=0,
            name="m0",
            constraints={},
            instances=1,
            registers=[],
        )
        _, next_index = ModuleData.create(
            next_module_global_field_index=next_index,
            name="m1",
            constraints={},
            instances=1,
            registers=[],
        )
        highest, next_index = ModuleData.create(
            next_module_global_field_index=next_index,
            name="m2",
            constraints={},
            instances=1,
            registers=[],
        )
        assert str(highest.structured_name) == "m2"

        # "Delete" m2: nothing to do -- it's simply not referenced further.
        # The counter (next_index == 3) is unaffected by that.

        replacement, next_index = ModuleData.create(
            next_module_global_field_index=next_index,
            name="m3",
            constraints={},
            instances=1,
            registers=[],
        )

        assert str(replacement.structured_name) == "m3"
        assert next_index == 4


class TestModuleEncapsulation:
    def test_from_dict(self):
        this_input = {
            "module": {
                "name": "m0",
                "structured_name": "m0",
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
            structured_name="m0",
            constraints={},
            instances=1,
            registers=[],
        )
        under_test = ModuleEncapsulation(module=module_data)

        # mode="json" is required here: StructuredName's python-mode dump
        # returns the object itself rather than its string form (see
        # test_names.py's own test_pydantic_serialize), so a python-mode
        # dump can't be re-validated directly.
        dumped = ta.dump_python(under_test, mode="json")
        restored = ta.validate_python(dumped)

        assert restored == under_test
