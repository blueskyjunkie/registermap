#
# Copyright 2018 Russell Smiley
#
# This file is part of registerMap.
#
# registerMap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registerMap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
#

from .description import CommonDescriptionParameterTests
from .field_interval import CommonFieldIntervalTests
from .fields import CommonFieldTests
from .mode import CommonModeParameterTests
from .name import CommonNameParameterTests
from .public import CommonPublicParameterTests
from .size_bits import CommonSizeBitsTests
from .summary import CommonSummaryParameterTests
from .user_defined_parameters import CommonUserDefinedParameterTests
from .yaml_io import CommonYamlIoTests

__all__ = [
    "CommonDescriptionParameterTests",
    "CommonFieldIntervalTests",
    "CommonFieldTests",
    "CommonModeParameterTests",
    "CommonNameParameterTests",
    "CommonPublicParameterTests",
    "CommonSizeBitsTests",
    "CommonSummaryParameterTests",
    "CommonUserDefinedParameterTests",
    "CommonYamlIoTests",
]
