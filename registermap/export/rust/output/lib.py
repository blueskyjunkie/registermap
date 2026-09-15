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


class LibTemplates(TemplateInterface, TemplateBase):
    """Render lib.rs crate-root template."""

    def __init__(
        self,
        paths: TemplateBase.Paths,
        encapsulated_registermap: typing.Any,
        module_prefix: str,
        license_text_lines: typing.Optional[typing.List[str]] = None,
        suffixes: typing.List[str] = list(),
    ) -> None:
        self.encapsulated_registermap = encapsulated_registermap
        self.module_prefix = module_prefix
        paths.template_package_path = RUST_TEMPLATE_PACKAGE
        super().__init__(
            paths,
            license_text_lines=license_text_lines,
            subdir="idiomatic",
            suffixes=suffixes,
        )
        self.environment.filters["pascal_case"] = pascal_case

    def apply(self) -> None:
        """Render lib_template.rs.jinja2 and write to lib.rs."""
        template = self.environment.get_template("lib_template.rs.jinja2")
        rendered = template.render(
            register_map=self.encapsulated_registermap,
            module_prefix=self.module_prefix,
        )

        output_path = os.path.join(
            typing.cast(str, self.paths.include_directory), "lib.rs"
        )
        with open(output_path, "w") as f:
            f.write(rendered)

        self.created_files.append(output_path)
