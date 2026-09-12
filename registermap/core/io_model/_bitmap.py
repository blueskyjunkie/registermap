#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map bit map data model for input and output."""

import typing

import pydantic

from ._bitrange import BitRangeData
from ._names import StructuredName


def _coerce_destination_id(
    value: typing.Union[StructuredName, str],
) -> typing.Union[StructuredName, str]:
    # RN10 (specs/system/004-io-model-migration/): a destination that
    # hasn't been assigned a structured_name yet (e.g. no parent module) is
    # identified by its legacy canonical_id instead -- a plain string that
    # doesn't match StructuredName's pattern. StructuredName's own
    # constructor raises RuntimeError (not ValueError) for those, which
    # would abort pydantic's usual union-member fallback, so the fallback is
    # done explicitly here via a PlainValidator instead of relying on
    # pydantic's smart-union dispatch.
    if isinstance(value, StructuredName):
        return value
    try:
        return StructuredName(value)
    except RuntimeError:
        return value


class BitMapData(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(
        use_attribute_docstrings=True,
        populate_by_name=True,
    )

    destination_id: typing.Annotated[
        typing.Union[StructuredName, str],
        pydantic.PlainValidator(_coerce_destination_id),
    ] = pydantic.Field(alias="destinationId")
    """Structured name of the destination element, or its canonical_id if a
    structured_name hasn't been assigned yet."""

    destination: BitRangeData
    """Bit index map for the destination element."""
    source: BitRangeData
    """Bit index map for the source element."""

    # specs/system/004-io-model-migration/ RM6: field_serializers forcing
    # plain-string output unconditionally (regardless of dump mode), matching
    # the shape core/bits/_bitmap.py's legacy BitMap.to_yaml_data() already
    # emits. A SINGLE outer python-mode model_dump(by_alias=True,
    # exclude_none=True) will correctly render the entire tree.
    @pydantic.field_serializer("destination_id")
    def _serialize_destination_id(
        self, value: typing.Union[StructuredName, str]
    ) -> str:
        return str(value)

    @pydantic.field_serializer("destination")
    def _serialize_destination(self, value: BitRangeData) -> str:
        return str(value)

    @pydantic.field_serializer("source")
    def _serialize_source(self, value: BitRangeData) -> str:
        return str(value)

    @classmethod
    def create(
        cls: typing.Type["BitMapData"],
        target: typing.Union[StructuredName, str],
        destination: BitRangeData,
        source: BitRangeData,
    ) -> "BitMapData":
        """Construct a BitMapData referencing an existing element.

        `BitMapData` never has a `structured_name` of its own (it's an
        unnamed mapping record, not a module/register/field) -- `target`
        is the `structured_name` of the module/register/field it points
        *at*, the same reference role `FieldData.parent` plays. RN10
        (specs/system/004-io-model-migration/): `target` may also be a plain
        canonical_id string, for a destination that hasn't been assigned a
        structured_name yet.

        Args:
            target: the referenced element's `StructuredName`, or its
                canonical_id if it doesn't have one yet.
            destination: bit index range within the target element.
            source: bit index range within the containing register.
        """
        return cls(
            destination_id=str(target),
            destination=destination,
            source=source,
        )


BitMapCollection = typing.List[BitMapData]
