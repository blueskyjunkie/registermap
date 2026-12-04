#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import os
import typing

from ....export.base import TemplateBase, TemplateInterface


class ModuleTemplatesBase(TemplateInterface, TemplateBase):
    def __init__(
        self,
        paths: "TemplateBase.Paths",
        configuration: typing.Dict[str, typing.Any],
        encapsulated_registermap: typing.Any,
        license_text_lines: typing.Optional[typing.List[str]] = None,
        suffixes: typing.List[str] = list(),
    ) -> None:
        paths.template_package_path = configuration["template-package"]

        self.configuration = configuration
        super().__init__(
            paths,
            license_text_lines=license_text_lines,
            subdir="idiomatic",
            suffixes=suffixes,
        )

        self.module_directory: typing.Optional[str] = None
        self.encapsulated_registermap = encapsulated_registermap

    def apply(self) -> None:
        self.module_directory = os.path.join(
            typing.cast(str, self.paths.include_directory), "modules"
        )
        self.create_directory(self.module_directory)

        module_elements = self.encapsulated_registermap.modules
        self.__create_module_files(
            self.encapsulated_registermap.name,
            self.encapsulated_registermap.memory,
            module_elements,
        )

    def __create_module_files(
        self,
        registermap_name: str,
        memory: typing.Any,
        module_elements: typing.Any,
    ) -> None:
        template = self.environment.get_template(
            self.configuration["module-template"]
        )
        for this_module in module_elements:
            this_module_file = os.path.join(
                typing.cast(str, self.module_directory),
                "{0}.{1}".format(
                    this_module.name, self.configuration["header-suffix"]
                ),
            )

            with open(this_module_file, "w") as source_file:
                text = template.render(
                    licenseText=self.license_text_lines,
                    memory=memory,
                    module=this_module,
                    prefixPath=self.paths.include_prefix,
                    registermapMemoryAlignment=self.encapsulated_registermap.memory.alignment,
                    registermapName=registermap_name,
                )
                source_file.write(text)

            self.created_files.append(this_module_file)
