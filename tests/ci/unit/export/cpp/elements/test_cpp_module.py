#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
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
