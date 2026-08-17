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

import os
import typing

from ....export.base import TemplateBase, TemplateInterface


class MacroTemplatesBase(TemplateInterface, TemplateBase):
    def __init__(
        self,
        paths: "TemplateBase.Paths",
        configuration: typing.Dict[str, typing.Any],
        registermap_name: str,
        license_text_lines: typing.Optional[typing.List[str]] = None,
        suffixes: typing.List[str] = list(),
    ) -> None:
        paths.template_package_path = configuration["template-package"]

        super().__init__(
            paths,
            license_text_lines=license_text_lines,
            subdir="macro",
            suffixes=suffixes,
        )

        self.configuration = configuration
        self.macro_directory = os.path.join(
            typing.cast(str, self.paths.include_directory), "macro"
        )
        self.registermap_name = registermap_name

    def apply(self) -> None:
        self.create_directory(self.macro_directory)

        for this_template in self.configuration["files"]:
            self.__create_header(
                this_template["file"], this_template["template"]
            )

    def __create_header(self, file: str, template: str) -> None:
        assert_header = os.path.join(self.macro_directory, file)

        template_object = self.environment.get_template(template)
        with open(assert_header, "w") as header_file:
            text = template_object.render(
                registermapName=self.registermap_name,
                licenseText=self.license_text_lines,
            )
            header_file.write(text)

            self.created_files.append(assert_header)
