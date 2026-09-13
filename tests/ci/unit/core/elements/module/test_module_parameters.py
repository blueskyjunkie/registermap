#
# Copyright 2017 Russell Smiley
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
#

import pytest

from registermap.core.elements.base import ElementList
from registermap.core.elements.module import Module
from registermap.core.elements.module._parameters import RegistersParameter
from registermap.core.elements.register import RegisterInstance
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection


class TestModuleRegistersParameter:
    @pytest.fixture()
    def this_context(self):
        self.source_collection = SetCollection()
        self.memory_space = MemoryConfiguration()
        self.module = Module(self.memory_space, self.source_collection)

        self.acquired_collection = SetCollection()

    def test_initialization(self, this_context):
        p = RegistersParameter(self.module)

        assert p.name == "registers"
        assert isinstance(p.value, ElementList)

    def create_register(self, name, fixedAddress=0x10) -> RegisterInstance:
        register = RegisterInstance(
            self.memory_space, set_collection=self.source_collection
        )
        register["constraints"]["fixedAddress"] = fixedAddress
        register["description"] = "some description"
        register["mode"] = "ro"
        register["name"] = name
        register["public"] = False
        register["summary"] = "a summary"

        register.add_field("f1", [3, 5], (0, 2))
        register.add_field("f2", [7, 7], (0, 0))

        return register
