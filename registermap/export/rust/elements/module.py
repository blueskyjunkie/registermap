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

from ....export.base import ModuleBase
from .field import Field  # noqa: F401
from .register import Register  # noqa: F401


class Module(ModuleBase):
    def __init__(self, module_element, RegisterType, FieldType):
        super().__init__(module_element, RegisterType, FieldType)

    @property
    def address(self):
        """
        The absolute base address of the module formatted for Rust, in
        hexadecimal.
        """
        return hex(self._element.base_address)

    @property
    def offset(self):
        """
        The offset of the module formated for Rust, relative to the base address
        of the register map.
        """
        return hex(self._element.offset)
