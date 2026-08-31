#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import copy
import json

import yaml

from registermap.core.io_model import (
    ConstraintCollection,
    FieldData,
    FieldEncapsulation,
    ModuleCollection,
    ModuleData,
    ModuleEncapsulation,
    RegisterData,
    RegisterEncapsulation,
    RegisterMap,
)
from registermap.core.io_model._bitmap import BitMapData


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


class TestRegisterMapLegacyKeyAlias:
    """specs/system/004-io-model-migration/ Slice MN0b: legacy register map
    YAML uses the camelCase key `nextModuleGlobalFieldIndex`. `RegisterMap`
    must accept it via `alias` + `populate_by_name`.
    """

    def test_model_validate_accepts_next_module_global_field_index_alias(self):
        under_test = RegisterMap.model_validate(
            {
                "memory_space": {},
                "modules": [],
                "nextModuleGlobalFieldIndex": 5,
            }
        )

        assert under_test.next_module_global_field_index == 5

    def test_model_dump_by_alias_emits_legacy_key(self):
        under_test = RegisterMap.model_validate(
            {
                "memory_space": {},
                "modules": [],
                "nextModuleGlobalFieldIndex": 5,
            }
        )

        assert (
            under_test.model_dump(by_alias=True)["nextModuleGlobalFieldIndex"]
            == 5
        )


