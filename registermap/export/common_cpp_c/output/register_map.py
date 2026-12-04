#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import os
import typing

from ....export.base import TemplateBase, TemplateInterface


class RegisterMapTemplatesBase(TemplateInterface, TemplateBase):
    def __init__(
        self,
        paths: "TemplateBase.Paths",
        configuration: typing.Dict[str, typing.Any],
        encapsulated_registermap: typing.Any,
        license_text_lines: typing.Optional[typing.List[str]] = None,
        suffixes: typing.List[str] = list(),
    ) -> None:
        super().__init__(
            paths,
            license_text_lines=license_text_lines,
            subdir="idiomatic",
            suffixes=suffixes,
        )

        self.configuration = configuration
        self.encapsulated_registermap = encapsulated_registermap

    def apply(self) -> None:
        self.__create_register_map_header(self.encapsulated_registermap)
        self.__create_register_map_source(
            self.encapsulated_registermap,
            self.encapsulated_registermap.memory,
        )

    def __create_register_map_header(self, registermap: typing.Any) -> None:
        registermap_header = os.path.join(
            typing.cast(str, self.paths.include_directory),
            self.configuration["registermap"],
        )

        template = self.environment.get_template(
            self.configuration["header-template"]
        )
        with open(registermap_header, "w") as header_file:
            text = template.render(
                licenseText=self.license_text_lines,
                prefixPath=self.paths.include_prefix,
                registermap=registermap,
            )
            header_file.write(text)

            self.created_files.append(registermap_header)

    def __create_register_map_source(
        self, registermap: typing.Any, memory: typing.Any
    ) -> None:
        registermap_source = os.path.join(
            typing.cast(str, self.paths.source_directory),
            "{0}.{1}".format(
                registermap.name, self.configuration["source-suffix"]
            ),
        )

        template = self.environment.get_template(
            self.configuration["source-template"]
        )
        with open(registermap_source, "w") as source_file:
            text = template.render(
                licenseText=self.license_text_lines,
                memory=memory,
                prefixPath=self.paths.include_prefix,
                registermap=registermap,
            )
            source_file.write(text)
            self.created_files.append(registermap_source)
