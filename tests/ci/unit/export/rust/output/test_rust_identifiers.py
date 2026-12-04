#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap import RegisterMap
from registermap.export.rust.elements.register_map import (
    RegisterMap as RustRegisterMap,
)
from registermap.export.rust.output.identifiers import validate_identifiers


class TestValidateIdentifiers:
    def test_valid_distinct_names_at_every_scope_do_not_raise(self):
        registermap = RegisterMap()
        registermap.memory.base_address = 0x2000
        m1 = registermap.add_module("m1")
        r1 = m1.add_register("ctrl")
        r1.add_field("enable", (0, 0))
        r1.add_field("mode", (1, 2))
        r2 = m1.add_register("flag")
        r2.add_field("ready", (0, 0))
        registermap.add_module("m2")

        register_map = RustRegisterMap("mymap", registermap)

        validate_identifiers(register_map)

    def test_colliding_module_names_raise_runtime_error(self):
        registermap = RegisterMap()
        registermap.memory.base_address = 0x2000
        m1 = registermap.add_module("ctrl_reg")
        m1.add_register("status").add_field("ready", (0, 0))
        m2 = registermap.add_module("ctrl__reg")
        m2.add_register("status2").add_field("ready", (0, 0))

        register_map = RustRegisterMap("mymap", registermap)

        with pytest.raises(RuntimeError):
            validate_identifiers(register_map)

    def test_colliding_register_names_within_module_raise_runtime_error(self):
        registermap = RegisterMap()
        registermap.memory.base_address = 0x2000
        m1 = registermap.add_module("m1")
        r1 = m1.add_register("ctrl_reg")
        r1.add_field("enable", (0, 0))
        r2 = m1.add_register("ctrl__reg")
        r2.add_field("enable", (0, 0))

        register_map = RustRegisterMap("mymap", registermap)

        with pytest.raises(RuntimeError):
            validate_identifiers(register_map)

    def test_colliding_field_names_within_register_raise_runtime_error(self):
        registermap = RegisterMap()
        registermap.memory.base_address = 0x2000
        m1 = registermap.add_module("m1")
        r1 = m1.add_register("ctrl")
        r1.add_field("ctrl_reg", (0, 0))
        r1.add_field("ctrl__reg", (1, 1))

        register_map = RustRegisterMap("mymap", registermap)

        with pytest.raises(RuntimeError):
            validate_identifiers(register_map)

    def test_name_folding_to_invalid_rust_identifier_raises_runtime_error(
        self,
    ):
        registermap = RegisterMap()
        registermap.memory.base_address = 0x2000
        m1 = registermap.add_module("2nd_status")
        m1.add_register("ctrl").add_field("enable", (0, 0))

        register_map = RustRegisterMap("mymap", registermap)

        with pytest.raises(RuntimeError):
            validate_identifiers(register_map)
