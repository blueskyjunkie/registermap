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

EXPECTED_RENDER = (
    """#[cfg(not(feature = "off-target"))]
use super::memory::BASE_ADDRESS;
use super::m1::M1;

pub struct Peripherals {
    pub m1: M1,
}

#[cfg(not(feature = "off-target"))]
"""
    "static TAKEN: core::sync::atomic::AtomicBool = "
    "core::sync::atomic::AtomicBool::new(false);\n"
    """
#[cfg(not(feature = "off-target"))]
impl Peripherals {
    #[inline(always)]
    pub fn take() -> Option<Self> {
        use core::sync::atomic::Ordering;

        if TAKEN
            .compare_exchange(false, true, Ordering::SeqCst, Ordering::SeqCst)
            .is_ok()
        {
            Some(unsafe { Self::steal() })
        } else {
            None
        }
    }

    #[inline(always)]
    unsafe fn steal() -> Self {
        let base = BASE_ADDRESS as *mut u8;
        Peripherals {
            m1: M1::new(base),
        }
    }
}

#[cfg(feature = "off-target")]
impl Peripherals {
    #[inline(always)]
    pub fn new_off_target() -> Self {
        Peripherals {
            m1: M1::new_off_target(),
        }
    }
}
"""
)


class TestRustPeripheralsTemplate:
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

        environment = jinja2.Environment(
            loader=jinja2.PackageLoader(
                "registermap.export.rust.output", "templates/idiomatic"
            ),
            keep_trailing_newline=True,
        )
        environment.filters["pascal_case"] = pascal_case
        template = environment.get_template("peripherals_template.rs.jinja2")

        actual_render = template.render(register_map=register_map)

        assert EXPECTED_RENDER == actual_render
