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


class MemoryTemplatesBase(TemplateInterface, TemplateBase):
    def __init__(
        self,
        paths: "TemplateBase.Paths",
        configuration: typing.Dict[str, typing.Any],
        registermap_name: str,
        encapsulated_memory: typing.Any,
        license_text_lines: typing.Optional[typing.List[str]] = None,
        suffixes: typing.List[str] = list(),
    ) -> None:
        paths.template_package_path = configuration["template-package"]

        super().__init__(
            paths,
            license_text_lines=license_text_lines,
            subdir="idiomatic",
            suffixes=suffixes,
        )

        self.configuration = configuration
        self.encapsulated_memory = encapsulated_memory
        self.memory_directory = os.path.join(
            typing.cast(str, self.paths.include_directory), "memory"
        )
        self.registermap_name = registermap_name

        self.__template_generators = {
            "header": self.__create_header,
            "source": self.__create_source,
        }

    def apply(self) -> None:
        assert self.memory_directory is not None

        self.create_directory(self.memory_directory)

        for (
            template_id,
            create_file_method,
        ) in self.__template_generators.items():
            for this_template in self.configuration[template_id]:
                create_file_method(
                    this_template["file"], this_template["template"]
                )

    def __create_header(self, file: str, template: str) -> None:
        target_source = os.path.join(self.memory_directory, file)

        template_object = self.environment.get_template(template)
        with open(target_source, "w") as source_file:
            text = template_object.render(
                licenseText=self.license_text_lines,
                memory=self.encapsulated_memory,
                prefixPath=self.paths.include_prefix,
                registermapName=self.registermap_name,
            )
            source_file.write(text)

            self.created_files.append(target_source)

    def __create_source(self, file: str, template: str) -> None:
        target_source = os.path.join(
            typing.cast(str, self.paths.source_directory), file
        )

        template_object = self.environment.get_template(template)
        with open(target_source, "w") as source_file:
            text = template_object.render(
                licenseText=self.license_text_lines,
                memory=self.encapsulated_memory,
                prefixPath=self.paths.include_prefix,
                registermapName=self.registermap_name,
            )
            source_file.write(text)

            self.created_files.append(target_source)
