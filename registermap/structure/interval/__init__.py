"""
Definition of interval.
"""
#
# Copyright 2017 Russell Smiley
#
# This file is part of registermap.
#
# registermap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registermap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registermap.  If not, see <http://www.gnu.org/licenses/>.
#

"""Define register map intervals."""

from .contiguous import makeContiguous  # noqa: F401
from .element import ClosedIntegerInterval  # noqa: F401
from .overlap import anyOverlap, isEncapsulated, isOverlap  # noqa: F401
from .sort import sortIntervals  # noqa: F401
