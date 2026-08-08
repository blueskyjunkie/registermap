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

import typing

from ...exceptions import ConfigurationError
from ._element_set import ElementSet


class FieldSet(ElementSet):
    def __init__(self) -> None:
        super().__init__()

    def add(self, bit_field: typing.Any) -> None:
        """Add a specified bit field.

        :param bit_field:
        :return:
        """
        global_state_of_same_name = self.find_global_state_same_name(
            bit_field["name"]
        )

        if (not any(global_state_of_same_name)) or (not bit_field["global"]):
            # A non-global bit field must always be added. A global bit field
            # can only be added if there is no existing global bit field with
            # that name.
            super().add(bit_field)
        else:
            raise ConfigurationError(
                "Only one global field of a name can exist, {0}".format(
                    bit_field["name"]
                )
            )

    def remove(self, bit_field: typing.Any) -> None:
        """
        Remove a specified bit field.

        :param bit_field:
        :return:
        """
        try:
            super().remove(bit_field)
        except KeyError:
            raise ConfigurationError(
                "Field does not exist in set, {0}".format(bit_field["name"])
            )

    def find_global_state_same_name(self, name: str) -> typing.List[typing.Any]:
        """
        Find the global state of Bit Fields with the same name.

        :param name: Bit Field name to search for.
        :return: List of the global state of each found Bit Field.
        """
        same_name = self.find(name)
        global_same = list()
        for x in same_name:
            global_same.append(x["global"])

        return global_same
