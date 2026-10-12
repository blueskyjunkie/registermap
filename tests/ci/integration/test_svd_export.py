# Copyright (c) 2018 Russell Smiley
#
# This file is part of registerMap.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.

import xml.etree.ElementTree as ET

import pytest

from registermap.core._registermap import RegisterMap, load, save
from registermap.exporter import main


def _export(register_map, tmp_path, name="myMap"):
    """Save the map to YAML then export it via the real CLI entry point."""
    yaml_path = tmp_path / "map.yml"
    output_directory = tmp_path / "out"
    output_directory.mkdir()

    save(str(yaml_path), register_map)
    main(["-n", name, str(yaml_path), "svd", str(output_directory)])

    svd_path = output_directory / "{0}.svd".format(name)
    assert svd_path.is_file()

    return ET.parse(svd_path).getroot()


def _peripherals(root):
    return root.find("peripherals").findall("peripheral")


class TestSvdExportEndToEnd:
    @pytest.fixture()
    def register_map(self):
        this_map = RegisterMap()

        multi = this_map.add_module("multi")
        ro_register = multi.add_register("roReg")
        ro_register.add_field("f1", (0, 7))
        ro_register["mode"] = "ro"
        rw_register = multi.add_register("rwReg")
        rw_register.add_field("f2", (0, 15))
        rw_register["mode"] = "rw"
        # Set after registers: instances before add_register hits a core
        # review_size_change TypeError (None end_address).
        multi["instances"] = 3

        single = this_map.add_module("single")
        wo_register = single.add_register("woReg")
        wo_register.add_field("f3", (0, 31))
        wo_register["mode"] = "wo"

        return this_map

    def test_svd_file_has_device_root_and_peripherals(
        self, register_map, tmp_path
    ):
        root = _export(register_map, tmp_path)

        assert "device" == root.tag
        assert root.find("peripherals") is not None

    def test_one_peripheral_per_module_instance(self, register_map, tmp_path):
        root = _export(register_map, tmp_path)

        names = [p.findtext("name") for p in _peripherals(root)]

        assert 4 == len(names)
        assert {"multi0", "multi1", "multi2", "single"} == set(names)

    def test_register_access_follows_mode(self, register_map, tmp_path):
        root = _export(register_map, tmp_path)

        access = {}
        for peripheral in _peripherals(root):
            for register in peripheral.find("registers").findall("register"):
                access.setdefault(register.findtext("name"), set()).add(
                    register.findtext("access")
                )

        assert {
            "roReg": {"read-only"},
            "rwReg": {"read-write"},
            "woReg": {"write-only"},
        } == access

    def test_version_element_present_and_empty(self, register_map, tmp_path):
        root = _export(register_map, tmp_path)

        version = root.find("version")

        assert version is not None
        assert not version.text


class TestSvdExportConstraintsRoundTrip:
    @pytest.fixture()
    def register_map(self):
        this_map = RegisterMap()

        first = this_map.add_module("first")
        first_reg = first.add_register("firstReg")
        first_reg.add_field("f1", (0, 15))

        fixed = this_map.add_module("fixed")
        fixed["constraints"]["fixedAddress"] = 0x1000
        fixed_a = fixed.add_register("fixedA")
        fixed_a.add_field("fa", (0, 7))
        fixed_b = fixed.add_register("fixedB")
        fixed_b.add_field("fb", (0, 31))

        aligned = this_map.add_module("aligned")
        aligned["constraints"]["alignmentMemoryUnits"] = 0x40
        aligned_a = aligned.add_register("alignedA")
        aligned_a.add_field("aa", (0, 31))
        aligned_b = aligned.add_register("alignedB")
        aligned_b.add_field("ab", (0, 15))

        self.modules = {
            "first": (first, [first_reg]),
            "fixed": (fixed, [fixed_a, fixed_b]),
            "aligned": (aligned, [aligned_a, aligned_b]),
        }

        return this_map

    def _expected(self, register_map):
        unit_bytes = register_map.memory.memory_unit_bits // 8
        expected = {}
        for name in ("first", "fixed", "aligned"):
            module, module_registers = self.modules[name]
            registers = {}
            for register in module_registers:
                registers[register["name"]] = (
                    register.module_offset * unit_bytes,
                    register.size_bits,
                )
            expected[name] = (module.base_address * unit_bytes, registers)
        return expected

    @staticmethod
    def _emitted(root):
        emitted = {}
        for peripheral in _peripherals(root):
            registers = {
                r.findtext("name"): (
                    int(r.findtext("addressOffset"), 0),
                    int(r.findtext("size")),
                )
                for r in peripheral.find("registers").findall("register")
            }
            emitted[peripheral.findtext("name")] = (
                int(peripheral.findtext("baseAddress"), 0),
                registers,
            )
        return emitted

    def test_original_map_resolved_values_are_exported(
        self, register_map, tmp_path
    ):
        expected = self._expected(register_map)
        # Sanity check: the constraints actually did something.
        assert 0x1000 == expected["fixed"][0]
        assert 0 == expected["aligned"][0] % 0x40

        emitted = self._emitted(_export(register_map, tmp_path))

        assert expected == emitted

    def test_reloaded_map_exports_same_values(self, register_map, tmp_path):
        expected = self._expected(register_map)

        yaml_path = tmp_path / "first.yml"
        save(str(yaml_path), register_map)
        reloaded = load(str(yaml_path))

        export_path = tmp_path / "second"
        export_path.mkdir()
        emitted = self._emitted(_export(reloaded, export_path))

        assert expected == emitted


class TestSvdInstanceBaseAddresses:
    def test_peripheral_base_addresses_are_aligned_stride_in_bytes(
        self, tmp_path
    ):
        this_map = RegisterMap()
        m1 = this_map.add_module("m1")
        # 24 bits -> 3 memory units (8 bit units).
        m1.add_register("r1").add_field("f1", (0, 23))
        this_map.add_module("m2").add_register("r2").add_field("f2", (0, 7))
        m1["constraints"]["fixedAddress"] = 0x40
        m1["instances"] = 3
        m1["constraints"]["alignmentMemoryUnits"] = 4
        unit_bytes = this_map.memory.memory_unit_bits // 8

        # exporter.main reloads the map from YAML, so this guards the
        # reloaded path, not the in-memory map.
        root = _export(this_map, tmp_path)

        emitted = {
            p.findtext("name"): int(p.findtext("baseAddress"), 0)
            for p in _peripherals(root)
        }

        expected = {
            "m10": 0x40 * unit_bytes,
            "m11": 0x44 * unit_bytes,
            "m12": 0x48 * unit_bytes,
        }
        assert expected == {k: emitted[k] for k in expected}
