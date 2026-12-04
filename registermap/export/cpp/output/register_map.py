#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from ....export.common_cpp_c.output import RegisterMapTemplatesBase
from ..elements import RegisterMap
from .base import CPP_TEMPLATE_PACKAGE

REGISTERMAP_TEMPLATE_CONFIGURATION = {
    "registermap": "registermap.hpp",
    "header-template": "registermap_template.hpp",
    "source-template": "registermap_template.cpp",
    "source-suffix": "cpp",
    "registermap-type": RegisterMap,
    "template-package": CPP_TEMPLATE_PACKAGE,
}


class RegisterMapTemplates(RegisterMapTemplatesBase):
    def __init__(
        self,
        paths,
        encapsulated_registermap,
        license_text_lines=None,
        suffixes=list(),
    ):
        paths.template_package_path = REGISTERMAP_TEMPLATE_CONFIGURATION[
            "template-package"
        ]

        super().__init__(
            paths,
            REGISTERMAP_TEMPLATE_CONFIGURATION,
            encapsulated_registermap,
            license_text_lines=license_text_lines,
            suffixes=suffixes,
        )
