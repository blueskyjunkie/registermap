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
from registermap.export.rust.elements.field import Field
from registermap.export.rust.elements.register import Register
from registermap.export.rust.output.filters import pascal_case

EXPECTED_RENDER = """#[derive(Clone, Copy)]
pub struct CtrlR {
    bits: u8,
}

impl CtrlR {
    #[inline(always)]
    pub fn enable(&self) -> CtrlEnableR {
        CtrlEnableR {
            bits: ((self.bits >> 0) & 1) != 0,
        }
    }

    #[inline(always)]
    pub fn mode(&self) -> CtrlModeR {
        CtrlModeR {
            bits: (self.bits >> 1) & 3,
        }
    }
}

pub struct CtrlEnableR {
    bits: bool,
}

impl CtrlEnableR {
    #[inline(always)]
    pub fn bit(&self) -> bool {
        self.bits
    }
}

pub struct CtrlModeR {
    bits: u8,
}

impl CtrlModeR {
    #[inline(always)]
    pub fn bits(&self) -> u8 {
        self.bits
    }
}

pub struct CtrlW {
    bits: u8,
}

impl CtrlW {
    #[inline(always)]
    pub fn enable(&mut self) -> CtrlEnableW {
        CtrlEnableW { w: self }
    }

    #[inline(always)]
    pub fn mode(&mut self) -> CtrlModeW {
        CtrlModeW { w: self }
    }
}

pub struct CtrlEnableW<'a> {
    w: &'a mut CtrlW,
}

impl<'a> CtrlEnableW<'a> {
    #[inline(always)]
    pub fn set_bit(self) -> &'a mut CtrlW {
        self.w.bits |= 1 << 0;
        self.w
    }

    #[inline(always)]
    pub fn clear_bit(self) -> &'a mut CtrlW {
        self.w.bits &= !(1 << 0);
        self.w
    }
}

pub struct CtrlModeW<'a> {
    w: &'a mut CtrlW,
}

impl<'a> CtrlModeW<'a> {
    #[inline(always)]
    pub fn bits(self, value: u8) -> &'a mut CtrlW {
        self.w.bits = (self.w.bits & !(3 << 1)) | ((value & 3) << 1);
        self.w
    }
}
"""


class TestRustRegisterTemplate:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")

        self.core_register = self.module1.add_register("ctrl")
        self.core_register.add_field("enable", (0, 0))
        self.core_register.add_field("mode", (1, 2))

    def test_render_matches_hand_checked_example(self, elements_context):
        register = Register(self.core_register, Field)

        environment = jinja2.Environment(
            loader=jinja2.PackageLoader(
                "registermap.export.rust.output", "templates/idiomatic"
            ),
            keep_trailing_newline=True,
        )
        environment.filters["pascal_case"] = pascal_case
        template = environment.get_template("register_template.rs.jinja2")

        actual_render = template.render(register=register)

        assert EXPECTED_RENDER == actual_render
