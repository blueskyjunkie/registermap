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

import typing

from ..base import OutputBase


class Output(OutputBase):
    """
    Export a Rust representation of the register map.
    """

    def generate(
        self, registermap: typing.Any, registermap_name: str
    ) -> typing.Any:
        """
        Export the register map representation.

        :param registermap: A RegisterMap instance for export.
        :param registermap_name: A public name for the register map used in
        source code file structure and object names.
        """
        raise NotImplementedError("Rust export generation not yet implemented")
