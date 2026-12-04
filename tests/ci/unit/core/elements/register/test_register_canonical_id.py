#
# Copyright 2017 Russell Smiley
# SPDX-License-Identifier: MIT
#

import pytest

from registermap.core.elements.module import Module
from registermap.core.elements.register import Register
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import FieldSet


class TestRegisterCanonicalId:
    @pytest.fixture()
    def this_context(self):
        self.field_set = FieldSet()
        self.memory_space = MemoryConfiguration()

    def test_global_canonical_id(self, this_context):
        register_name = "someName"

        test_register = Register(self.memory_space, self.field_set)
        test_register["name"] = register_name

        expected_canonical_id = "{0}".format(register_name)

        assert test_register.canonical_id == expected_canonical_id
        assert test_register["global"]

    def test_local_canonical_id(self, this_context):
        module_name = "module_name"
        register_name = "someName"

        parent_module = Module(self.memory_space, self.field_set)
        parent_module["name"] = module_name

        test_register = Register(
            self.memory_space, self.field_set, parent=parent_module
        )
        test_register["name"] = register_name

        expected_canonical_id = "{0}.{1}".format(module_name, register_name)

        assert test_register.canonical_id == expected_canonical_id
        assert not test_register["global"]
