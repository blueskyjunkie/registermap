#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import os
import typing

from ...base.interface import TemplateInterface
from ...base.template import TemplateBase
from .base import RUST_TEMPLATE_PACKAGE


class MemoryTemplates(TemplateInterface, TemplateBase):
    """Render memory.rs template."""

    def __init__(
        self,
        paths: TemplateBase.Paths,
        encapsulated_memory: typing.Any,
        license_text_lines: typing.Optional[typing.List[str]] = None,
        suffixes: typing.List[str] = list(),
    ) -> None:
        self.encapsulated_memory = encapsulated_memory
        paths.template_package_path = RUST_TEMPLATE_PACKAGE
        super().__init__(
            paths,
            license_text_lines=license_text_lines,
            subdir="idiomatic",
            suffixes=suffixes,
        )

    def apply(self) -> None:
        """Render memory_template.rs.jinja2 and write to memory.rs."""
        template = self.environment.get_template("memory_template.rs.jinja2")
        rendered = template.render(memory=self.encapsulated_memory)

        output_path = os.path.join(
            typing.cast(str, self.paths.source_directory), "memory.rs"
        )
        with open(output_path, "w") as f:
            f.write(rendered)

        self.created_files.append(output_path)
