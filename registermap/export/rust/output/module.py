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

from ...base.interface import TemplateInterface
from ...base.template import TemplateBase
from .base import RUST_TEMPLATE_PACKAGE
from .filters import pascal_case


class ModuleTemplates(TemplateInterface, TemplateBase):
    """Render module_template.rs templates for each module."""

    def __init__(
        self,
        paths: TemplateBase.Paths,
        encapsulated_registermap: typing.Any,
        license_text_lines: typing.Optional[typing.List[str]] = None,
        suffixes: typing.List[str] = list(),
    ) -> None:
        self.encapsulated_registermap = encapsulated_registermap
        paths.template_package_path = RUST_TEMPLATE_PACKAGE
        super().__init__(
            paths,
            license_text_lines=license_text_lines,
            subdir="idiomatic",
            suffixes=suffixes,
        )
        self.environment.filters["pascal_case"] = pascal_case

    def apply(self) -> None:
        """Render module_template.rs.jinja2 for each module and write to
        <module_name>.rs.
        """
        template = self.environment.get_template("module_template.rs.jinja2")

        for module in self.encapsulated_registermap.modules:
            rendered = template.render(module=module)

            output_path = os.path.join(
                typing.cast(str, self.paths.source_directory),
                f"{module.name}.rs",
            )
            with open(output_path, "w") as f:
                f.write(rendered)

            self.created_files.append(output_path)
