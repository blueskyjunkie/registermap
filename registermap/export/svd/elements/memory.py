#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

"""Memory space view for SVD export."""

from ....export.base import MemoryBase


class Memory(MemoryBase):
    """Representation of the memory space for SVD output."""

    @property
    def size_type(self) -> str:
        """SVD has no language type for memory units."""
        raise NotImplementedError("SVD export does not declare memory types")