class TestRegisterMapLoad:
    def test_module_missing_structured_name_gets_backfilled(self):
        legacy_data = {
            "memory_space": {},
            "modules": [
                {
                    "module": {
                        "name": "m0",
                        "constraints": {},
                        "instances": 1,
                        "registers": [],
                    }
                }
            ],
        }

        under_test = RegisterMap.load(legacy_data)

        assert str(under_test.modules[0].module.structured_name) == "m0"
        assert under_test.next_module_global_field_index == 1

    def test_multiple_modules_get_sequential_structured_names(self):
        legacy_data = {
            "memory_space": {},
            "modules": [
                {
                    "module": {
                        "name": "m0",
                        "constraints": {},
                        "instances": 1,
                        "registers": [],
                    }
                },
                {
                    "module": {
                        "name": "m1",
                        "constraints": {},
                        "instances": 1,
                        "registers": [],
                    }
                },
            ],
        }

        under_test = RegisterMap.load(legacy_data)

        assert str(under_test.modules[0].module.structured_name) == "m0"
        assert str(under_test.modules[1].module.structured_name) == "m1"
        assert under_test.next_module_global_field_index == 2

    def test_original_input_dict_is_not_mutated(self):
        legacy_data = {
            "memory_space": {},
            "modules": [
                {
                    "module": {
                        "name": "m0",
                        "constraints": {},
                        "instances": 1,
                        "registers": [],
                    }
                }
            ],
        }

        RegisterMap.load(legacy_data)

        assert "structured_name" not in legacy_data["modules"][0]["module"]

    def test_register_missing_structured_name_gets_backfilled(self):
        legacy_data = {
            "memory_space": {},
            "modules": [
                {
                    "module": {
                        "name": "m0",
                        "constraints": {},
                        "instances": 1,
                        "registers": [
                            {
                                "register": {
                                    "name": "r0",
                                    "constraints": {},
                                    "bit_fields": [],
                                    "bit_map": [],
                                }
                            }
                        ],
                    }
                }
            ],
        }

        under_test = RegisterMap.load(legacy_data)

        module = under_test.modules[0].module
        register = module.registers[0].register
        assert str(register.structured_name) == "m0.r0"
        assert module.next_register_index == 1

    def test_local_field_missing_structured_name_gets_backfilled(self):
        legacy_data = {
            "memory_space": {},
            "modules": [
                {
                    "module": {
                        "name": "m0",
                        "constraints": {},
                        "instances": 1,
                        "registers": [
                            {
                                "register": {
                                    "name": "r0",
                                    "constraints": {},
                                    "bit_fields": [
                                        {
                                            "field": {
                                                "name": "f0",
                                                "parent": "m0.r0",
                                                "reset_value": 0,
                                                "size": 8,
                                            }
                                        }
                                    ],
                                    "bit_map": [],
                                }
                            }
                        ],
                    }
                }
            ],
        }

        under_test = RegisterMap.load(legacy_data)

        module = under_test.modules[0].module
        register = module.registers[0].register
        field = register.bit_fields[0].field
        assert str(field.structured_name) == "m0.r0.f0"
        assert register.next_field_index == 1

    def test_global_field_shares_the_module_counter(self):
        legacy_data = {
            "memory_space": {},
            "modules": [
                {
                    "module": {
                        "name": "m0",
                        "constraints": {},
                        "instances": 1,
                        "registers": [
                            {
                                "register": {
                                    "name": "r0",
                                    "constraints": {},
                                    "bit_fields": [
                                        {
                                            "field": {
                                                "name": "my-global-field",
                                                "parent": None,
                                                "reset_value": 0,
                                                "size": 8,
                                            }
                                        }
                                    ],
                                    "bit_map": [],
                                }
                            }
                        ],
                    }
                },
                {
                    "module": {
                        "name": "m2",
                        "constraints": {},
                        "instances": 1,
                        "registers": [],
                    }
                },
            ],
        }

        under_test = RegisterMap.load(legacy_data)

        module1 = under_test.modules[0].module
        field = module1.registers[0].register.bit_fields[0].field
        module2 = under_test.modules[1].module

        assert str(module1.structured_name) == "m0"
        assert str(field.structured_name) == "m1"
        assert str(module2.structured_name) == "m2"
        assert under_test.next_module_global_field_index == 3

    def test_hand_written_legacy_yaml_fixture_loads_end_to_end(self):
        # A realistic legacy-shaped document (no structured_name/counter
        # fields anywhere), modeled on docs/getting-started-using-yaml.rst's
        # two-module global-field example: m0.r0 has a local field and
        # defines the global field; m1.r0 has no local fields and only
        # references the already-defined global field via its bit_map.
        # BitMapData.destination_id has always been required (unlike
        # structured_name, it isn't new to this feature), so it's already
        # populated here -- nothing to backfill for it, just confirming it
        # loads correctly alongside everything that does get backfilled.
        legacy_yaml = """
        memory_space: {}
        modules:
          - module:
              name: module1
              constraints: {}
              instances: 1
              registers:
                - register:
                    name: register1
                    constraints: {}
                    bit_fields:
                      - field:
                          name: my-field
                          parent: m0.r0
                          reset_value: 0
                          size: 3
                      - field:
                          name: my-global-field
                          parent: null
                          reset_value: 0
                          size: 6
                    bit_map:
                      - destination_id: m0.r0.f0
                        destination: '[0:2]'
                        source: '[2:4]'
                      - destination_id: m1
                        destination: '[3:5]'
                        source: '[5:7]'
          - module:
              name: module2
              constraints: {}
              instances: 1
              registers:
                - register:
                    name: other_register
                    constraints: {}
                    bit_fields: []
                    bit_map:
                      - destination_id: m1
                        destination: '[0:2]'
                        source: '[1:3]'
        """

        under_test = RegisterMap.load(yaml.safe_load(legacy_yaml))

        module1 = under_test.modules[0].module
        register1 = module1.registers[0].register
        local_field = register1.bit_fields[0].field
        global_field = register1.bit_fields[1].field
        module2 = under_test.modules[1].module
        other_register = module2.registers[0].register

        assert str(module1.structured_name) == "m0"
        assert str(register1.structured_name) == "m0.r0"
        assert str(local_field.structured_name) == "m0.r0.f0"
        # module1 (m0), register1 (m0.r0), local_field (m0.r0.f0) consume
        # the module/global-field counter's m0 slot only once (for
        # module1); global_field is the next shared-counter assignment.
        assert str(global_field.structured_name) == "m1"
        assert str(module2.structured_name) == "m2"
        assert str(other_register.structured_name) == "m2.r0"
        assert under_test.next_module_global_field_index == 3

        # bit_map entries were already valid (destination_id predates
        # structured_name) and load through unchanged.
        assert str(register1.bit_map[0].destination_id) == "m0.r0.f0"
        assert str(register1.bit_map[1].destination_id) == "m1"
        assert str(other_register.bit_map[0].destination_id) == "m1"


