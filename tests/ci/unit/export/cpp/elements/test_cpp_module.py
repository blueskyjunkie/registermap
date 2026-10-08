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

from registermap import RegisterMap
from registermap.export.cpp.elements.field import Field
from registermap.export.cpp.elements.module import Module
from registermap.export.cpp.elements.register import Register


class TestCppModuleInstanceBaseAddresses:
    def test_instance_base_addresses_match_core_module(self):
        register_map = RegisterMap()
        module1 = register_map.add_module("m1")

        export_under_test = Module(module1, Register, Field)

        assert (
            module1.instance_base_addresses
            == export_under_test.instance_base_addresses
        )
