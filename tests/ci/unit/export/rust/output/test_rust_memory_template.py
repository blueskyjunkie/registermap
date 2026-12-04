#
# Copyright 2018 Russell Smiley
# SPDX-License-Identifier: MIT
#

import jinja2
import pytest

from registermap import RegisterMap
from registermap.export.rust.elements.register_map import (
    RegisterMap as RustRegisterMap,
)

EXPECTED_RENDER = """#[cfg(not(feature = "off-target"))]
pub(crate) const BASE_ADDRESS: usize = 0x2000;
pub const MEMORY_SPAN_BYTES: usize = 2;
"""


class TestRustMemoryTemplate:
    @pytest.fixture()
    def elements_context(self):
        self.registermap = RegisterMap()
        self.registermap.memory.base_address = 0x2000
        core_module = self.registermap.add_module("m1")
        r1 = core_module.add_register("ctrl")
        r1.add_field("enable", (0, 0))
        r1.add_field("mode", (1, 2))
        r2 = core_module.add_register("flag")
        r2.add_field("ready", (0, 0))

    def test_render_matches_hand_checked_example(self, elements_context):
        register_map = RustRegisterMap("mymap", self.registermap)
        memory = register_map.memory

        environment = jinja2.Environment(
            loader=jinja2.PackageLoader(
                "registermap.export.rust.output", "templates/idiomatic"
            ),
            keep_trailing_newline=True,
        )
        template = environment.get_template("memory_template.rs.jinja2")

        actual_render = template.render(memory=memory)

        assert EXPECTED_RENDER == actual_render
