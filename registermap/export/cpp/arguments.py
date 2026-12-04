#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from ..base.interface import LanguageParser
from .options import CppOptions
from .register_map import Output


class CppArgumentParser(LanguageParser):
    def __init__(self, parent_parser):
        self.parser = parent_parser.add_parser("c++")

        self.parser.add_argument(
            "output",
            help="Existing directory to place the generated files.",
        )
        self.parser.add_argument(
            "--pack",
            default=None,
            help="Pragma pack alignment value. Default None.",
            nargs=1,
            type=int,
        )
        self.parser.add_argument(
            "--include-prefix",
            default=[""],
            help="Prefix path to register map include files. Default None.",
            nargs=1,
            type=str,
        )

    def acquire_options(self, parser_processed_arguments):
        options = CppOptions()

        options.generator = Output
        options.output = parser_processed_arguments.output
        if parser_processed_arguments.pack is not None:
            options.pack_alignment = parser_processed_arguments.pack[0]
        else:
            options.pack_alignment = None
        if parser_processed_arguments.include_prefix is not None:
            options.include_prefix = parser_processed_arguments.include_prefix[
                0
            ]
        else:
            options.include_prefix = None

        return options
