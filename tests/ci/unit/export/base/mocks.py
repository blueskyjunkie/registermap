#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

from registermap.export.base.field import FieldBase
from registermap.export.base.memory import MemoryBase
from registermap.export.base.module import ModuleBase
from registermap.export.base.register import RegisterBase


class MockField(FieldBase):
    def __init__(self, fieldElement):
        super().__init__(fieldElement)

        self.expectedType = "something"

    @property
    def type(self):
        return self.expectedType


class MockRegister(RegisterBase):
    def __init__(self, registerElement, FieldType):
        super().__init__(registerElement, FieldType)

        self.expectedAddress = "0x2f0d"
        self.expectedOffset = "0xf0d"

    @property
    def address(self):
        return self.expectedAddress

    @property
    def offset(self):
        return self.expectedOffset


class MockModule(ModuleBase):
    def __init__(self, module_element, RegisterType, FieldType):
        super().__init__(module_element, RegisterType, FieldType)

        self.expectedAddress = "0x20f0"
        self.expectedOffset = "0xf0"

    @property
    def address(self):
        return self.expectedAddress

    @property
    def offset(self):
        return self.expectedOffset


class MockMemory(MemoryBase):
    def __init__(self, memory_element, memory_size):
        super().__init__(memory_element, memory_size)

    @property
    def size_type(self):
        return "someValue"
