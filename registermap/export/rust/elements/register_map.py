#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from ....export.base import RegisterMapBase
from .field import Field
from .memory import Memory
from .module import Module
from .register import Register

RUST_TYPE_CONFIGURATION = {
    "field": Field,
    "memory": Memory,
    "module": Module,
    "register": Register,
}


class RegisterMap(RegisterMapBase):
    def __init__(self, registermap_name, registermap):
        super().__init__(registermap_name, registermap, RUST_TYPE_CONFIGURATION)
