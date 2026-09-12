#
# Copyright 2018 Russell Smiley
#
# This file is part of registerMap.
#
# registerMap is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# registerMap is distributed in the hope that it will be useful
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with registerMap.  If not, see <http://www.gnu.org/licenses/>.
#

import pytest

from registermap.core.elements.module import Module
from registermap.core.elements.register import RegisterInstance
from registermap.core.io_model import ConstraintCollection
from registermap.core.io_model._register import RegisterData
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection

from .common import (
    CommonDescriptionParameterTests,
    CommonFieldIntervalTests,
    CommonFieldTests,
    CommonModeParameterTests,
    CommonNameParameterTests,
    CommonPublicParameterTests,
    CommonSizeBitsTests,
    CommonSummaryParameterTests,
    CommonUserDefinedParameterTests,
    CommonYamlIoTests,
)


class TestRegisterDescription(
    CommonDescriptionParameterTests.TestRegisterDescription
):
    RegisterType = RegisterInstance


class TestRegisterDefaultFieldInterval(
    CommonFieldIntervalTests.TestRegisterDefaultFieldInterval
):
    RegisterType = RegisterInstance


class TestRegisterFields(CommonFieldTests.TestRegisterFields):
    RegisterType = RegisterInstance


class TestFieldsMultipleRegisters(CommonFieldTests.TestFieldsMultipleRegisters):
    RegisterType = RegisterInstance


class TestRegisterMode(CommonModeParameterTests.TestRegisterMode):
    RegisterType = RegisterInstance


class TestRegisterName(CommonNameParameterTests.TestRegisterName):
    RegisterType = RegisterInstance


class TestRegisterPublic(CommonPublicParameterTests.TestRegisterPublic):
    RegisterType = RegisterInstance


class TestRegisterSize(CommonSizeBitsTests.TestRegisterSize):
    RegisterType = RegisterInstance


class TestRegisterSizeBits(CommonSizeBitsTests.TestRegisterSizeBits):
    RegisterType = RegisterInstance


class TestRegisterSummary(CommonSummaryParameterTests.TestRegisterSummary):
    RegisterType = RegisterInstance


class TestRegisterUserDefinedParameter(
    CommonUserDefinedParameterTests.TestRegisterUserDefinedParameter
):
    RegisterType = RegisterInstance


class TestRegisterYamlLoadSave(CommonYamlIoTests.TestRegisterYamlLoadSave):
    RegisterType = RegisterInstance


class TestRegisterYamlLoadSaveCanonicalId(
    CommonYamlIoTests.TestRegisterYamlLoadSaveCanonicalId
):
    RegisterType = RegisterInstance


class TestRegisterYamlParameters(CommonYamlIoTests.TestRegisterYamlParameters):
    RegisterType = RegisterInstance


class TestLoadSaveUserDefinedParameter(
    CommonYamlIoTests.TestLoadSaveUserDefinedParameter
):
    RegisterType = RegisterInstance


class TestRegisterInstanceData:
    @pytest.fixture()
    def this_context(self):
        self.register_instance = RegisterInstance(
            MemoryConfiguration(), set_collection=SetCollection()
        )

    def test_data_reflects_wrapped_register_data(self, this_context):
        # RN8: RegisterInstance (what Module.add_register actually returns)
        # forwards a public `data` accessor to the wrapped Register's own
        # `data`, so RegisterData (mirrored by RN1-RN7) is reachable without
        # reaching into the private, wrapped Register directly.
        # specs/system/004-io-model-migration/ RN8
        self.register_instance["description"] = "hi"

        data = self.register_instance.data

        assert isinstance(data, RegisterData)
        assert data.description == "hi"


class TestRegisterInstanceFromData:
    """specs/system/004-io-model-migration/ next slice (RED).

    `RegisterInstance.from_data` builds a `RegisterInstance` directly from
    an already-validated `RegisterData`, mirroring the existing
    `from_yaml_data` classmethod's shape (this same file, above): build the
    wrapped `Register` via `Register.from_data`, wrap it in `cls(...)`, and
    register it in `set_collection.register_set`. Mirrors
    `TestRegisterFromData`'s style (test_register_data.py).
    """

    def test_basic_scalar_wiring_and_registered_in_set_collection(self):
        model = RegisterData(
            name="r0",
            constraints=ConstraintCollection(),
            bit_fields=[],
            bit_map=[],
        )
        set_collection = SetCollection()

        instance = RegisterInstance.from_data(
            model, MemoryConfiguration(), set_collection
        )

        assert instance["name"] == "r0"
        assert any(r.canonical_id == "r0" for r in set_collection.register_set)

    def test_parent_module_is_wired(self):
        memory_space = MemoryConfiguration()
        set_collection = SetCollection()
        parent_module = Module(memory_space, set_collection)
        model = RegisterData(
            name="r0",
            constraints=ConstraintCollection(),
            bit_fields=[],
            bit_map=[],
        )

        instance = RegisterInstance.from_data(
            model, memory_space, set_collection, parent=parent_module
        )

        assert instance.parent is parent_module
