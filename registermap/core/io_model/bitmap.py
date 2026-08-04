#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map bit map data model for input and output."""

import typing

import pydantic

from ._names import StructuredName


class BitMapData(pydantic.BaseModel):
    model_config = {"use_attribute_docstrings": True}

    destination_id: StructuredName
    """Structured name of the destination element."""

    destination: typing.Tuple[int, int]
    """Bit index map for the destination element."""
    source: typing.Tuple[int, int]
    """Bit index map for the source element."""

    @classmethod
    def create(
        cls: typing.Type["BitMapData"],
        target: StructuredName,
        destination: typing.Tuple[int, int],
        source: typing.Tuple[int, int],
    ) -> "BitMapData":
        """Construct a BitMapData referencing an existing element.

        `BitMapData` never has a `structured_name` of its own (it's an
        unnamed mapping record, not a module/register/field) -- `target`
        is the `structured_name` of the module/register/field it points
        *at*, the same reference role `FieldData.parent` plays.

        Args:
            target: the referenced element's `StructuredName`.
            destination: bit index range within the target element.
            source: bit index range within the containing register.
        """
        return cls(
            destination_id=str(target),
            destination=destination,
            source=source,
        )


BitMapCollection = typing.List[BitMapData]
