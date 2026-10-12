#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map module data model for input and output."""

import typing

import pydantic

from ...exceptions import ConfigurationError
from ._constraints import ConstraintCollection
from ._default_values import DEFAULT_EMPTY_TEXT
from ._names import OptionalStructuredName, StructuredName
from ._register import RegisterCollection


def validate_instances(value: typing.Any) -> None:
    """Check a module instance count before any coercion or write.

    Shared by `ModuleData` load validation and `Module.__setitem__` so the
    rule cannot drift between the YAML/model path and the live element path.

    Args:
        value: The candidate instance count, as given (not yet coerced).

    Raises:
        ConfigurationError: when `value` is not an int (a bool counts as not
            an int) or is less than 1.
    """
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigurationError(
            "Module instances must be an int, not {0}".format(type(value))
        )
    if value < 1:
        raise ConfigurationError(
            "Module instances must be at least 1, not {0}".format(value)
        )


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

    instances: int = pydantic.Field(default=1, ge=1)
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
    # replacing the deleted `Module.from_yaml_data` direct-call path that
    # previously performed dict-level pre-checks. This validator re-gates the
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

    # A non-int or non-positive instance count raises ConfigurationError rather
    # than the pydantic.ValidationError that `ge=1` alone would produce, so
    # loading and Module.__setitem__ fail with the same exception type.
    # mode="before" runs ahead of pydantic's lax int coercion ("2" -> 2,
    # 2.0 -> 2, True -> 1) and of the `ge` constraint, which is then only a
    # schema declaration.
    @pydantic.field_validator("instances", mode="before")
    @classmethod
    def _validate_instances(cls, value: typing.Any) -> typing.Any:
        validate_instances(value)
        return value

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
