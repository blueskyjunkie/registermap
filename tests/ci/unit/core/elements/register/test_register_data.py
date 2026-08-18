"""
Test that Register delegates its core parameters to the io_model RegisterData
model, observable through the public `data` property.
"""
#
# Copyright 2024 Russell Smiley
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

import pytest

from registermap.core.elements.register import Register
from registermap.core.io_model import StructuredName
from registermap.core.io_model._register import RegisterData
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection


class TestRegisterDelegatesToRegisterData:
    @pytest.fixture()
    def this_context(self):
        self.register = Register(MemoryConfiguration(), SetCollection())

    def test_constructs_private_register_data_model(self, this_context):
        # R01: the public `data` property exposes the pydantic model so the
        # delegation is observable without private access.
        # specs/system/004-io-model-migration/ RN1
        data = self.register.data

        assert isinstance(data, RegisterData)
        assert data.description == ""
        assert data.summary == ""
        assert data.structured_name is None

    def test_description_writes_through_to_base(self, this_context):
        # specs/system/004-io-model-migration/ RN1
        self.register["description"] = "hi"

        assert self.register.data.description == "hi"

    def test_summary_writes_through_to_base(self, this_context):
        # specs/system/004-io-model-migration/ RN1
        self.register["summary"] = "hi"

        assert self.register.data.summary == "hi"

    def test_assigns_structured_name_to_base(self, this_context):
        # structured_name is assigned once by the owning Module via
        # _assign_structured_name, the cross-class owner contract. The public
        # `data` / `structured_name` surfaces observe what the caller
        # assigned.
        # specs/system/004-io-model-migration/ RN1
        self.register._assign_structured_name(StructuredName("m0.r0"))

        assert self.register.data.structured_name == StructuredName("m0.r0")
        assert self.register.structured_name == StructuredName("m0.r0")

    def test_name_writes_through_to_base(self, this_context):
        # RN2: the legacy `name` dict write mirrors onto the pydantic model,
        # like RN1's description/summary.
        # specs/system/004-io-model-migration/ RN2
        self.register["name"] = "myreg"

        assert self.register.data.name == "myreg"

    def test_default_name_is_unassigned_placeholder(self, this_context):
        # RN2: until a name is written, data.name holds the "unassigned"
        # placeholder -- distinct from the legacy Parameter default of None.
        # specs/system/004-io-model-migration/ RN2
        assert self.register.data.name == "unassigned"
