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

import argparse

from .exporters import exporters
from .options import ExporterOptions

languages = [
    "c++",
    "c",
    "rust",
    "svd",
]


class MainParser:
    def __init__(self):
        self.parser = argparse.ArgumentParser(
            description="Export a register map to a language implementation",
            usage="""export-map <register map YAML file> [<export options>]
            <language> [<language options>]

Supported languages include:
    {0}
""".format("\n    ".join(languages)),
        )

        self.__apply_top_level_arguments()

        language_parsers = self.parser.add_subparsers(
            dest="language", help="Output language selection.", title="language"
        )

        # All the language parser instances need to be instantiated at this
        # point because the command line parsing hasn't occured yet so we don't
        # know what language is being selected.
        self.language_parser_instances = {
            x: y(language_parsers) for x, y in exporters.items()
        }

    def __apply_top_level_arguments(self):
        self.parser.add_argument(
            "registermap_file",
            metavar="registermapFile",
            help="Append to an existing distribution package, if it exists. "
            "Created otherwise. (default disabled)",
        )

        self.parser.add_argument(
            "-n",
            "--registermap-name",
            default="registermap",
            help='Register map name. (default "registermap")',
        )

        self.parser.add_argument(
            "-l",
            "--license-file",
            default=None,
            help="License text file. Text must be line formatted to be "
            "incorporated into exporter generated output boilerplate.",
        )

    def parse_args(self, command_line_arguments):
        args = self.parser.parse_args(command_line_arguments)

        return args


def parse_arguments(arguments):
    this_parser = MainParser()

    parsed_arguments = this_parser.parse_args(arguments)

    options = ExporterOptions()
    options.language = parsed_arguments.language
    options.license_file = parsed_arguments.license_file
    options.registermap_file = parsed_arguments.registermap_file
    options.registermap_name = parsed_arguments.registermap_name

    if options.language is None:
        raise RuntimeError("Language must be specified")

    # Acquire language specific options
    options.language_options = this_parser.language_parser_instances[
        options.language
    ].acquire_options(parsed_arguments)

    options.output = parsed_arguments.output

    return options
