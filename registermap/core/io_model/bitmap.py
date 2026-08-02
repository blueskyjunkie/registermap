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
    destination_id: StructuredName

    destination: typing.Tuple[int, int]
    source: typing.Tuple[int, int]


BitMapCollection = typing.List[BitMapData]
