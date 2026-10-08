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

"""Unit tests for the SVD Module view numeric byte accessors."""

import pytest

from registermap import RegisterMap
from registermap.exceptions import ConfigurationError
from registermap.export.svd.elements.field import Field
from registermap.export.svd.elements.module import Module
from registermap.export.svd.elements.register import Register


class TestSvdModuleInstanceBaseAddressesBytes:
    @pytest.fixture()
    def elements_context_multi_instance(self):
        self.register_map = RegisterMap()
        self.register_map.memory.memory_unit_bits = 16

        preceding = self.register_map.add_module("preceding")
        preceding.add_register("p1")

        self.module1 = self.register_map.add_module("m1")
        self.module1.add_register("r1")
        self.module1["instances"] = 3

    def test_instance_base_addresses_are_converted_to_bytes(
        self, elements_context_multi_instance
    ):
        export_under_test = Module(self.module1, Register, Field)

        expected_bytes = [
            address * 2 for address in self.module1.instance_base_addresses
        ]

        assert 3 == len(expected_bytes)
        assert expected_bytes == export_under_test.instance_base_addresses_bytes

    def test_instance_base_addresses_are_ascending(
        self, elements_context_multi_instance
    ):
        export_under_test = Module(self.module1, Register, Field)

        actual = export_under_test.instance_base_addresses_bytes

        assert actual == sorted(actual)


class TestSvdModuleUnresolvedInstanceAddress:
    class _StubModuleElement:
        """Element whose second instance start address is unresolved."""

        instance_base_addresses = [0x10, None]

        class memory:
            memory_unit_bits = 8

        def __getitem__(self, item):
            return {"name": "unresolved_module"}[item]

    def test_none_start_address_raises_naming_module_and_instance(self):
        export_under_test = Module(self._StubModuleElement(), Register, Field)

        with pytest.raises(ConfigurationError) as exc_info:
            export_under_test.instance_base_addresses_bytes

        assert "unresolved_module" in str(exc_info.value)
        assert "instance 1" in str(exc_info.value)


class TestSvdModuleUnsupportedAccessors:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")

    def test_address_is_not_implemented(self, elements_context):
        with pytest.raises(NotImplementedError):
            Module(self.module1, Register, Field).address

    def test_offset_is_not_implemented(self, elements_context):
        with pytest.raises(NotImplementedError):
            Module(self.module1, Register, Field).offset


class TestSvdModuleNameAndDescription:
    @pytest.fixture()
    def elements_context(self):
        self.register_map = RegisterMap()
        self.module1 = self.register_map.add_module("m1")

    def test_name_is_module_name(self, elements_context):
        export_under_test = Module(self.module1, Register, Field)

        assert "m1" == export_under_test.name

    def test_description_is_module_description(self, elements_context):
        self.module1["description"] = "a module"

        export_under_test = Module(self.module1, Register, Field)

        assert "a module" == export_under_test.description

    def test_unset_description_is_empty_string(self, elements_context):
        export_under_test = Module(self.module1, Register, Field)

        assert "" == export_under_test.description
