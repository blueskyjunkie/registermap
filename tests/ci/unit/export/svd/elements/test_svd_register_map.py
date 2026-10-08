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

"""Unit tests for the SVD RegisterMap view wiring."""

from registermap import RegisterMap
from registermap.export.svd.elements.field import Field
from registermap.export.svd.elements.module import Module
from registermap.export.svd.elements.register import Register
from registermap.export.svd.elements.register_map import (
    RegisterMap as SvdRegisterMap,
)


class TestSvdRegisterMapWiring:
    def test_modules_are_svd_module_views(self):
        register_map = RegisterMap()
        register_map.add_module("m1")

        export_under_test = SvdRegisterMap("map", register_map)

        assert isinstance(export_under_test.modules[0], Module)

    def test_module_registers_and_fields_are_svd_views(self):
        register_map = RegisterMap()
        register = register_map.add_module("m1").add_register("r1")
        register.add_field("f1", (0, 3))

        export_under_test = SvdRegisterMap("map", register_map)

        exported_register = export_under_test.modules[0].registers[0]
        assert isinstance(exported_register, Register)
        assert isinstance(exported_register.fields[0], Field)
