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

"""Unit tests for the SVD generator.

Covers peripheral skeleton/naming, FR-10 name collisions, FR-11 unresolved
addresses, multi-instance base addresses, registers and access, fields
(FR-4/FR-5), XML escaping (FR-8), rejection of XML-illegal text (control
characters, carriage return) with ConfigurationError before any file is
written, and FR-7 ordering (ascending address, deterministic tie-break).
"""

import logging
import xml.etree.ElementTree as ET

import pytest

from registermap import RegisterMap
from registermap.core.io_model._register import Modes
from registermap.exceptions import ConfigurationError
from registermap.export.svd.options import SvdOptions
from registermap.export.svd.register_map import _SVD_ACCESS_BY_MODE, Output


def _generate(registermap, tmp_path, insert_comments: bool = False):
    options = SvdOptions()
    options.output = str(tmp_path)

    Output(options).generate(registermap, "mymap")

    parser = ET.XMLParser(
        target=ET.TreeBuilder(insert_comments=insert_comments)
    )
    return ET.parse(str(tmp_path / "mymap.svd"), parser=parser).getroot()


def _peripherals(root):
    return root.find("peripherals").findall("peripheral")


def _registers(peripheral):
    return peripheral.find("registers").findall("register")


def _stub_instance_addresses(monkeypatch, module, addresses_by_name):
    """Force per-module instance base addresses (memory units) by name.

    Core insertion order already yields ascending addresses, so out-of-order
    maps can only be produced by stubbing the public property.
    """
    monkeypatch.setattr(
        type(module),
        "instance_base_addresses",
        property(lambda self: addresses_by_name[self["name"]]),
    )


class TestSvdGeneratePeripheralSkeleton:
    @pytest.fixture()
    def elements_context(self):
        self.registermap = RegisterMap()
        self.registermap.memory.base_address = 0x2000
        self.module1 = self.registermap.add_module("m1")
        self.module1["description"] = "first module"
        self.module1.add_register("ctrl").add_field("enable", (0, 0))

    def test_root_is_device_containing_peripherals_container(
        self, elements_context, tmp_path
    ):
        root = _generate(self.registermap, tmp_path)

        assert "device" == root.tag
        assert root.find("peripherals") is not None

    def test_peripheral_has_name_description_and_base_address(
        self, elements_context, tmp_path
    ):
        root = _generate(self.registermap, tmp_path)

        peripherals = _peripherals(root)

        assert 1 == len(peripherals)
        assert "m1" == peripherals[0].findtext("name")
        assert "first module" == peripherals[0].findtext("description")
        # design.md does not fix hex vs decimal text; both are valid SVD
        # scaledNonNegativeInteger, so parse with base autodetection.
        assert 0x2000 == int(peripherals[0].findtext("baseAddress"), 0)

    def test_empty_description_emits_no_description_element(self, tmp_path):
        registermap = RegisterMap()
        module = registermap.add_module("m1")
        module.add_register("ctrl").add_field("enable", (0, 0))

        root = _generate(registermap, tmp_path)

        assert _peripherals(root)[0].find("description") is None


class TestSvdGeneratePeripheralNaming:
    @pytest.fixture()
    def elements_context(self):
        self.registermap = RegisterMap()
        single = self.registermap.add_module("single")
        single.add_register("r1").add_field("f1", (0, 0))
        multi = self.registermap.add_module("multi")
        multi.add_register("r2").add_field("f2", (0, 0))
        multi["instances"] = 3

    def test_single_instance_plain_name_and_multi_instance_suffixed(
        self, elements_context, tmp_path
    ):
        root = _generate(self.registermap, tmp_path)

        names = sorted(p.findtext("name") for p in _peripherals(root))

        assert ["multi0", "multi1", "multi2", "single"] == names

    def test_peripheral_names_are_unique(self, elements_context, tmp_path):
        root = _generate(self.registermap, tmp_path)

        names = [p.findtext("name") for p in _peripherals(root)]

        assert len(names) == len(set(names))


class TestSvdGenerateUnresolvedInstanceAddress:
    def test_none_instance_address_raises_naming_module_and_instance(
        self, tmp_path, monkeypatch
    ):
        registermap = RegisterMap()
        module = registermap.add_module("unresolved")
        module.add_register("r1").add_field("f1", (0, 0))

        # A real map always resolves addresses, so force the unresolved
        # state on the core Module's public property.
        monkeypatch.setattr(
            type(module),
            "instance_base_addresses",
            property(lambda self: [0x10, None]),
        )

        with pytest.raises(ConfigurationError) as exc_info:
            _generate(registermap, tmp_path)

        assert "unresolved" in str(exc_info.value)
        assert "instance 1" in str(exc_info.value)


