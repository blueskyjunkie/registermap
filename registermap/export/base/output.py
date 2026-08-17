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
