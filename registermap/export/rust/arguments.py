#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from ..base.interface import LanguageParser
from .options import RustOptions
from .register_map import Output


class RustArgumentParser(LanguageParser):
    def __init__(self, parent_parser):
        self.parser = parent_parser.add_parser("rust")

        self.parser.add_argument(
            "output",
            help="Existing directory to place the generated files.",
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