class TestSvdGenerateNameCollision:
    def test_generated_name_collision_raises_before_writing_any_file(
        self, tmp_path
    ):
        registermap = RegisterMap()
        multi = registermap.add_module("a")
        multi.add_register("r1").add_field("f1", (0, 0))
        multi["instances"] = 2
        clash = registermap.add_module("a0")
        clash.add_register("r2").add_field("f2", (0, 0))

        with pytest.raises(ConfigurationError) as exc_info:
            _generate(registermap, tmp_path)

        assert "a0" in str(exc_info.value)
        assert [] == list(tmp_path.iterdir())


class TestSvdGenerateMultiInstanceBaseAddress:
    def test_each_instance_base_address_matches_its_module_instance(
        self, tmp_path
    ):
        registermap = RegisterMap()
        module = registermap.add_module("multi")
        module.add_register("r1").add_field("f1", (0, 0))
        module["instances"] = 3

        root = _generate(registermap, tmp_path)

        addresses = [
            int(p.findtext("baseAddress"), 0) for p in _peripherals(root)
        ]
        assert [0, 1, 2] == addresses
        assert 3 == len(set(addresses))


class TestSvdGenerateRegisters:
    @pytest.fixture()
    def elements_context(self):
        self.registermap = RegisterMap()
        self.registermap.memory.memory_unit_bits = 16
        module = self.registermap.add_module("m1")
        first = module.add_register("first")
        first.add_field("f1", (0, 0))
        first["description"] = "first register"
        second = module.add_register("second")
        second.add_field("f2", (0, 31))

    def test_each_register_has_name_and_byte_offset_and_bit_size(
        self, elements_context, tmp_path
    ):
        root = _generate(self.registermap, tmp_path)

        registers = {
            r.findtext("name"): (
                int(r.findtext("addressOffset"), 0),
                int(r.findtext("size"), 0),
            )
            for r in _registers(_peripherals(root)[0])
        }

        # 16 bit memory units: "first" is 1 unit wide, "second" 2 units,
        # placed at unit 1 which is byte offset 2.
        assert {"first": (0, 16), "second": (2, 32)} == registers

    def test_register_description_emitted_only_when_non_empty(
        self, elements_context, tmp_path
    ):
        root = _generate(self.registermap, tmp_path)

        descriptions = {
            r.findtext("name"): r.findtext("description")
            for r in _registers(_peripherals(root)[0])
        }

        assert {"first": "first register", "second": None} == descriptions

    @pytest.mark.parametrize(
        "mode, access",
        [
            ("ro", "read-only"),
            ("rw", "read-write"),
            ("wo", "write-only"),
            ("w1c", "write-only"),
            ("w0c", "write-only"),
        ],
    )
    def test_register_access_maps_mode(self, mode, access, tmp_path):
        registermap = RegisterMap()
        register = registermap.add_module("m1").add_register("r1")
        register.add_field("f1", (0, 0))
        register["mode"] = mode

        root = _generate(registermap, tmp_path)

        element = _registers(_peripherals(root)[0])[0]
        assert access == element.findtext("access")
        assert ["name", "addressOffset", "size", "access", "fields"] == [
            c.tag for c in element
        ]

    def test_access_map_covers_every_register_mode(self):
        assert {m.value for m in Modes} == set(_SVD_ACCESS_BY_MODE)


def _fields(register):
    return register.find("fields").findall("field")


