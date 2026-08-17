"""
Test that Field delegates its description/summary parameters to the
io_model FieldData model.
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

from registermap.core.elements.field import Field
from registermap.core.io_model import StructuredName
from registermap.core.io_model.field import FieldData


class TestFieldDelegatesToFieldData:
    @pytest.fixture()
    def this_context(self):
        self.field = Field()

    def test_constructs_private_field_data_model(self, this_context):
        base = self.field._Field__base

        assert isinstance(base, FieldData)
        assert base.description == ""
        assert base.summary == ""
        assert base.structured_name is None

    def test_assigns_structured_name_to_base(self, this_context):
        # structured_name is assigned by the caller (owning Register or
        # RegisterMap) via _assign_structured_name, never baked in at
        # construction, so the model must track the caller's value.
        self.field._assign_structured_name(StructuredName("m1"))

        assert self.field._Field__base.structured_name == StructuredName("m1")

    def test_description_writes_through_private_base(self, this_context):
        self.field["description"] = "a description"

        assert self.field._Field__base.description == "a description"
        assert self.field._Field__base.summary == ""

    def test_summary_writes_through_private_base(self, this_context):
        self.field["summary"] = "a summary"

        assert self.field._Field__base.summary == "a summary"
