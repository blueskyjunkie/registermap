#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Module view for SVD export."""

import typing

from ....exceptions import ConfigurationError
from ....export.base import ModuleBase


class Module(ModuleBase):
    """Representation of a Module for SVD output."""

    @property
    def address(self) -> str:
        """SVD has no formatted address; see instance_base_addresses_bytes."""
        raise NotImplementedError("Use instance_base_addresses_bytes")

    @property
    def offset(self) -> str:
        """SVD has no formatted module offset."""
        raise NotImplementedError("SVD export does not use module offsets")

    @property
    def description(self) -> str:
        """The module description, empty when unset."""
        return self._element["description"]

    @property
    def instance_base_addresses_bytes(self) -> typing.List[int]:
        """
        Start address of each module instance in bytes, in instance-index
        order.

        Requires ``memory_unit_bits`` to be a positive multiple of 8, which
        ``exporter.main`` enforces.

        :raises ConfigurationError: if an instance's start address is not yet
            resolved.
        """
        memory_unit_bytes = int(self._element.memory.memory_unit_bits / 8)

        addresses_bytes: typing.List[int] = []
        for index, address in enumerate(self.instance_base_addresses):
            if address is None:
                raise ConfigurationError(
                    "Module '{0}' instance {1} start address is not "
                    "resolved".format(self.name, index)
                )
            addresses_bytes.append(address * memory_unit_bytes)

        return addresses_bytes
