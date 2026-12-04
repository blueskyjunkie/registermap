#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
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
