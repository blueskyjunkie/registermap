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

import jinja2
import pytest

from registermap import RegisterMap
from registermap.export.rust.elements.register_map import (
    RegisterMap as RustRegisterMap,
)
from registermap.export.rust.output.filters import pascal_case

EXPECTED_RENDER = """#![no_std]

pub mod memory;
pub mod peripherals;
pub mod m1;

pub use peripherals::Peripherals;
"""

EXPECTED_RENDER_WITH_PREFIX = """#![no_std]

pub mod vendor {
    pub mod memory;
    pub mod peripherals;
    pub mod m1;

    pub use peripherals::Peripherals;
}
"""

EXPECTED_RENDER_TWO_MODULES = """#![no_std]

pub mod memory;
pub mod peripherals;
pub mod m1;
pub mod m2;

pub use peripherals::Peripherals;
"""


class TestRustLibTemplate:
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

    @pytest.fixture()
    def two_module_context(self):
        self.registermap = RegisterMap()
        self.registermap.memory.base_address = 0x2000
        m1 = self.registermap.add_module("m1")
        r1 = m1.add_register("ctrl")
        r1.add_field("enable", (0, 0))
        m2 = self.registermap.add_module("m2")
        r2 = m2.add_register("ctrl")
        r2.add_field("enable", (0, 0))

    def test_render_matches_hand_checked_example_no_prefix(
        self, elements_context
    ):
        register_map = RustRegisterMap("mymap", self.registermap)

        environment = jinja2.Environment(
            loader=jinja2.PackageLoader(
                "registermap.export.rust.output", "templates/idiomatic"
            ),
            keep_trailing_newline=True,
        )
        environment.filters["pascal_case"] = pascal_case
        template = environment.get_template("lib_template.rs.jinja2")

        actual_render = template.render(
            register_map=register_map, module_prefix=""
        )

        assert EXPECTED_RENDER == actual_render

    def test_render_matches_hand_checked_example_with_prefix(
        self, elements_context
    ):
        register_map = RustRegisterMap("mymap", self.registermap)

        environment = jinja2.Environment(
            loader=jinja2.PackageLoader(
                "registermap.export.rust.output", "templates/idiomatic"
            ),
            keep_trailing_newline=True,
        )
        environment.filters["pascal_case"] = pascal_case
        template = environment.get_template("lib_template.rs.jinja2")

        actual_render = template.render(
            register_map=register_map, module_prefix="vendor"
        )

        assert EXPECTED_RENDER_WITH_PREFIX == actual_render

    def test_render_matches_hand_checked_example_two_modules_no_prefix(
        self, two_module_context
    ):
        register_map = RustRegisterMap("mymap", self.registermap)

        environment = jinja2.Environment(
            loader=jinja2.PackageLoader(
                "registermap.export.rust.output", "templates/idiomatic"
            ),
            keep_trailing_newline=True,
        )
        environment.filters["pascal_case"] = pascal_case
        template = environment.get_template("lib_template.rs.jinja2")

        actual_render = template.render(
            register_map=register_map, module_prefix=""
        )

        assert EXPECTED_RENDER_TWO_MODULES == actual_render
