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

"""Define abstract interface for a register map language exporter."""

import abc
import typing


class LanguageParser(metaclass=abc.ABCMeta):
    """
    Interface of output language command line argument parsing for the `export-
    map` tool.
    """

    @abc.abstractmethod
    def acquire_options(
        self, parser_processed_arguments: typing.Any
    ) -> typing.Any:
        pass


class OutputInterface(metaclass=abc.ABCMeta):
    """Interface for register map export to a language."""

    @abc.abstractmethod
    def generate(
        self, registermap: typing.Any, registermap_name: str
    ) -> typing.Any:
        """
        Export a child specific representation of the given register map.

        :param registermap: RegisterMap object to be exported.
        :param registermap_name: Language specific name of register map.
        """
        pass


class TemplateInterface(metaclass=abc.ABCMeta):
    """Interface for template management."""

    @abc.abstractmethod
    def apply(self) -> typing.Any:
        pass
