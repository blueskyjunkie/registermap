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
