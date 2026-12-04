#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from ....export.base import ModuleBase
from .field import Field  # noqa: F401
from .register import Register  # noqa: F401


class Module(ModuleBase):
    def __init__(self, module_element, RegisterType, FieldType):
        super().__init__(module_element, RegisterType, FieldType)

    @property
    def address(self):
        """
        The absolute base address of the module formatted for Rust, in
        hexadecimal.
        """
        return hex(self._element.base_address)

    @property
    def offset(self):
        """
        The offset of the module formated for Rust, relative to the base address
        of the register map.
        """
        return hex(self._element.offset)
