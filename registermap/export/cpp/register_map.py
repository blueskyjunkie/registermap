#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import logging
import os

from ..base import OutputBase
from .elements import (
    Memory,  # noqa: F401
    RegisterMap,
)
from .output import (
    MacroTemplates,
    MemoryTemplates,
    ModuleTemplates,
    RegisterMapTemplates,
)

log = logging.getLogger(__name__)


class Output(OutputBase):
    """
    Export a C source code representation of the register map.
    """

    def __init__(self, output_options, license_text_lines=list()):
        super().__init__(output_options, license_text_lines=license_text_lines)

        self.include_path = None
        self.source_directory = None

        self.suffixes = [".hpp", ".cpp"]

    def __create_directories(self, registermap_name):
        self.include_path = os.path.join(
            self.output_directory,
            "include",
            self.output_options.include_prefix,
            registermap_name,
        )
        self.create_directory(self.include_path)

        self.source_directory = os.path.join(
            self.output_directory, "source", registermap_name
        )
        self.create_directory(self.source_directory)

    def generate(self, registermap, registermap_name):
        """
        Export the register map representation.

        :param registermap: A RegisterMap instance for export. :param
        registermap_name: A public name for the register map used in source
        code file structure and object names.
        """
        self.__create_directories(registermap_name)

        encapsulated_registermap = RegisterMap(registermap_name, registermap)
        encapsulated_registermap.memory.alignment = (
            self.output_options.pack_alignment
        )

        paths = MacroTemplates.Paths()
        paths.include_directory = self.include_path
        paths.include_prefix = os.path.join(
            self.output_options.include_prefix, registermap_name
        )
        paths.source_directory = self.source_directory

        build_order = [
            MacroTemplates(
                paths,
                registermap_name,
                license_text_lines=self.license_text_lines,
                suffixes=self.suffixes,
            ),
            MemoryTemplates(
                paths,
                registermap_name,
                encapsulated_registermap.memory,
                license_text_lines=self.license_text_lines,
                suffixes=self.suffixes,
            ),
            ModuleTemplates(
                paths,
                encapsulated_registermap,
                license_text_lines=self.license_text_lines,
                suffixes=self.suffixes,
            ),
            RegisterMapTemplates(
                paths,
                encapsulated_registermap,
                license_text_lines=self.license_text_lines,
                suffixes=self.suffixes,
            ),
        ]

        for build in build_order:
            build.apply()
