#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import re
import typing

import pydantic
import pydantic_core

MODULE_GLOBAL_FIELD_PATTERN = r"m\d+"
REGISTER_PATTERN = r"r\d+"
FIELD_PATTERN = r"f\d+"

STRUCTURED_NAME_PATTERN = (
    r"(?P<module_global_field>{module_global_field})"
    r"(\.(?P<register>{register})"
    r"(\.(?P<field>{field}))?"
    r")?"
).format(
    module_global_field=MODULE_GLOBAL_FIELD_PATTERN,
    register=REGISTER_PATTERN,
    field=FIELD_PATTERN,
)

T = typing.TypeVar("T", bound="StructuredName")


class StructuredName:
    """Structured name of a register map element.

    Indicates parent elements, if any.
    """

    module_global_field: str
    register: typing.Optional[str]
    field: typing.Optional[str]

    def __init__(self: T, value: str) -> None:
        """Initialize the structured name.

        Args:
            value: the value to assign to the structured name.
        """
        match = re.fullmatch(STRUCTURED_NAME_PATTERN, value)
        if match is None:
            raise RuntimeError(
                f"Invalid structured register map element name, {value}"
            )
        else:
            self.module_global_field = match.group("module_global_field")
            self.register = match.group("register")
            self.field = match.group("field")

    @classmethod
    def from_indices(
        cls: typing.Type[T],
        module_global_field: int,
        register: typing.Optional[int] = None,
        field: typing.Optional[int] = None,
    ) -> T:
        """Construct a StructuredName from integer indices.

        Args:
            module_global_field: module or global-field index.
            register: register index, if this identifies a register or a
                local field.
            field: local field index. Requires `register` to also be given.
        """
        if (field is not None) and (register is None):
            raise RuntimeError(
                "A field index requires a register index to also be given"
            )

        value = f"m{module_global_field}"
        if register is not None:
            value += f".r{register}"
            if field is not None:
                value += f".f{field}"

        return cls(value)

    @staticmethod
    def next_module_global_field(
        next_index: int,
    ) -> typing.Tuple["StructuredName", int]:
        """Assign the next module/global-field index and bump the counter.

        Args:
            next_index: the current value of the caller's persisted
                next-available-index counter for this scope.

        Returns:
            The newly assigned `StructuredName`, and the counter value the
            caller should persist for the next assignment.
        """
        return (
            StructuredName.from_indices(module_global_field=next_index),
            next_index + 1,
        )

    @staticmethod
    def next_register(
        module_global_field: "StructuredName",
        next_index: int,
    ) -> typing.Tuple["StructuredName", int]:
        """Assign the next register index, scoped to a module.

        Args:
            module_global_field: the parent module's `StructuredName`.
            next_index: the current value of the parent module's persisted
                next-available-register-index counter.

        Returns:
            The newly assigned `StructuredName`, and the counter value the
            caller should persist on the parent module for the next
            assignment.
        """
        return (
            StructuredName(f"{module_global_field}.r{next_index}"),
            next_index + 1,
        )

    @staticmethod
    def next_field(
        register: "StructuredName",
        next_index: int,
    ) -> typing.Tuple["StructuredName", int]:
        """Assign the next local-field index, scoped to a register.

        Args:
            register: the parent register's `StructuredName`.
            next_index: the current value of the parent register's persisted
                next-available-field-index counter.

        Returns:
            The newly assigned `StructuredName`, and the counter value the
            caller should persist on the parent register for the next
            assignment.
        """
        return (
            StructuredName(f"{register}.f{next_index}"),
            next_index + 1,
        )

    def __str__(self: T) -> str:
        return self.__generate_structured_string()

    def __eq__(self: T, other: typing.Any) -> bool:
        if not isinstance(other, StructuredName):
            return NotImplemented

        return str(self) == str(other)

    def __hash__(self: T) -> int:
        return hash(str(self))

    def __generate_structured_string(self: T):
        """Generate string representation of the structured name."""
        if self.register is None:
            value = self.module_global_field
        elif self.field is None:
            value = f"{self.module_global_field}.{self.register}"
        else:
            value = f"{self.module_global_field}.{self.register}.{self.field}"

        return value

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source_type: typing.Any, handler: pydantic.GetCoreSchemaHandler
    ) -> pydantic_core.CoreSchema:
        return pydantic_core.core_schema.no_info_after_validator_function(
            cls,
            handler(str),
            serialization=pydantic_core.core_schema.to_string_ser_schema(),
        )


OptionalStructuredName = typing.Optional[StructuredName]
