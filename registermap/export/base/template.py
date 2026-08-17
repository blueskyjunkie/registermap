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

"""Define template properties relating to register map export."""

import logging
import os
import typing

import jinja2

log = logging.getLogger(__name__)


class TemplateBase:
    """Base functionality for management of templates."""

    class Paths:
        def __init__(self) -> None:
            self.include_directory: typing.Optional[str] = None
            self.include_prefix: typing.Optional[str] = None
            self.source_directory: typing.Optional[str] = None
            self.template_package_path: typing.Optional[str] = None

    def __init__(
        self,
        paths: "TemplateBase.Paths",
        license_text_lines: typing.Optional[typing.List[str]] = None,
        subdir: typing.Optional[str] = None,
        suffixes: typing.List[str] = list(),
    ) -> None:
        self.__construct_template_directory_path(subdir)

        self.created_directories: typing.List[str] = list()
        self.created_files: typing.List[str] = list()

        self.license_text_lines = license_text_lines
        self.paths = paths

        self.environment = jinja2.Environment(
            autoescape=jinja2.select_autoescape(suffixes),
            keep_trailing_newline=True,
            loader=jinja2.PackageLoader(
                typing.cast(str, self.paths.template_package_path),
                self.template_directory,
            ),
        )

    def __construct_template_directory_path(
        self, subdir: typing.Optional[str]
    ) -> None:
        if subdir is None:
            self.template_directory = "templates"
        else:
            self.template_directory = os.path.join("templates", subdir)

        log.debug("Template directory, {0}".format(self.template_directory))

    def create_directory(self, this_dir: str) -> None:
        os.makedirs(this_dir, exist_ok=True)
        self.created_directories.append(this_dir)
        log.debug("Created directory, {0}".format(self.created_directories[-1]))