class TestRegisterMapRenameRoundTrip:
    def test_structured_name_references_survive_save_rename_save_reload(
        self,
    ):
        # core/io_model has no canonical_id of its own -- canonical_id is
        # a legacy structure/elements/ concept derived from `name`. So
        # here, "name reflects the rename" stands in for "canonical_id-
        # based lookups reflect the rename" from task 13's acceptance
        # criterion; this test is scoped to core/io_model only.
        next_module_global_field_index = 0
        module_only, next_module_global_field_index = ModuleData.create(
            next_module_global_field_index,
            name="module1",
            constraints=ConstraintCollection(),
            instances=1,
            registers=[],
        )

        register_only, next_register_index = RegisterData.create(
            module_only.structured_name,
            0,
            name="register1",
            constraints=ConstraintCollection(),
            bit_fields=[],
            bit_map=[],
        )

        field, next_field_index = FieldData.create_local(
            register_only.structured_name,
            0,
            name="field1",
            reset_value=0,
            size=8,
        )

        bitmap = BitMapData.create(
            field.structured_name, destination="[0:2]", source="[0:2]"
        )

        register = register_only.model_copy(
            update={
                "bit_fields": [FieldEncapsulation(field=field)],
                "bit_map": [bitmap],
                "next_field_index": next_field_index,
            }
        )
        module = module_only.model_copy(
            update={
                "registers": [RegisterEncapsulation(register=register)],
                "next_register_index": next_register_index,
            }
        )

        register_map = RegisterMap(
            memory_space={},
            modules=[ModuleEncapsulation(module=module)],
            next_module_global_field_index=next_module_global_field_index,
        )

        # Save.
        saved = register_map.model_dump(mode="json")

        # Rename via the saved data, without mutating the original save.
        saved_copy = copy.deepcopy(saved)
        renamed_register = saved_copy["modules"][0]["module"]["registers"][0][
            "register"
        ]
        renamed_register["name"] = "renamed_register"
        renamed_register["bit_fields"][0]["field"]["name"] = "renamed_field"

        # Save again (already plain-JSON-shaped from model_dump).
        resaved = json.loads(json.dumps(saved_copy))

        # Reload.
        reloaded = RegisterMap.load(resaved)

        reloaded_module = reloaded.modules[0].module
        reloaded_register = reloaded_module.registers[0].register
        reloaded_field = reloaded_register.bit_fields[0].field

        original_register = saved["modules"][0]["module"]["registers"][0][
            "register"
        ]
        original_field = original_register["bit_fields"][0]["field"]

        assert str(reloaded_module.structured_name) == "m0"
        assert str(reloaded_register.structured_name) == "m0.r0"
        assert reloaded_register.name == "renamed_register"
        assert str(reloaded_field.structured_name) == "m0.r0.f0"
        assert reloaded_field.name == "renamed_field"

        # structured_name-based references are byte-for-byte unchanged
        # despite the rename of the elements they reference.
        assert str(reloaded_field.parent) == "m0.r0"
        assert str(reloaded_register.bit_map[0].destination_id) == "m0.r0.f0"

        # Confirm those references match what was captured before the
        # rename, not just expected literals.
        assert str(reloaded_field.parent) == original_field["parent"]
        assert (
            str(reloaded_register.bit_map[0].destination_id)
            == original_register["bit_map"][0]["destination_id"]
        )
