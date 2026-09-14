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
from registermap.export.rust.elements.module import Module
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
pub struct Ctrl {
    #[cfg(not(feature = "off-target"))]
    ptr: *mut u8,
    #[cfg(feature = "off-target")]
    cell: core::cell::Cell<u8>,
}

impl Ctrl {
    #[cfg(not(feature = "off-target"))]
    #[inline(always)]
    pub(crate) fn new(ptr: *mut u8) -> Self {
        Ctrl { ptr }
    }

    #[cfg(feature = "off-target")]
    #[inline(always)]
    pub(crate) fn new_off_target() -> Self {
        Ctrl {
            cell: core::cell::Cell::new(0),
        }
    }

    #[inline(always)]
    pub fn read(&self) -> CtrlR {
        #[cfg(not(feature = "off-target"))]
        let bits = unsafe { core::ptr::read_volatile(self.ptr) };
        #[cfg(feature = "off-target")]
        let bits = self.cell.get();

        CtrlR { bits }
    }

    #[inline(always)]
    pub fn write<F>(&self, f: F)
    where
        F: FnOnce(&mut CtrlW) -> &mut CtrlW,
    {
        let mut w = CtrlW { bits: 0 };
        f(&mut w);
        #[cfg(not(feature = "off-target"))]
        unsafe {
            core::ptr::write_volatile(self.ptr, w.bits);
        }
        #[cfg(feature = "off-target")]
        self.cell.set(w.bits);
    }

    #[inline(always)]
    pub fn modify<F>(&self, f: F)
    where
        F: for<'a> FnOnce(&'a CtrlR, &'a mut CtrlW) -> &'a mut CtrlW,
    {
        #[cfg(not(feature = "off-target"))]
        let bits = unsafe { core::ptr::read_volatile(self.ptr) };
        #[cfg(feature = "off-target")]
        let bits = self.cell.get();

        let r = CtrlR { bits };
        let mut w = CtrlW { bits };
        f(&r, &mut w);
        #[cfg(not(feature = "off-target"))]
        unsafe {
            core::ptr::write_volatile(self.ptr, w.bits);
        }
        #[cfg(feature = "off-target")]
        self.cell.set(w.bits);
    }
}

#[derive(Clone, Copy)]
pub struct FlagR {
    bits: u8,
}

impl FlagR {
    #[inline(always)]
    pub fn ready(&self) -> FlagReadyR {
        FlagReadyR {
            bits: ((self.bits >> 0) & 1) != 0,
        }
    }
}

pub struct FlagReadyR {
    bits: bool,
}

impl FlagReadyR {
    #[inline(always)]
    pub fn bit(&self) -> bool {
        self.bits
    }
}

pub struct FlagW {
    bits: u8,
}

impl FlagW {
    #[inline(always)]
    pub fn ready(&mut self) -> FlagReadyW {
        FlagReadyW { w: self }
    }
}

pub struct FlagReadyW<'a> {
    w: &'a mut FlagW,
}

impl<'a> FlagReadyW<'a> {
    #[inline(always)]
    pub fn set_bit(self) -> &'a mut FlagW {
        self.w.bits |= 1 << 0;
        self.w
    }

    #[inline(always)]
    pub fn clear_bit(self) -> &'a mut FlagW {
        self.w.bits &= !(1 << 0);
        self.w
    }
}
pub struct Flag {
    #[cfg(not(feature = "off-target"))]
    ptr: *mut u8,
    #[cfg(feature = "off-target")]
    cell: core::cell::Cell<u8>,
}

impl Flag {
    #[cfg(not(feature = "off-target"))]
    #[inline(always)]
    pub(crate) fn new(ptr: *mut u8) -> Self {
        Flag { ptr }
    }

    #[cfg(feature = "off-target")]
    #[inline(always)]
    pub(crate) fn new_off_target() -> Self {
        Flag {
            cell: core::cell::Cell::new(0),
        }
    }

    #[inline(always)]
    pub fn read(&self) -> FlagR {
        #[cfg(not(feature = "off-target"))]
        let bits = unsafe { core::ptr::read_volatile(self.ptr) };
        #[cfg(feature = "off-target")]
        let bits = self.cell.get();

        FlagR { bits }
    }

    #[inline(always)]
    pub fn write<F>(&self, f: F)
    where
        F: FnOnce(&mut FlagW) -> &mut FlagW,
    {
        let mut w = FlagW { bits: 0 };
        f(&mut w);
        #[cfg(not(feature = "off-target"))]
        unsafe {
            core::ptr::write_volatile(self.ptr, w.bits);
        }
        #[cfg(feature = "off-target")]
        self.cell.set(w.bits);
    }

    #[inline(always)]
    pub fn modify<F>(&self, f: F)
    where
        F: for<'a> FnOnce(&'a FlagR, &'a mut FlagW) -> &'a mut FlagW,
    {
        #[cfg(not(feature = "off-target"))]
        let bits = unsafe { core::ptr::read_volatile(self.ptr) };
        #[cfg(feature = "off-target")]
        let bits = self.cell.get();

        let r = FlagR { bits };
        let mut w = FlagW { bits };
        f(&r, &mut w);
        #[cfg(not(feature = "off-target"))]
        unsafe {
            core::ptr::write_volatile(self.ptr, w.bits);
        }
        #[cfg(feature = "off-target")]
        self.cell.set(w.bits);
    }
}

pub struct M1 {
    pub ctrl: Ctrl,
    pub flag: Flag,
}

impl M1 {
    #[cfg(not(feature = "off-target"))]
    #[inline(always)]
    pub(crate) fn new(base: *mut u8) -> Self {
        M1 {
            ctrl: Ctrl::new(
                unsafe { base.add(0x0) } as *mut u8,
            ),
            flag: Flag::new(
                unsafe { base.add(0x1) } as *mut u8,
            ),
        }
    }

    #[cfg(feature = "off-target")]
    #[inline(always)]
    pub(crate) fn new_off_target() -> Self {
        M1 {
            ctrl: Ctrl::new_off_target(),
            flag: Flag::new_off_target(),
        }
    }
}
"""


class TestRustModuleTemplate:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()
        self.core_module = self.register_map.add_module("m1")

        self.core_register1 = self.core_module.add_register("ctrl")
        self.core_register1.add_field("enable", (0, 0))
        self.core_register1.add_field("mode", (1, 2))

        self.core_register2 = self.core_module.add_register("flag")
        self.core_register2.add_field("ready", (0, 0))

    def test_render_matches_hand_checked_example(self, elements_context):
        module = Module(self.core_module, Register, Field)

        environment = jinja2.Environment(
            loader=jinja2.PackageLoader(
                "registermap.export.rust.output", "templates/idiomatic"
            ),
            keep_trailing_newline=True,
        )
        environment.filters["pascal_case"] = pascal_case
        template = environment.get_template("module_template.rs.jinja2")

        actual_render = template.render(module=module)

        assert EXPECTED_RENDER == actual_render
