#
# Copyright 2018 Russell Smiley
#
# This file is part of registerMap.
#
# registerMap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registerMap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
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
