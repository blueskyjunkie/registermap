#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map module data model for input and output."""

import typing

import pydantic

from ._constraints import ConstraintCollection
from ._default_values import DEFAULT_EMPTY_TEXT
from ._names import OptionalStructuredName, StructuredName
from ._register import RegisterCollection


class ModuleData(pydantic.BaseModel):
    # specs/system/004-io-model-migration/ Slice UD0: user-defined parameters
    # now ride a declared `user_defined` sub-member populated by
    # `io_model.RegisterMap.load()`'s pre-validate raw-dict sweep;
    # `extra="ignore"` (over `forbid`) so an unknown key from a newer build is
    # not a hard load error. populate_by_name=True lets model_validate accept
    # the legacy on-disk camelCase keys (structuredName, nextRegisterIndex) that
    # the pydantic.Field(alias=...) declarations below map -- the same
    # technique RegisterData and ConstraintCollection use (see AGENTS.md
    # "Ongoing migration to pydantic").
    model_config = pydantic.ConfigDict(
        extra="ignore",
        populate_by_name=True,
    )

    description: str = DEFAULT_EMPTY_TEXT
    summary: str = DEFAULT_EMPTY_TEXT

    name: typing.Optional[str] = None
    structured_name: OptionalStructuredName = pydantic.Field(
        default=None, alias="structuredName"
    )

    constraints: ConstraintCollection

    instances: int = 1
    registers: RegisterCollection

    next_register_index: int = pydantic.Field(
        default=0, alias="nextRegisterIndex"
    )

    user_defined: dict[str, typing.Any] = pydantic.Field(
        default_factory=dict, alias="userDefined"
    )

    # specs/system/004-io-model-migration/ Bugfix (found during RM5.6 audit):
    # RM5.5 (commit a0f52b9) moved the real production YAML validation path
    # through `RegisterMapData.load()`'s single `model_validate` call,
    # bypassing the dict-level pre-checks in the now-unreachable
    # `Module.from_yaml_data` direct-call path (line 864-865 in
    # registermap/core/elements/module/_module.py). This validator re-gates the
    # missing-name case at the model level so `mode="before"` pydantic
    # validators intercept the raw dict before `Optional[str] = None` silently
    # substitutes None for any missing "name" key. A `mode="after"` validator
    # cannot distinguish "key omitted" from "key present with explicit null"
    # once Optional resolution has run.
    @pydantic.model_validator(mode="before")
    @classmethod
    def _validate_name_present(cls, data: typing.Any) -> typing.Any:
        # Defensive: pydantic mode="before" validators can receive non-dict
        # input in edge cases (e.g., already a model instance during a
        # field-level re-validation); only check the key if data is actually
        # a dict.
        if isinstance(data, dict) and "name" not in data:
            raise ValueError("Parameter is not in yaml data, 'name'")
        return data

    # specs/system/004-io-model-migration/ RM6: field_serializers to force
    # stringification of types that model_dump() leaves as objects.
    @pydantic.field_serializer("structured_name")
    def _serialize_structured_name(
        self, value: OptionalStructuredName
    ) -> typing.Optional[str]:
        return str(value) if value is not None else None

    @classmethod
    def create(
        cls: typing.Type["ModuleData"],
        next_module_global_field_index: int,
        **kwargs: typing.Any,
    ) -> typing.Tuple["ModuleData", int]:
        """Construct a ModuleData, assigning its structured_name.

        Args:
            next_module_global_field_index: the current value of the
                owning `RegisterMap`'s persisted next-available-index
                counter for this shared module/global-field scope.
            **kwargs: the remaining `ModuleData` fields.

        Returns:
            The newly constructed `ModuleData`, and the counter value the
            caller should persist on the owning `RegisterMap` for the next
            assignment.
        """
        structured_name, next_index = StructuredName.next_module_global_field(
            next_module_global_field_index
        )
        return (
            cls(structured_name=str(structured_name), **kwargs),
            next_index,
        )


class ModuleEncapsulation(pydantic.BaseModel):
    module: ModuleData
