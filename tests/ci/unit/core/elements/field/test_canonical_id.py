#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.elements.field import Field
from registermap.core.elements.module import Module
from registermap.core.elements.register import RegisterInstance
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import FieldSet


class TestFieldCanonicalId:
    @pytest.fixture()
    def this_context(self):
        self.field_set = FieldSet()
        self.memory_space = MemoryConfiguration()

    def test_global_canonical_id(self, this_context):
        field_name = "thisField"

        test_field = Field()
        test_field["name"] = field_name

        expected_canonical_id = "{0}".format(field_name)

        assert test_field.canonical_id == expected_canonical_id
        assert test_field["global"]

    def test_local_canonical_id(self, this_context):
        field_name = "thisField"
        module_name = "thisModule"
        register_name = "thisRegister"

        parent_module = Module(self.memory_space, self.field_set)
        parent_module["name"] = module_name

        parent_register = RegisterInstance(
            self.memory_space,
            parent=parent_module,
            set_collection=self.field_set,
        )
        parent_register["name"] = register_name

        test_field = Field(parent=parent_register)
        test_field["name"] = field_name

        expected_canonical_id = "{0}.{1}.{2}".format(
            module_name, register_name, field_name
        )

        assert test_field.canonical_id == expected_canonical_id
        assert not test_field["global"]
