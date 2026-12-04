#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from ....export.common_cpp_c.output import MacroTemplatesBase
from .base import CPP_TEMPLATE_PACKAGE

MACRO_TEMPLATE_CONFIGURATION = {
    "files": [
        {
            "file": "assert.hpp",
            "template": "assert_template.hpp",
        },
    ],
    "template-package": CPP_TEMPLATE_PACKAGE,
}


class MacroTemplates(MacroTemplatesBase):
    def __init__(
        self, paths, registermap_name, license_text_lines=None, suffixes=list()
    ):
        super().__init__(
            paths,
            MACRO_TEMPLATE_CONFIGURATION,
            registermap_name,
            license_text_lines=license_text_lines,
            suffixes=suffixes,
        )
