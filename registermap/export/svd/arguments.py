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

"""Command line parser for the SVD export target."""

import typing

from ..base.interface import LanguageParser
from .options import SvdOptions
from .register_map import Output


class SvdArgumentParser(LanguageParser):
    """Register the ``svd`` subcommand and acquire its options."""

    def __init__(self, parent_parser: typing.Any) -> None:
        self.parser = parent_parser.add_parser("svd")

        self.parser.add_argument(
            "output",
            help="Existing directory to place the generated files.",
        )

    def acquire_options(
        self, parser_processed_arguments: typing.Any
    ) -> SvdOptions:
        options = SvdOptions()

        options.generator = Output
        options.output = parser_processed_arguments.output

        return options
