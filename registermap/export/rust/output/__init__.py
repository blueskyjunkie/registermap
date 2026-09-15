#
# Copyright 2018 Russell Smiley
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

"""Register map Rust export output template classes."""

from .identifiers import validate_identifiers  # noqa: F401
from .lib import LibTemplates  # noqa: F401
from .memory import MemoryTemplates  # noqa: F401
from .module import ModuleTemplates  # noqa: F401
from .peripherals import PeripheralsTemplates  # noqa: F401
