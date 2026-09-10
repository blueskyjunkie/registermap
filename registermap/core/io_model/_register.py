#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map register data model for input and output."""

import enum
import typing
import warnings

import pydantic

from ._bitmap import BitMapCollection
from ._constraints import ConstraintCollection
from ._default_values import DEFAULT_EMPTY_TEXT
from ._field import FieldCollection
from ._names import OptionalStructuredName, StructuredName


class Modes(str, enum.Enum):
    # specs/system/004-io-model-migration/ RN3: aligned to the legacy
    # ModeParameter valid set (registermap/core/elements/register/
    # _parameters.py) so the model accepts/serializes every real mode.
    RO = "ro"
    RW = "rw"
    WO = "wo"
    W1C = "w1c"
    W0C = "w0c"


class RegisterData(pydantic.BaseModel):
    # specs/system/004-io-model-migration/ Slice UD0: user-defined parameters
    # now ride a declared `user_defined` sub-member populated by
    # `io_model.RegisterMap.load()`'s pre-validate raw-dict sweep;
    # `extra="ignore"` (over `forbid`) so an unknown key from a newer build is
    # not a hard load error.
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

    bit_fields: FieldCollection = pydantic.Field(alias="bitFields")
    bit_map: BitMapCollection = pydantic.Field(alias="bitmap")
    is_global: bool = pydantic.Field(default=False, alias="global")
    is_public: bool = pydantic.Field(default=True, alias="public")
    mode: Modes = pydantic.Field(default=Modes.RW, alias="mode")

    next_field_index: int = pydantic.Field(default=0, alias="nextFieldIndex")

    user_defined: dict[str, typing.Any] = pydantic.Field(
        default_factory=dict, alias="userDefined"
    )

    @classmethod
    def create(
        cls: typing.Type["RegisterData"],
        module_global_field: "StructuredName",
        next_register_index: int,
        **kwargs: typing.Any,
    ) -> typing.Tuple["RegisterData", int]:
        """Construct a RegisterData, assigning its structured_name.

        Args:
            module_global_field: the parent module's `StructuredName`.
            next_register_index: the current value of the parent module's
                persisted next-available-register-index counter.
            **kwargs: the remaining `RegisterData` fields.

        Returns:
            The newly constructed `RegisterData`, and the counter value the
            caller should persist on the parent module for the next
            assignment.
        """
        structured_name, next_index = StructuredName.next_register(
            module_global_field, next_register_index
        )
        return (
            cls(structured_name=str(structured_name), **kwargs),
            next_index,
        )


# `pydantic.BaseModel` picks up `abc.ABCMeta.register` through its
# metaclass, so pydantic's shadowing check -- a plain `hasattr(base,
# "register")` -- reports a field named `register` as shadowing a parent
# attribute. The collision is class-level only (ABCMeta's virtual subclass
# registration, which this model never uses); the field itself resolves
# normally on instances and serializes under the `register` key that the
# YAML schema requires. pydantic exposes no field or config option to mark
# the shadowing as deliberate, so the warning is filtered where it is
# raised rather than renaming the field or aliasing it.
with warnings.catch_warnings():
    warnings.filterwarnings(
        "ignore",
        message=r'Field name "register" in "RegisterEncapsulation" shadows',
        category=UserWarning,
    )

    class RegisterEncapsulation(pydantic.BaseModel):
        register: RegisterData


RegisterCollection = typing.List[RegisterEncapsulation]
