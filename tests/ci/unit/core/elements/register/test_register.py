#
# Copyright 2016 Russell Smiley
# SPDX-License-Identifier: MIT
#
"""Unit tests for Register."""

import logging

import pytest

from registermap.core.elements.register import Register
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
)

log = logging.getLogger(__name__)


class TestRegisterDescription(
    CommonDescriptionParameterTests.TestRegisterDescription
):
    RegisterType = Register


class TestRegisterDefaultFieldInterval(
    CommonFieldIntervalTests.TestRegisterDefaultFieldInterval
):
    RegisterType = Register


class TestRegisterFields(CommonFieldTests.TestRegisterFields):
    RegisterType = Register


class TestFieldsMultipleRegisters(CommonFieldTests.TestFieldsMultipleRegisters):
    RegisterType = Register


class TestRegisterMode(CommonModeParameterTests.TestRegisterMode):
    RegisterType = Register


class TestRegisterName(CommonNameParameterTests.TestRegisterName):
    RegisterType = Register


class TestRegisterPublic(CommonPublicParameterTests.TestRegisterPublic):
    RegisterType = Register


class TestRegisterSize(CommonSizeBitsTests.TestRegisterSize):
    RegisterType = Register


class TestRegisterSizeBits(CommonSizeBitsTests.TestRegisterSizeBits):
    RegisterType = Register


class TestRegisterSummary(CommonSummaryParameterTests.TestRegisterSummary):
    RegisterType = Register


class TestRegisterUserDefinedParameter(
    CommonUserDefinedParameterTests.TestRegisterUserDefinedParameter
):
    RegisterType = Register


class TestFieldParametersProperty:
    @pytest.fixture()
    def this_context(self):
        self.mock_memoryConfiguration = MemoryConfiguration()
        self.mock_set = SetCollection()

        self.under_test = Register(self.mock_memoryConfiguration, self.mock_set)

    def test_default_core_parameters_property(self, this_context):
        expected_value = {
            # specs/system/004-io-model-migration/ RN8: core_parameters
            # reads "constraints" from the pydantic RegisterData
            # snapshot, not the live ConstraintTable (see
            # test_register_data.py::
            # test_core_parameters_constraints_reads_from_base).
            "constraints": self.under_test.data.constraints,
            "description": "",
            # RN11: likewise "fields" reads the pydantic bit_fields
            # snapshot, not the live Field dict (see test_register_data.py::
            # test_core_parameters_fields_reads_from_base).
            "fields": self.under_test.data.bit_fields,
            "global": True,
            "mode": "rw",
            "name": None,
            "public": True,
            "summary": "",
            # RN12: likewise "bitmap" reads the pydantic bit_map snapshot
            # (see test_register_data.py::
            # test_core_parameters_and_yaml_encode_bitmap_read_from_base).
            "bitmap": self.under_test.data.bit_map,
        }

        actual_value = self.under_test.core_parameters

        assert expected_value == actual_value

    def test_default_user_parameters_property(self, this_context):
        expected_value = dict()

        actual_value = self.under_test.user_parameters

        assert expected_value == actual_value

    def test_user_parameters_property(self, this_context):
        expected_value = {
            "someValue": 123,
        }

        self.under_test["someValue"] = 123

        actual_value = self.under_test.user_parameters

        assert expected_value == actual_value
