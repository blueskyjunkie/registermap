#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Define output generation properties relating to register map export."""

import logging
import os
import typing

from .interface import OutputInterface

log = logging.getLogger(__name__)


class OutputBase(OutputInterface):
    def __init__(
        self,
        output_options: typing.Any,
        license_text_lines: typing.List[str] = list(),
    ) -> None:
        self.created_directories: typing.List[str] = list()
        self.created_files: typing.List[str] = list()

        self.license_text_lines = license_text_lines

        self.output_options = output_options

        self.__validate_output_directory()

    def __validate_output_directory(self) -> None:
        if not os.path.isdir(self.output_options.output):
            raise RuntimeError(
                "Output directory is not a directory, {0}".format(
                    self.output_options.output
                )
            )

    @property
    def output_directory(self) -> str:
        return self.output_options.output

    def create_directory(self, this_dir: str) -> None:
        os.makedirs(this_dir, exist_ok=True)
        self.created_directories.append(this_dir)
        log.debug("Created directory, {0}".format(self.created_directories[-1]))
