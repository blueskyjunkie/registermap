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

    def acquire_options(self, parser_processed_arguments):
        options = RustOptions()

        options.generator = Output
        options.output = parser_processed_arguments.output

        return options
