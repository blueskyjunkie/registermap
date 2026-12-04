#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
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
