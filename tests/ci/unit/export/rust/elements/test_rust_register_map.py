#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap import RegisterMap
from registermap.export.rust.elements.field import Field
from registermap.export.rust.elements.memory import Memory
from registermap.export.rust.elements.module import Module
from registermap.export.rust.elements.register import Register
from registermap.export.rust.elements.register_map import (
    RegisterMap as RustRegisterMap,
)


class TestRustRegisterMapMemory:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()
        self.register_map.add_module("m1")

    def test_memory_is_rust_memory_with_correct_span_bytes(
        self, elements_context
    ):
        export_under_test = RustRegisterMap("myMap", self.register_map)

        assert isinstance(export_under_test.memory, Memory)
        assert (
            export_under_test.memory.span_bytes
            == self.register_map.span_memory_units
        )


class TestRustRegisterMapModulesComposition:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")

        self.register1 = self.module1.add_register("r1")
        self.register1.add_field("f1", (0, 2))

    def test_modules_registers_fields_are_rust_types_with_correct_names(
        self, elements_context
    ):
        export_under_test = RustRegisterMap("myMap", self.register_map)

        exported_modules = list(export_under_test.modules)
        assert len(exported_modules) == 1
        this_module = exported_modules[0]
        assert isinstance(this_module, Module)
        assert this_module.name == "m1"

        exported_registers = list(this_module.registers)
        assert len(exported_registers) == 1
        this_register = exported_registers[0]
        assert isinstance(this_register, Register)
        assert this_register.name == "r1"

        exported_fields = list(this_register.fields)
        assert len(exported_fields) == 1
        this_field = exported_fields[0]
        assert isinstance(this_field, Field)
        assert this_field.name == "f1"
