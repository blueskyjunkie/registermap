"""
Test that Field delegates its core parameters to the io_model FieldData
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

from registermap.core.elements.field import Field
from registermap.core.elements.register import Register, RegisterInstance
from registermap.core.io_model import FieldData, StructuredName
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection
from registermap.exceptions import ConfigurationError, ParseError


class TestFieldDelegatesToFieldData:
    @pytest.fixture()
    def this_context(self):
        self.field = Field()

    @pytest.fixture()
    def structured_register_context(self):
        self.set_collection = SetCollection()
        self.memory = MemoryConfiguration()
        self.register = RegisterInstance(
            self.memory, set_collection=self.set_collection
        )
        self.register._assign_structured_name(StructuredName("m0.r0"))

    def test_default_field_data_parent_is_none(self, this_context):
        # specs/system/004-io-model-migration/ B4: a fresh Field is global
        # (no parent register) so data.parent defaults to None.
        assert self.field.data.parent is None
        assert self.field.parent is None

    def test_convert_to_global_leaves_parent_none(
        self, structured_register_context
    ):
        # specs/system/004-io-model-migration/ B4: converting a global field
        # keeps data.parent as None (already global).
        test_field = self.register.add_field(
            "fieldName", [0, 4], (0, 4), is_global=True
        )

        assert test_field["global"]
        assert test_field.data.parent is None

        test_field.convert_to_global()

        assert test_field.data.parent is None
        assert test_field.parent is None

    def test_convert_to_local_mirrors_structured_parent(
        self, structured_register_context
    ):
        # specs/system/004-io-model-migration/ B4: converting a global field
        # to a register that has a structured_name must mirror that
        # structured_name onto data.parent. [RED: data.parent stays None
        # because nothing mirrors __parent_register -> __base.parent.]
        field = self.register.add_field(
            "fieldName", [0, 4], (0, 4), is_global=True
        )

        assert field["global"]
        assert field.data.parent is None

        field.convert_to_local(self.register)

        assert field.data.parent is not None
        assert str(field.data.parent) == "m0.r0"

    def test_constructs_private_field_data_model(self, this_context):
        # The public `data` property exposes the pydantic model so the
        # delegation is observable without private access.
        data = self.field.data

        assert isinstance(data, FieldData)
        assert data.description == ""
        assert data.summary == ""
        assert data.structured_name is None

    def test_assigns_structured_name_to_base(self, this_context):
        # structured_name is caller-assigned (owning Register or RegisterMap)
        # via _assign_structured_name, the cross-class owner contract; it is
        # not settable through any Field public API. The public `data` /
        # `structured_name` surfaces observe what the caller assigned.
        self.field._assign_structured_name(StructuredName("m1"))

        assert self.field.data.structured_name == StructuredName("m1")
        assert self.field.structured_name == StructuredName("m1")

    def test_name_writes_through_private_base(self, this_context):
        # specs/system/004-io-model-migration/ B2: name mirrors onto the
        # pydantic FieldData model like description/summary do, while every
        # read path (canonical_id, to_yaml_data) stays on __core_data.
        assert self.field.data.name == "unassigned"

        self.field["name"] = "myfield"

        assert self.field.data.name == "myfield"

    def test_description_writes_through_private_base(self, this_context):
        self.field["description"] = "a description"

        assert self.field.data.description == "a description"
        assert self.field.data.summary == ""

    def test_summary_writes_through_private_base(self, this_context):
        self.field["summary"] = "a summary"

        assert self.field.data.summary == "a summary"

    def test_reset_value_writes_through_to_base(self, this_context):
        # specs/system/004-io-model-migration/ B3: resetValue mirrors onto
        # the pydantic FieldData model like description/summary/name do.
        self.field["size"] = 8
        self.field["resetValue"] = 0xFF

        assert self.field.data.reset_value == 0xFF
        assert self.field.data.size == 8

    def test_size_writes_through_to_base(self, this_context):
        # specs/system/004-io-model-migration/ B3: size mirrors onto the
        # pydantic FieldData model.
        self.field["size"] = 4

        assert self.field.data.size == 4

    def test_shrinking_size_below_reset_value_rejected(self, this_context):
        # specs/system/004-io-model-migration/ B3: shrinking a field's size
        # below its resetValue's capacity is now a configuration error
        # (legacy silently allowed it).
        self.field["size"] = 4
        self.field["resetValue"] = 7

        with pytest.raises(ConfigurationError):
            self.field["size"] = 2

    def test_yaml_decode_over_max_reset_value_rejected(self):
        # specs/system/004-io-model-migration/ B3: a YAML reset value that
        # exceeds the field's capacity is rejected at decode time (legacy
        # silently accepted it).
        with pytest.raises(ConfigurationError):
            Field.from_yaml_data(
                {"field": {"name": "f", "size": 2, "resetValue": 5}}
            )

    def test_yaml_decode_non_string_description_rejected(self):
        # specs/system/004-io-model-migration/ B5: a YAML description that
        # is not a string is rejected at decode time (legacy silently
        # accepted it).
        with pytest.raises(ConfigurationError):
            Field.from_yaml_data(
                {
                    "field": {
                        "name": "f",
                        "size": 1,
                        "resetValue": 0,
                        "description": 42,
                    }
                }
            )

    def test_yaml_decode_non_string_summary_rejected(self):
        # specs/system/004-io-model-migration/ B5: a YAML summary that is
        # not a string is rejected at decode time (legacy silently accepted
        # it).
        with pytest.raises(ConfigurationError):
            Field.from_yaml_data(
                {
                    "field": {
                        "name": "f",
                        "size": 1,
                        "resetValue": 0,
                        "summary": 42,
                    }
                }
            )

    def test_yaml_decode_string_description_accepted(self):
        # specs/system/004-io-model-migration/ B5: a string description
        # still decodes fine (guard against over-rejection).
        field = Field.from_yaml_data(
            {
                "field": {
                    "name": "f",
                    "size": 1,
                    "resetValue": 0,
                    "description": "hi",
                }
            }
        )

        assert field["description"] == "hi"


class TestFieldParentSerializeFlip:
    """specs/system/004-io-model-migration/ slice B8 (RED).

    B8 moves the serialized `parent` representation off the fresh
    recompute-from-live-register path in `Field.__encode_core_parameters`
    onto a recompute-fresh mirror kept on `FieldData.parent` (`data.parent`),
    fired from `record_parent` / `convert_to_local` / `convert_to_global` and
    re-run at encode time. These tests pin the target behaviour: every path
    that sets the live parent register must leave `data.parent` equal to what
    the encoder emits (parent register's `structured_name` if it has one,
    else its `canonical_id`, else absent for a global field).
    """

    @pytest.fixture()
    def structured_register_context(self):
        self.set_collection = SetCollection()
        self.memory = MemoryConfiguration()
        self.register = RegisterInstance(
            self.memory, set_collection=self.set_collection
        )
        self.register._assign_structured_name(StructuredName("m0.r0"))

    def test_add_field_on_structured_register_reflected_in_data_parent(
        self, structured_register_context
    ):
        # A plain add_field of a local field onto a structured-named register
        # must mirror that register's structured_name onto data.parent.
        # RED today: plain add_field never touches __base.parent (only the
        # YAML-decode / convert_to_local paths do), so it stays None.
        field = self.register.add_field("f", [0, 4], (0, 4))

        assert field.data.parent is not None
        assert str(field.data.parent) == "m0.r0"

    def test_add_field_on_bare_register_reflected_in_data_parent(self):
        # A local field on a register with no structured_name must mirror the
        # register's plain canonical_id fallback onto data.parent.
        # RED today: plain add_field never touches __base.parent.
        register = Register(MemoryConfiguration(), SetCollection())
        register["name"] = "r0"

        field = register.add_field("f", [0, 4], (0, 4))

        assert field.data.parent is not None
        assert str(field.data.parent) == field.parent.canonical_id

    def test_global_field_data_parent_is_none_and_absent_from_yaml(
        self, structured_register_context
    ):
        # A global field has no parent: data.parent is None and the "parent"
        # key is omitted from YAML entirely (pin -- likely already green).
        field = self.register.add_field("f", [0, 4], (0, 4), is_global=True)

        assert field.data.parent is None
        assert "parent" not in field.to_yaml_data()["field"]

    def test_encoded_parent_matches_data_parent_after_convert_to_local(
        self, structured_register_context
    ):
        # convert_to_local then convert_to_global: the encoded "parent" value
        # and data.parent must agree at every step.
        field = self.register.add_field("f", [0, 4], (0, 4), is_global=True)

        field.convert_to_local(self.register)

        assert (
            field.to_yaml_data()["field"]["parent"]
            == str(field.data.parent)
            == "m0.r0"
        )

        field.convert_to_global()

        assert "parent" not in field.to_yaml_data()["field"]
        assert field.data.parent is None

    def test_yaml_decode_local_field_on_bare_register_reflected_in_data_parent(
        self,
    ):
        # YAML decode of a local field whose parent register has no
        # structured_name must mirror the canonical_id onto data.parent.
        # RED today: record_parent only mirrors when the parent register has
        # a structured_name.
        parent = Register(MemoryConfiguration(), SetCollection())
        parent["name"] = "r0"

        field = Field.from_yaml_data(
            {
                "field": {
                    "name": "f",
                    "size": 4,
                    "resetValue": 0,
                    "parent": parent.canonical_id,
                }
            },
            parent_register=parent,
        )

        assert field.data.parent is not None
        assert str(field.data.parent) == parent.canonical_id

    def test_parent_property_returns_live_register_object(self):
        # sub-task 3.3: Field.parent stays the live register object
        # (live-collaborator rule), unchanged by B8 -- green today.
        register = Register(MemoryConfiguration(), SetCollection())

        field = register.add_field("f", [0, 4], (0, 4))

        assert field.parent is register
        assert not isinstance(field.parent, StructuredName)


class TestFieldUserDefinedMirror:
    """specs/system/004-io-model-migration/ slice UD1.

    After a user-defined parameter is set, ``field.data.user_defined``
    must reflect the live legacy ``__user_data`` (key -> Parameter.value).
    """

    def test_set_item_mirrors_onto_data(self):
        under_test = Field()

        under_test["myKey"] = "v"

        assert under_test.data.user_defined == {"myKey": "v"}

    def test_from_yaml_data_mirrors_onto_data(self):
        under_test = Field.from_yaml_data(
            {
                "field": {
                    "name": "f",
                    "size": 1,
                    "resetValue": 0,
                    "myKey": "v",
                }
            }
        )

        assert under_test.data.user_defined == {"myKey": "v"}

    def test_user_defined_survives_commit_base_rebuild_on_size_write(self):
        # slice UD1: a `size` write triggers a `_commit_base` rebuild of
        # FieldData. The user_defined mirror must be carried across that
        # rebuild (the `user_defined=base.user_defined` carry in
        # `_field.py::_commit_base`). Without that carry this resets to {}.
        under_test = Field()
        under_test["meta"] = 1

        under_test["size"] = 8

        assert under_test.data.user_defined == {"meta": 1}


class TestFieldFromData:
    """specs/system/004-io-model-migration/ slice RM5.2 (RED).

    `Field.from_data` builds a `Field` directly from an already-validated
    `FieldData` instance (attribute reads), replacing the legacy
    dict+parse-helpers `__decode_field` path used by `from_yaml_data`.
    """

    def test_global_field_has_no_parent(self):
        model = FieldData(name="f", reset_value=0, size=4)

        field = Field.from_data(model)

        assert field["global"] is True
        assert field.parent is None
        assert field.data.parent is None
        assert field["name"] == "f"
        assert field.data.size == 4

    def test_global_field_ignores_passed_parent_register(self):
        # A FieldData.parent of None must never adopt a passed
        # parent_register -- matches the legacy decode rule that a field
        # with no on-disk `parent` key never becomes local regardless of
        # what parent context the caller passes.
        model = FieldData(name="f", reset_value=0, size=4)
        register = Register(MemoryConfiguration(), SetCollection())
        register["name"] = "r0"

        field = Field.from_data(model, parent_register=register)

        assert field.parent is None

    def test_local_field_structured_parent_matched(self):
        register = RegisterInstance(
            MemoryConfiguration(), set_collection=SetCollection()
        )
        register._assign_structured_name(StructuredName("m0.r0"))
        model = FieldData(
            name="f",
            reset_value=0,
            size=4,
            parent="m0.r0",
            structured_name="m0.r0.f0",
        )

        field = Field.from_data(model, parent_register=register)

        assert field.parent is register
        assert field["global"] is False
        assert str(field.data.parent) == "m0.r0"
        assert field.structured_name == StructuredName("m0.r0.f0")
        assert field.data.structured_name == StructuredName("m0.r0.f0")

    def test_local_field_bare_parent_matched(self):
        register = Register(MemoryConfiguration(), SetCollection())
        register["name"] = "r0"
        model = FieldData(name="f", reset_value=0, size=4, parent="r0")

        field = Field.from_data(model, parent_register=register)

        assert field.parent is register
        assert field["global"] is False
        assert str(field.data.parent) == "r0"
        assert field.structured_name is None

    def test_missing_parent_register_raises_parse_error(self):
        model = FieldData(name="f", reset_value=0, size=4, parent="r0")

        with pytest.raises(
            ParseError,
            match="^Parent register not specified for YAML acquisition of "
            "a local field",
        ):
            Field.from_data(model)

    def test_mismatched_parent_raises_parse_error(self):
        register = Register(MemoryConfiguration(), SetCollection())
        register["name"] = "otherRegister"
        model = FieldData(name="f", reset_value=0, size=4, parent="r0")

        with pytest.raises(
            ParseError,
            match="^Parent register does not match YAML specification",
        ):
            Field.from_data(model, parent_register=register)

    def test_reset_value_and_size_wired_for_mutation(self):
        model = FieldData(name="f", reset_value=5, size=4)

        field = Field.from_data(model)

        assert field["resetValue"] == 5
        assert field["size"] == 4
        assert field.data.reset_value == 5
        assert field.data.size == 4

        field["size"] = 8

        assert field.data.size == 8

    def test_description_and_summary_copied(self):
        model = FieldData(
            name="f",
            reset_value=0,
            size=4,
            description="d",
            summary="s",
        )

        field = Field.from_data(model)

        assert field["description"] == "d"
        assert field["summary"] == "s"
        assert field.data.description == "d"
        assert field.data.summary == "s"

    def test_user_defined_copied_onto_field(self):
        model = FieldData(
            name="f",
            reset_value=0,
            size=4,
            user_defined={"alpha": 1, "beta": "two"},
        )

        field = Field.from_data(model)

        assert field["alpha"] == 1
        assert field["beta"] == "two"
        assert field.data.user_defined == {"alpha": 1, "beta": "two"}
        assert field.user_parameters == {"alpha": 1, "beta": "two"}
