#
# Copyright 2017 Russell Smiley
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
#

import pytest

import register_map.registerMap as rm
import register_map.structure.elements.base as rmbs
import register_map.structure.memory.configuration as rmm
from register_map.structure.set import SetCollection


class ElementsContext:
    memory_space: rmm.MemoryConfiguration
    register_map: rm.RegisterMap

    acquired_field_set: SetCollection
    source_field_set: SetCollection

    def __init__(self) -> None:
        self.memory_space = rmm.MemoryConfiguration()
        self.register_map = rm.RegisterMap()
        self.source_field_set = SetCollection()

        self.acquired_field_set = SetCollection()

    def create_sample_module(self, name) -> rm.Module:
        module = rm.Module(self.memory_space, self.source_field_set)

        module["name"] = name

        register = module.addRegister("r1")

        register.addField("f1", [3, 5], (3, 5))
        register.addField("f2", [7, 7], (7, 7))

        return module


@pytest.fixture()
def define_context() -> ElementsContext:
    return ElementsContext()


class TestModulesParameter:
    def test_initialization(self, define_context: ElementsContext):
        p = rm.ModulesParameter(define_context.register_map)

        assert p.name == "modules"
        assert isinstance(p.value, rmbs.ElementList)

    def test_empty_yaml_load_save(self, define_context: ElementsContext):
        p = rm.ModulesParameter(define_context.register_map)

        generated_yaml_data = p.to_yamlData()
        decoded_modules = rm.ModulesParameter.from_yamlData(
            generated_yaml_data,
            define_context.register_map,
            define_context.memory_space,
            define_context.acquired_field_set,
        )

        assert len(decoded_modules.value) == 0

    def test_single_module_yaml_load_save(
        self, define_context: ElementsContext
    ):
        module = define_context.create_sample_module("m1")

        p = rm.ModulesParameter(define_context.register_map)
        p.value[module["name"]] = module

        generated_yaml_data = p.to_yamlData()
        decoded_modules = rm.ModulesParameter.from_yamlData(
            generated_yaml_data,
            define_context.register_map,
            define_context.memory_space,
            define_context.acquired_field_set,
        )

        assert (
            decoded_modules.value["m1"]["description"]
            == p.value["m1"]["description"]
        )
        assert decoded_modules.value["m1"]["name"] == p.value["m1"]["name"]
        assert (
            decoded_modules.value["m1"]["summary"] == p.value["m1"]["summary"]
        )

    def test_from_optional_yaml_data(self, define_context: ElementsContext):
        yaml_data = {"mode": "ro"}
        decoded_modules = rm.ModulesParameter.from_yamlData(
            yaml_data,
            define_context.register_map,
            define_context.memory_space,
            define_context.acquired_field_set,
            optional=True,
        )

        assert len(decoded_modules.value) == 0
