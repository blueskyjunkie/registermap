#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map data model for input and output."""

import copy
import typing

import pydantic

from ._default_values import DEFAULT_EMPTY_TEXT
from ._field import FieldData
from ._memory import MemoryConfiguration
from ._module import ModuleData, ModuleEncapsulation
from ._names import StructuredName
from ._register import RegisterData

ModuleCollection = typing.List[ModuleEncapsulation]


class RegisterMap(pydantic.BaseModel):
    """Define the top-level register map data model.

    ``populate_by_name`` allows ``model_validate`` to accept the legacy
    camelCase key ``nextModuleGlobalFieldIndex`` (aliased on the field
    below). No ``extra="allow"``: top-level RegisterMap user-defined
    parameters are out of scope for this spec.
    """

    model_config = pydantic.ConfigDict(populate_by_name=True)

    description: str = DEFAULT_EMPTY_TEXT
    summary: str = DEFAULT_EMPTY_TEXT

    memory_space: MemoryConfiguration
    modules: ModuleCollection

    next_module_global_field_index: int = pydantic.Field(
        default=0, alias="nextModuleGlobalFieldIndex"
    )

    @classmethod
    def load(cls: typing.Type["RegisterMap"], data: dict) -> "RegisterMap":
        """Load a RegisterMap, backfilling structured_name for legacy data.

        A document that predates structured_name (FR-8, constitution.md
        §6) has no structured_name/counter fields at all. Missing
        structured_name values are assigned in file-encounter order via
        the same `StructuredName.next_*` staticmethods normal creation
        uses, so backfilled indices are indistinguishable from ones
        assigned at creation time. Operates on alias-normalized keys by
        calling `model_validate` first (which accepts both legacy camelCase
        on-disk keys via pydantic's alias mechanism and snake_case field
        names via `populate_by_name=True`), then walks the validated model
        to backfill missing `structured_name` values and update counters
        consistently.

        Args:
            data: raw register map data, e.g. from `yaml.safe_load`.
        """
        # Raw-dict sweep: fold unknown keys into user_defined before
        # model_validate. io_model.RegisterMap.load() is the sole raw-dict
        # → model_validate entry point for ModuleData/RegisterData/FieldData
        # (audited 26a.2 — wrapper __base construction uses direct kw-arg
        # constructors, not model_validate of raw YAML). Any future raw-dict
        # validate site for these models must route through this sweep or
        # replicate it, or extra="ignore" will silently drop user params.
        data_copy = copy.deepcopy(data)

        # Build known-key sets for each model (field names ∪ aliases ∪
        # "userDefined"). Use superset (include both field names and aliases)
        # to avoid misfiling valid snake_case keys under populate_by_name=True.
        def _build_known_keys(model_class: typing.Any) -> set[str]:
            known = set(model_class.model_fields.keys())
            known |= {
                f.alias
                for f in model_class.model_fields.values()
                if f.alias is not None
            }
            known.add("userDefined")
            return known

        module_known = _build_known_keys(ModuleData)
        register_known = _build_known_keys(RegisterData)
        field_known = _build_known_keys(FieldData)

        # Sweep modules
        for module_entry in data_copy.get("modules") or []:
            module_block = module_entry.get("module", {})
            for key in list(module_block.keys()):
                if key not in module_known and not key.startswith("_"):
                    module_block.setdefault("userDefined", {})[key] = (
                        module_block.pop(key)
                    )

            # Sweep registers within this module
            for register_entry in module_block.get("registers") or []:
                register_block = register_entry.get("register", {})
                for key in list(register_block.keys()):
                    if key not in register_known and not key.startswith("_"):
                        register_block.setdefault("userDefined", {})[key] = (
                            register_block.pop(key)
                        )

                # Sweep fields within this register. Check both "bitFields"
                # (legacy on-disk) and "bit_fields" (snake_case fixtures).
                bit_fields_key = None
                if "bitFields" in register_block:
                    bit_fields_key = "bitFields"
                elif "bit_fields" in register_block:
                    bit_fields_key = "bit_fields"

                if bit_fields_key:
                    for field_entry in register_block.get(bit_fields_key) or []:
                        field_block = field_entry.get("field", {})
                        for key in list(field_block.keys()):
                            if key not in field_known and not key.startswith(
                                "_"
                            ):
                                field_block.setdefault("userDefined", {})[
                                    key
                                ] = field_block.pop(key)

        # Validate and normalize aliases in a single pass: camelCase
        # on-disk keys (bitFields, nextRegisterIndex, etc.) are mapped
        # to their snake_case field names, and counters/names from the
        # on-disk doc (if present) are already populated in the model.
        validated: RegisterMap = cls.model_validate(data_copy)

        # Extract and potentially update the module/global-field counter
        # from the validated model (present for post-006 docs, defaults 0
        # for pre-006 ones).
        next_module_global_field_index: int = (
            validated.next_module_global_field_index
        )

        # Walk the validated model's modules and registers, backfilling
        # structured_name for any element that lacks one. In-place mutation
        # here (structured_name: None → StructuredName, next_*_index counter
        # updates) is safe: no model validator reads the mutated fields
        # (FieldData's after-validator touches size/reset_value only), so no
        # re-validate is needed.
        for module_encapsulation in validated.modules:
            module: ModuleData = module_encapsulation.module

            # Backfill module structured_name if missing.
            if module.structured_name is None:
                structured_name, next_module_global_field_index = (
                    StructuredName.next_module_global_field(
                        next_module_global_field_index
                    )
                )
                module.structured_name = structured_name

            # After backfill/validation: module.structured_name is non-None.
            assert module.structured_name is not None

            # Seed the per-module register counter from the validated model.
            next_register_index: int = module.next_register_index

            for register_encapsulation in module.registers:
                register: RegisterData = register_encapsulation.register

                # Backfill register structured_name if missing.
                if register.structured_name is None:
                    structured_name, next_register_index = (
                        StructuredName.next_register(
                            module.structured_name, next_register_index
                        )
                    )
                    register.structured_name = structured_name

                # After backfill/validation: structured_name is non-None.
                assert register.structured_name is not None

                # Seed the per-register field counter from the validated
                # model.
                next_field_index: int = register.next_field_index

                for field_encapsulation in register.bit_fields:
                    field: FieldData = field_encapsulation.field

                    # Skip fields that already have a structured_name.
                    if field.structured_name is not None:
                        continue

                    # Distinguish local vs. global fields by parent: local
                    # fields have a parent (the containing register's
                    # structured_name or canonical_id), global fields do not.
                    if field.parent is not None:
                        structured_name, next_field_index = (
                            StructuredName.next_field(
                                register.structured_name, next_field_index
                            )
                        )
                    else:
                        structured_name, next_module_global_field_index = (
                            StructuredName.next_module_global_field(
                                next_module_global_field_index
                            )
                        )

                    field.structured_name = structured_name

                # Persist the updated field counter back to the register.
                register.next_field_index = next_field_index

            # Persist the updated register counter back to the module.
            module.next_register_index = next_register_index

        # Persist the updated module/global-field counter back to the map.
        validated.next_module_global_field_index = (
            next_module_global_field_index
        )

        return validated
