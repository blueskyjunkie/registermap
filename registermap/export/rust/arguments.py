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

from ..base.interface import LanguageParser
from .options import RustOptions
from .register_map import Output


class RustArgumentParser(LanguageParser):
    def __init__(self, parent_parser):
        self.parser = parent_parser.add_parser("rust")

        self.parser.add_argument(
            "output",
            help="Directory to place the generated files. Created if not "
            "present.",
        )
        self.parser.add_argument(
            "--module-prefix",
            default=[""],
            help="Rust module name to nest generated module declarations "
            "under (a single valid Rust identifier, not a multi-segment "
            "path). Default None.",
            nargs=1,
            type=str,
        )

    def acquire_options(self, parser_processed_arguments):
        options = RustOptions()

        options.generator = Output
        options.output = parser_processed_arguments.output
        if parser_processed_arguments.module_prefix is not None:
            options.module_prefix = parser_processed_arguments.module_prefix[0]
        else:
            options.module_prefix = ""

        return options
