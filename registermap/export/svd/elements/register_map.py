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

"""Register map view for SVD export."""

import typing

from ....export.base import RegisterMapBase
from .field import Field
from .memory import Memory
from .module import Module
from .register import Register

SVD_TYPE_CONFIGURATION: typing.Dict[str, type] = {
    "field": Field,
    "memory": Memory,
    "module": Module,
    "register": Register,
}


class RegisterMap(RegisterMapBase):
    """Representation of a RegisterMap for SVD output."""

    def __init__(self, name: str, registermap_element: typing.Any) -> None:
        super().__init__(name, registermap_element, SVD_TYPE_CONFIGURATION)
