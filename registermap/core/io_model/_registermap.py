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
from ._memory import MemoryConfiguration
from ._module import ModuleEncapsulation
from ._names import StructuredName

ModuleCollection = typing.List[ModuleEncapsulation]


class RegisterMap(pydantic.BaseModel):
    """Define the top-level register map data model.

    ``populate_by_name`` allows ``model_validate`` to accept the legacy
    camelCase key ``nextModuleGlobalFieldIndex`` (aliased on the field
    below). No ``extra="allow"``: top-level RegisterMap user-defined
    parameters are out of scope for this spec and spec 012.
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
        assigned at creation time. `next_*_index` counter fields don't
        need special handling -- they already default to 0 via pydantic
        -- except that backfilling structured_name values consumes
        indices those counters must then reflect, so callers can safely
        create more elements after loading without colliding with what
        was just backfilled.

        Args:
            data: raw register map data, e.g. from `yaml.safe_load`.
        """
        data = copy.deepcopy(data)
        next_module_global_field_index = data.get(
            "next_module_global_field_index", 0
        )

        for module_encapsulation in data.get("modules", []):
            module_dict = module_encapsulation["module"]
            if "structured_name" not in module_dict:
                structured_name, next_module_global_field_index = (
                    StructuredName.next_module_global_field(
                        next_module_global_field_index
                    )
                )
                module_dict["structured_name"] = str(structured_name)

            module_structured_name = StructuredName(
                module_dict["structured_name"]
            )
            next_register_index = module_dict.get("next_register_index", 0)

            for register_encapsulation in module_dict.get("registers", []):
                register_dict = register_encapsulation["register"]
                if "structured_name" not in register_dict:
                    structured_name, next_register_index = (
                        StructuredName.next_register(
                            module_structured_name, next_register_index
                        )
                    )
                    register_dict["structured_name"] = str(structured_name)

                register_structured_name = StructuredName(
                    register_dict["structured_name"]
                )
                next_field_index = register_dict.get("next_field_index", 0)

                for field_encapsulation in register_dict.get("bit_fields", []):
                    field_dict = field_encapsulation["field"]
                    if "structured_name" in field_dict:
                        continue

                    if field_dict.get("parent") is not None:
                        structured_name, next_field_index = (
                            StructuredName.next_field(
                                register_structured_name, next_field_index
                            )
                        )
                    else:
                        structured_name, next_module_global_field_index = (
                            StructuredName.next_module_global_field(
                                next_module_global_field_index
                            )
                        )
                    field_dict["structured_name"] = str(structured_name)

                register_dict["next_field_index"] = next_field_index

            module_dict["next_register_index"] = next_register_index

        data["next_module_global_field_index"] = next_module_global_field_index

        return cls.model_validate(data)