class TestSvdGenerateFields:
    def test_each_field_has_name_description_bit_offset_and_bit_width(
        self, tmp_path
    ):
        registermap = RegisterMap()
        register = registermap.add_module("m1").add_register("r1")
        register.add_field("low", (0, 3))["description"] = "low nibble"
        register.add_field("high", (8, 15))["description"] = "high byte"

        root = _generate(registermap, tmp_path)

        fields = {
            f.findtext("name"): (
                f.findtext("description"),
                f.findtext("bitOffset"),
                f.findtext("bitWidth"),
            )
            for f in _fields(_registers(_peripherals(root)[0])[0])
        }

        assert {
            "low": ("low nibble", "0", "4"),
            "high": ("high byte", "8", "8"),
        } == fields

    def test_full_width_field_is_still_emitted(self, tmp_path):
        registermap = RegisterMap()
        register = registermap.add_module("m1").add_register("r1")
        register.add_field("whole", (0, 31))

        root = _generate(registermap, tmp_path)

        fields = _fields(_registers(_peripherals(root)[0])[0])
        assert [("whole", "0", "32")] == [
            (
                f.findtext("name"),
                f.findtext("bitOffset"),
                f.findtext("bitWidth"),
            )
            for f in fields
        ]

    def test_empty_field_description_emits_no_description_element(
        self, tmp_path
    ):
        registermap = RegisterMap()
        register = registermap.add_module("m1").add_register("r1")
        register.add_field("plain", (0, 3))

        root = _generate(registermap, tmp_path)

        field = _fields(_registers(_peripherals(root)[0])[0])[0]
        assert ["name", "bitOffset", "bitWidth"] == [c.tag for c in field]

    def test_fields_emitted_in_ascending_bit_offset_regardless_of_add_order(
        self, tmp_path
    ):
        registermap = RegisterMap()
        register = registermap.add_module("m1").add_register("r1")
        register.add_field("hi", (8, 15))
        register.add_field("lo", (0, 3))

        root = _generate(registermap, tmp_path)

        fields = _fields(_registers(_peripherals(root)[0])[0])
        assert ["lo", "hi"] == [f.findtext("name") for f in fields]

    def test_register_with_no_fields_emits_no_fields_element(self, tmp_path):
        registermap = RegisterMap()
        registermap.add_module("m1").add_register("r1")

        root = _generate(registermap, tmp_path)

        register = _registers(_peripherals(root)[0])[0]
        assert register.find("fields") is None

    def test_xml_special_characters_round_trip_through_generated_file(
        self, tmp_path
    ):
        registermap = RegisterMap()
        module = registermap.add_module("m&1")
        module["description"] = "mod <a> & b"
        register = module.add_register("r<1")
        register["description"] = "reg <b> & c"
        field = register.add_field("f>1", (0, 3))
        field["description"] = "fld <c> & d"

        root = _generate(registermap, tmp_path)

        peripheral = _peripherals(root)[0]
        element = _registers(peripheral)[0]
        element_field = _fields(element)[0]
        assert [
            ("m&1", "mod <a> & b"),
            ("r<1", "reg <b> & c"),
            ("f>1", "fld <c> & d"),
        ] == [
            (e.findtext("name"), e.findtext("description"))
            for e in (peripheral, element, element_field)
        ]


class TestSvdGenerateXmlIllegalText:
    def test_control_char_in_field_description_raises(self, tmp_path):
        registermap = RegisterMap()
        register = registermap.add_module("m1").add_register("r1")
        register.add_field("f1", (0, 3))["description"] = "bad\x01text"

        with pytest.raises(ConfigurationError, match=r"field.*f1.*\\x01"):
            _generate(registermap, tmp_path)

    def test_carriage_return_in_register_description_raises(self, tmp_path):
        registermap = RegisterMap()
        register = registermap.add_module("m1").add_register("r1")
        register["description"] = "line1\r\nline2"
        register.add_field("f1", (0, 3))

        with pytest.raises(ConfigurationError, match=r"register.*r1.*\\r"):
            _generate(registermap, tmp_path)

    def test_control_char_in_module_name_raises(self, tmp_path):
        registermap = RegisterMap()
        module = registermap.add_module("m\x02x")
        module.add_register("r1").add_field("f1", (0, 3))

        with pytest.raises(ConfigurationError, match=r"module.*\\x02"):
            _generate(registermap, tmp_path)

    def test_nothing_is_written_on_failure(self, tmp_path):
        registermap = RegisterMap()
        register = registermap.add_module("m1").add_register("r1")
        register.add_field("f1", (0, 3))["description"] = "bad\x01"

        with pytest.raises(ConfigurationError):
            _generate(registermap, tmp_path)

        assert [] == list(tmp_path.iterdir())

    def test_tab_and_newline_are_accepted_and_round_trip(self, tmp_path):
        registermap = RegisterMap()
        register = registermap.add_module("m1").add_register("r1")
        register.add_field("f1", (0, 3))["description"] = "a\tb\nc & <d>"

        root = _generate(registermap, tmp_path)

        field = _fields(_registers(_peripherals(root)[0])[0])[0]
        assert "a\tb\nc & <d>" == field.findtext("description")


