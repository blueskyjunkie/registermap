#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Register map view for SVD export."""

import typing

from ....export.base import RegisterMapBase
from .field import Field
from .memory import Memory
from .module import Module
from .register import Register

SVD_TYPE_CONFIGURATION: typing.Dict[str, type] = {
    "field": Field,
    "memory": Memory,
    "module": Module,
    "register": Register,
}


class RegisterMap(RegisterMapBase):
    """Representation of a RegisterMap for SVD output."""

    def __init__(self, name: str, registermap_element: typing.Any) -> None:
        super().__init__(name, registermap_element, SVD_TYPE_CONFIGURATION)
