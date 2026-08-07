#  Copyright (c) 2026 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map bit range data model for input and output."""

import re
import typing

import pydantic
import pydantic_core

BIT_RANGE_PATTERN = r"\[(?P<start>\d+):(?P<end>\d+)\]"

T = typing.TypeVar("T", bound="BitRangeData")


class BitRangeData:
    """A closed range of bit indices.

    Serializes to/from the compact YAML string form ``[start:end]``, e.g.
    ``[2:4]``.
    """

    start: int
    end: int

    def __init__(self: T, value: str) -> None:
        """Initialize the bit range.

        Args:
            value: the string value to parse, e.g. "[2:4]".
        """
        match = re.fullmatch(BIT_RANGE_PATTERN, value)
        if match is None:
            raise RuntimeError(f"Invalid bit range, {value}")

        self.start = int(match.group("start"))
        self.end = int(match.group("end"))

    @classmethod
    def from_indices(cls: typing.Type[T], start: int, end: int) -> T:
        """Construct a BitRange from integer start/end indices.

        Args:
            start: the start bit index.
            end: the end bit index.
        """
        return cls(f"[{start}:{end}]")

    def __str__(self: T) -> str:
        return f"[{self.start}:{self.end}]"

    def __repr__(self: T) -> str:
        return f"{self.__class__.__name__}({str(self)!r})"

    def __eq__(self: T, other: typing.Any) -> bool:
        if not isinstance(other, BitRangeData):
            return NotImplemented

        return (self.start == other.start) and (self.end == other.end)

    def __hash__(self: T) -> int:
        return hash(str(self))

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source_type: typing.Any, handler: pydantic.GetCoreSchemaHandler
    ) -> pydantic_core.CoreSchema:
        return pydantic_core.core_schema.no_info_after_validator_function(
            cls,
            handler(str),
            serialization=pydantic_core.core_schema.to_string_ser_schema(),
        )


OptionalBitRangeData = typing.Optional[BitRangeData]
