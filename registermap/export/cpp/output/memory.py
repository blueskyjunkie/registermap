#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from ....export.common_cpp_c.output import MemoryTemplatesBase
from .base import CPP_TEMPLATE_PACKAGE

MEMORY_TEMPLATE_CONFIGURATION = {
    "header": [
        {
            "file": "memory.hpp",
            "template": "memory_template.hpp",
        },
    ],
    "source": [
        {
            "file": "memory.cpp",
            "template": "memory_template.cpp",
        },
    ],
    "template-package": CPP_TEMPLATE_PACKAGE,
}


class MemoryTemplates(MemoryTemplatesBase):
    def __init__(
        self,
        paths,
        registermap_name,
        encapsulated_memory,
        license_text_lines=None,
        suffixes=list(),
    ):
        super().__init__(
            paths,
            MEMORY_TEMPLATE_CONFIGURATION,
            registermap_name,
            encapsulated_memory,
            license_text_lines=license_text_lines,
            suffixes=suffixes,
        )
