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

from ..base import OutputBase
from ..base.template import TemplateBase
from .elements import RegisterMap as RustRegisterMap
from .output import (
    LibTemplates,
    MemoryTemplates,
    ModuleTemplates,
    PeripheralsTemplates,
    validate_identifiers,
)


class Output(OutputBase):
    """
    Export a Rust representation of the register map.
    """

    def generate(
        self, registermap: typing.Any, registermap_name: str
    ) -> typing.Any:
        """
        Export the register map representation.

        :param registermap: A RegisterMap instance for export.
        :param registermap_name: A public name for the register map used in
        source code file structure and object names.
        """
        encapsulated_registermap = RustRegisterMap(
            registermap_name, registermap
        )

        # Validate identifiers before writing any files
        validate_identifiers(encapsulated_registermap)

        # Build paths object
        paths = TemplateBase.Paths()
        paths.include_directory = self.output_directory

        # When module_prefix is specified, source files go in a subdirectory
        if self.output_options.module_prefix:
            source_directory = os.path.join(
                self.output_directory, self.output_options.module_prefix
            )
            self.create_directory(source_directory)
            paths.source_directory = source_directory
        else:
            paths.source_directory = self.output_directory

        # Render templates in order
        build_order = [
            MemoryTemplates(
                paths,
                encapsulated_registermap.memory,
                license_text_lines=self.license_text_lines,
            ),
            PeripheralsTemplates(
                paths,
                encapsulated_registermap,
                license_text_lines=self.license_text_lines,
            ),
            ModuleTemplates(
                paths,
                encapsulated_registermap,
                license_text_lines=self.license_text_lines,
            ),
            LibTemplates(
                paths,
                encapsulated_registermap,
                self.output_options.module_prefix,
                license_text_lines=self.license_text_lines,
            ),
        ]

        for build in build_order:
            build.apply()
