#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

from registermap.core.elements.base import IdentityElement


class MockBitStore(IdentityElement):
    def __init__(self, id, size_bits, bit_map=None):
        self.__bit_map = bit_map
        self.__id = id
        self.__size_bits = size_bits

    @property
    def bit_map(self):
        return self.__bit_map

    @bit_map.setter
    def bit_map(self, value):
        self.__bit_map = value

    @property
    def canonical_id(self):
        return self.__id

    @property
    def size_bits(self):
        return self.__size_bits
