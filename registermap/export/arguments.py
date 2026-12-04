#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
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
            help="Path to the YAML register map file to export.",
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