class TestSvdGenerateOrdering:
    def test_peripherals_emitted_in_ascending_base_address(
        self, tmp_path, monkeypatch
    ):
        registermap = RegisterMap()
        high = registermap.add_module("high")
        high.add_register("r1").add_field("f1", (0, 0))
        low = registermap.add_module("low")
        low.add_register("r2").add_field("f2", (0, 0))
        _stub_instance_addresses(
            monkeypatch, high, {"high": [0x100], "low": [0x10]}
        )

        root = _generate(registermap, tmp_path)

        assert ["low", "high"] == [
            p.findtext("name") for p in _peripherals(root)
        ]

    def test_registers_emitted_in_ascending_address_offset(
        self, tmp_path, monkeypatch
    ):
        registermap = RegisterMap()
        module = registermap.add_module("m1")
        first = module.add_register("first")
        first.add_field("f1", (0, 0))
        second = module.add_register("second")
        second.add_field("f2", (0, 0))
        offsets = {"first": 4, "second": 0}
        monkeypatch.setattr(
            type(first),
            "module_offset",
            property(lambda self: offsets[self["name"]]),
        )

        root = _generate(registermap, tmp_path)

        assert ["second", "first"] == [
            r.findtext("name") for r in _registers(_peripherals(root)[0])
        ]

    def test_multi_instance_peripherals_interleave_with_other_modules(
        self, tmp_path, monkeypatch
    ):
        registermap = RegisterMap()
        multi = registermap.add_module("a")
        multi.add_register("r1").add_field("f1", (0, 0))
        multi["instances"] = 2
        other = registermap.add_module("b")
        other.add_register("r2").add_field("f2", (0, 0))
        _stub_instance_addresses(
            monkeypatch, multi, {"a": [0x0, 0x20], "b": [0x10]}
        )

        root = _generate(registermap, tmp_path)

        assert ["a0", "b", "a1"] == [
            p.findtext("name") for p in _peripherals(root)
        ]

    def test_equal_addresses_tie_break_by_module_name_then_instance(
        self, tmp_path, monkeypatch
    ):
        registermap = RegisterMap()
        zed = registermap.add_module("zed")
        zed.add_register("r1").add_field("f1", (0, 0))
        zed["instances"] = 2
        alpha = registermap.add_module("alpha")
        alpha.add_register("r2").add_field("f2", (0, 0))
        _stub_instance_addresses(
            monkeypatch, zed, {"zed": [0x8, 0x8], "alpha": [0x8]}
        )

        root = _generate(registermap, tmp_path)

        assert ["alpha", "zed0", "zed1"] == [
            p.findtext("name") for p in _peripherals(root)
        ]

    def test_unresolved_address_raises_configuration_error_when_collecting(
        self, tmp_path, monkeypatch
    ):
        registermap = RegisterMap()
        valid = registermap.add_module("valid")
        valid.add_register("r1").add_field("f1", (0, 0))
        unresolved = registermap.add_module("unresolved")
        unresolved.add_register("r2").add_field("f2", (0, 0))
        _stub_instance_addresses(
            monkeypatch,
            valid,
            {"valid": [0x10], "unresolved": [0x20, None]},
        )

        with pytest.raises(ConfigurationError) as exc_info:
            _generate(registermap, tmp_path)

        assert "unresolved" in str(exc_info.value)
        assert "instance 1" in str(exc_info.value)


class TestSvdGenerateDeviceMetadata:
    @pytest.fixture()
    def elements_context(self):
        self.registermap = RegisterMap()
        self.registermap["description"] = "non-empty map description"
        self.registermap.add_module("m1").add_register("ctrl").add_field(
            "enable", (0, 0)
        )

    def test_version_element_present_and_empty_despite_map_description(
        self, elements_context, tmp_path
    ):
        root = _generate(self.registermap, tmp_path)

        version = root.find("version")
        assert version is not None
        assert not version.text

    def test_width_element_is_32(self, elements_context, tmp_path):
        root = _generate(self.registermap, tmp_path)

        assert "32" == root.findtext("width")

    def test_device_contains_device_level_hooks_todo_comment(
        self, elements_context, tmp_path
    ):
        root = _generate(self.registermap, tmp_path, insert_comments=True)

        comments = [child.text for child in root if child.tag == ET.Comment]
        assert any(
            "TODO: device-level hooks (version, width, ...)" in c
            for c in comments
        )


class TestSvdLicenseWarning:
    _LOGGER_NAME = "registermap.export.svd.register_map"

    def test_license_lines_emit_warning_that_license_is_ignored_for_svd(
        self, tmp_path, caplog
    ):
        options = SvdOptions()
        options.output = str(tmp_path)

        with caplog.at_level(logging.WARNING, logger=self._LOGGER_NAME):
            Output(options, license_text_lines=["Some license text"])

        records = [
            r
            for r in caplog.records
            if r.name == self._LOGGER_NAME
            and r.levelno == logging.WARNING
            and "license" in r.getMessage().lower()
            and "svd" in r.getMessage().lower()
        ]
        assert 1 == len(records)

    def test_no_license_lines_emit_no_license_warning(self, tmp_path, caplog):
        options = SvdOptions()
        options.output = str(tmp_path)

        with caplog.at_level(logging.WARNING, logger=self._LOGGER_NAME):
            Output(options)

        assert [] == [r for r in caplog.records if r.name == self._LOGGER_NAME]
