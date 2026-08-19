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

from registermap.core.elements.register import RegisterInstance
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
