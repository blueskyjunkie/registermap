#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from ....export.common_cpp_c.output import ModuleTemplatesBase
from ..elements import Field, Module, Register
from .base import CPP_TEMPLATE_PACKAGE

MODULE_TEMPLATE_CONFIGURATION = {
    "module-template": "module_template.hpp",
    "header-suffix": "hpp",
    "template-package": CPP_TEMPLATE_PACKAGE,
    "field-type": Field,
    "module-type": Module,
    "register-type": Register,
}


class ModuleTemplates(ModuleTemplatesBase):
    def __init__(
        self,
        paths,
        encapsulated_registermap,
        license_text_lines=None,
        suffixes=list(),
    ):
        super().__init__(
            paths,
            MODULE_TEMPLATE_CONFIGURATION,
            encapsulated_registermap,
            license_text_lines=license_text_lines,
            suffixes=suffixes,
        )
