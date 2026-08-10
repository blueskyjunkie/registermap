#  Copyright (c) 2023 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

"""Core register map constraint data model for input and output."""

import pydantic

from ..memory import OptionalMemorySize

FixedAddressConstraint = OptionalMemorySize
FixedSizeConstraint = OptionalMemorySize
MemoryAlignmentConstraint = OptionalMemorySize


class ConstraintCollection(pydantic.BaseModel):
    """Define constraint types for memory addressable elements.

    Field aliases match the legacy YAML key names used by
    ``core.constraints.ConstraintTable`` (``registermap/core/constraints/``)
    so that its ``to_yaml_data``/``from_yaml_data`` can delegate to
    ``model_dump(by_alias=True)``/``model_validate`` without changing the
    on-disk register map format. ``populate_by_name`` keeps the snake_case
    field names usable directly (as the rest of ``io_model`` does).
    """

    model_config = pydantic.ConfigDict(populate_by_name=True)

    fixed_address: FixedAddressConstraint = pydantic.Field(
        default=None, alias="fixedAddress"
    )
    fixed_size: FixedSizeConstraint = pydantic.Field(
        default=None, alias="fixedSize"
    )
    memory_alignment: MemoryAlignmentConstraint = pydantic.Field(
        default=None, alias="alignment"
    )
