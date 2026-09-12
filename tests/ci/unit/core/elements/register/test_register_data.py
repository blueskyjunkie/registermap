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

import logging

import pytest

from registermap.core.bits import BitMap
from registermap.core.elements.register import Register
from registermap.core.io_model import (
    ConstraintCollection,
    FieldData,
    FieldEncapsulation,
    StructuredName,
)
from registermap.core.io_model._bitmap import BitMapData
from registermap.core.io_model._register import Modes, RegisterData
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection
from registermap.exceptions import ParseError

log = logging.getLogger(__name__)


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

    def test_default_name_is_none(self, this_context):
        # RN9: the "unassigned" placeholder is dropped -- RegisterData.name
        # is now Optional[str] = None, matching legacy Register's own
        # Parameter("name", None) default exactly, so this is a pure
        # model-semantics alignment, not a behavior change.
        # specs/system/004-io-model-migration/ RN9
        assert self.register.data.name is None

    def test_getitem_name_reads_from_base(self, this_context):
        # RN9: __getitem__("name") now reads through RegisterData.__base,
        # like description/summary/mode/public (RN4's read-flip). Writing
        # directly to data.name (bypassing __setitem__, which mirrors to
        # both stores) proves the read source is RegisterData, not the
        # legacy Parameter.
        # specs/system/004-io-model-migration/ RN9
        self.register.data.name = "direct"

        assert self.register["name"] == "direct"

    def test_core_parameters_name_reads_from_base(self, this_context):
        # specs/system/004-io-model-migration/ RN9
        self.register.data.name = "direct"

        assert self.register.core_parameters["name"] == "direct"

    def test_canonical_id_reads_name_from_base(self, this_context):
        # RN9: canonical_id (no parent module here, so it's just the name)
        # now reads RegisterData.name instead of the legacy Parameter.
        # specs/system/004-io-model-migration/ RN9
        self.register.data.name = "direct"

        assert self.register.canonical_id == "direct"

    def test_yaml_encode_name_reads_from_base(self, this_context):
        # RN9: to_yaml_data()'s encoded "name" also reads through
        # RegisterData.__base, matching __getitem__/core_parameters.
        # specs/system/004-io-model-migration/ RN9
        self.register.data.name = "direct"

        encoded_yaml_data = self.register.to_yaml_data()

        assert encoded_yaml_data["register"]["name"] == "direct"

    def test_mode_writes_through_to_base(self, this_context):
        # RN3: the legacy `mode` dict write mirrors onto the pydantic model
        # (a legacy-valid mode; io_model Modes aligned to that vocabulary).
        # specs/system/004-io-model-migration/ RN3
        self.register["mode"] = "ro"

        assert self.register.data.mode == "ro"

    def test_public_writes_through_to_base(self, this_context):
        # RN3: the legacy `public` dict write mirrors onto the pydantic model,
        # with a bool (not str) value.
        # specs/system/004-io-model-migration/ RN3
        self.register["public"] = False

        assert self.register.data.is_public is False

    def test_mode_default_is_rw(self, this_context):
        # RN3: until a mode is written, data.mode holds Modes.RW -- the value
        # seeded into __base at construction.
        # specs/system/004-io-model-migration/ RN3
        assert self.register.data.mode == "rw"

    def test_public_default_is_true(self, this_context):
        # RN3: until public is written, data.is_public is True -- the value
        # seeded into __base at construction.
        # specs/system/004-io-model-migration/ RN3
        assert self.register.data.is_public is True

    def test_constraints_write_through_to_base(self, this_context):
        # RN5: mutating a register's live constraint table mirrors onto the
        # pydantic model's ConstraintCollection (a ConstraintTable notifier
        # fires the mirror; the table bypasses Register.__setitem__).
        # specs/system/004-io-model-migration/ RN5
        self.register["constraints"]["fixedAddress"] = 0x100

        assert self.register.data.constraints.fixed_address == 0x100

    def test_core_parameters_constraints_reads_from_base(self, this_context):
        # RN8: `core_parameters["constraints"]` reads the pydantic
        # ConstraintCollection snapshot off `data.constraints`, not the live
        # ConstraintTable -- RN5 already proved the mirror is accurate, so
        # core_parameters can read the snapshot instead.
        # specs/system/004-io-model-migration/ RN8
        self.register["constraints"]["fixedAddress"] = 0x100

        constraints = self.register.core_parameters["constraints"]

        assert constraints == self.register.data.constraints
        assert isinstance(constraints, ConstraintCollection)
        assert constraints.fixed_address == 0x100

    def test_constraint_removal_mirrors_to_base(self, this_context):
        # RN5: deleting a constraint also re-mirrors the collection.
        # specs/system/004-io-model-migration/ RN5
        self.register["constraints"]["fixedAddress"] = 0x100
        del self.register["constraints"]["fixedAddress"]

        assert self.register.data.constraints.fixed_address is None

    def test_bit_fields_write_through_to_base(self, this_context):
        # RN6: adding a field mirrors it onto RegisterData.bit_fields (built
        # from each field's public `data`, a FieldData).
        # specs/system/004-io-model-migration/ RN6
        self.register.add_field("myField", [0, 4], (4, 8))

        bit_fields = self.register.data.bit_fields

        assert len(bit_fields) == 1
        assert bit_fields[0].field.name == "myField"

    def test_bit_fields_refresh_when_field_size_mutated_after_add(
        self, this_context
    ):
        # B7.5: __mirror_bit_fields_to_base captures a FieldData snapshot at
        # add_field time only. Field._commit_base reassigns a brand-new
        # FieldData on every size write, so the snapshot in
        # register.data.bit_fields goes stale the moment the field is
        # mutated afterwards. RN11 made both to_yaml_data()'s "bitFields"
        # and core_parameters["fields"] read that stale snapshot. The encode
        # path must re-run the mirror so it reflects the live field size.
        # specs/system/004-io-model-migration/ B7.5
        field = self.register.add_field("myField", [0, 3], (0, 3))
        assert field["size"] == 4

        field["size"] = 32

        encoded = self.register.to_yaml_data()

        assert encoded["register"]["bitFields"][0]["field"]["size"] == 32
        assert self.register.data.bit_fields[0].field.size == 32

    def test_bit_fields_parent_falls_back_to_canonical_id(self, this_context):
        # RN11: a local field's own FieldData.parent write-through only
        # updates when Field's YAML-decode/convert_to_local path runs with
        # an already-structured_name'd parent -- add_field alone (the
        # common path) never touches it, so it would stay None forever.
        # The mirror recomputes parent fresh from the live register instead
        # (structured_name if assigned, else canonical_id, matching legacy
        # Field.__encode_core_parameters' own live computation), so the
        # snapshot is accurate regardless. This register has no parent
        # module, so it never gets a structured_name.
        # specs/system/004-io-model-migration/ RN11
        self.register["name"] = "reg0"

        self.register.add_field("myField", [0, 4], (4, 8))

        bit_fields = self.register.data.bit_fields

        assert bit_fields[0].field.parent == "reg0"

    def test_bit_fields_global_field_parent_stays_none(self, this_context):
        # RN11: a global field never has a parent -- the freshness fix must
        # not invent one.
        # specs/system/004-io-model-migration/ RN11
        self.register.add_field("myGlobalField", [0, 4], (4, 8), is_global=True)

        bit_fields = self.register.data.bit_fields

        assert bit_fields[0].field.parent is None

    def test_core_parameters_fields_reads_from_base(self, this_context):
        # RN11: core_parameters["fields"] reads the pydantic bit_fields
        # snapshot off data.bit_fields, not the live Field dict -- mirrors
        # RN8's "constraints" flip.
        # specs/system/004-io-model-migration/ RN11
        self.register.add_field("myField", [0, 4], (4, 8))

        fields = self.register.core_parameters["fields"]

        assert fields == self.register.data.bit_fields
        assert len(fields) == 1
        assert fields[0].field.name == "myField"

    def test_yaml_encode_bit_fields_reads_from_base(self, this_context):
        # RN11: to_yaml_data()'s "bitFields" list is built from
        # RegisterData.bit_fields (each FieldEncapsulation.model_dump), not
        # the legacy BitFieldsParameter.to_yaml_data() -- shape stays
        # byte-identical (same "bitFields" key, same {"field": {...}} item
        # shape, resetValue still hex via B7).
        # specs/system/004-io-model-migration/ RN11
        self.register._assign_structured_name(StructuredName("m0.r0"))
        self.register.add_field("myField", [0, 4], (4, 8))

        encoded = self.register.to_yaml_data()

        bit_fields = encoded["register"]["bitFields"]
        assert len(bit_fields) == 1
        field_data = bit_fields[0]["field"]
        assert field_data["name"] == "myField"
        assert field_data["parent"] == "m0.r0"
        assert field_data["resetValue"] == 0

    def test_yaml_encode_bit_fields_omits_parent_for_global_field(
        self, this_context
    ):
        # RN11: legacy Field.__encode_core_parameters omits "parent"
        # entirely for a global field; the read-flip must match.
        # specs/system/004-io-model-migration/ RN11
        self.register.add_field("myGlobalField", [0, 4], (4, 8), is_global=True)

        encoded = self.register.to_yaml_data()

        field_data = encoded["register"]["bitFields"][0]["field"]
        assert "parent" not in field_data

    def test_core_parameters_and_yaml_encode_bitmap_read_from_base(
        self, this_context
    ):
        # RN12: the register's serialized/introspected `bitmap` key is
        # sourced from the pydantic RegisterData.bit_map snapshot (kept
        # fresh by __mirror_bit_map_to_base, RN7/RN10), not the live BitMap
        # object -- mirrors RN8's "constraints" and RN11's
        # "fields"/"bitFields" read-flips. core_parameters gains a "bitmap"
        # key it does not emit today (the KeyError is the RED marker), and
        # to_yaml_data()'s "bitmap" list is rebuilt from each
        # BitMapData.model_dump(mode="json", by_alias=True,
        # exclude_none=True) off data.bit_map instead of
        # self.__bit_map.to_yaml_data() reading the live BitMap.
        # specs/system/004-io-model-migration/ RN12
        self.register.add_field("myField", [0, 4], (4, 8))

        assert (
            self.register.core_parameters["bitmap"]
            == self.register.data.bit_map
        )

        encoded = self.register.to_yaml_data()

        # Literal on-disk shape: plain strings only. This register has no
        # structured_name (no parent module), so destinationId is the
        # canonical_id fallback "None.myField" (RN10).
        assert encoded["register"]["bitmap"] == [
            {
                "destinationId": "None.myField",
                "destination": "[4:8]",
                "source": "[0:4]",
            }
        ]

    def test_yaml_encode_bitmap_reruns_mirror_at_encode_time(
        self, this_context
    ):
        # RN12: RegisterData.bit_map is mirrored at add_field time, but the
        # serialize path must not trust a possibly-stale snapshot -- it re-runs
        # __mirror_bit_map_to_base at encode time (B7.5 pattern), exactly as
        # core_parameters / __encode_core_parameters already do for
        # __mirror_bit_fields_to_base. Staling the snapshot behind the public
        # API's back and confirming encode repairs it isolates the re-run.
        # specs/system/004-io-model-migration/ RN12
        self.register.add_field("myField", [0, 4], (4, 8))
        real_entry_count = len(self.register.data.bit_map)
        assert real_entry_count >= 1

        self.register.data.bit_map.clear()  # stale it

        encoded = self.register.to_yaml_data()

        assert len(encoded["register"]["bitmap"]) == real_entry_count
        assert len(self.register.core_parameters["bitmap"]) == real_entry_count

    def test_bit_map_property_returns_live_bitmap_object(self, this_context):
        # RN12 flips only the serialized/introspected representation; the
        # property must keep returning the live BitMap that other code calls
        # .map_bits() on (live-collaborator rule, RN8). Characterization guard
        # -- passes today, same shape as B8's
        # test_parent_property_returns_live_register_object.
        # specs/system/004-io-model-migration/ RN12
        first = self.register.bit_map
        assert isinstance(first, BitMap)
        assert self.register.bit_map is first

    def test_bit_map_write_through_to_base(self, this_context):
        # RN7: adding a field mirrors the register's live BitMap onto
        # RegisterData.bit_map, for destinations that already have a
        # structured_name.
        # specs/system/004-io-model-migration/ RN7
        self.register._assign_structured_name(StructuredName("m0.r0"))

        self.register.add_field("myField", [0, 4], (4, 8))

        bit_map = self.register.data.bit_map

        assert len(bit_map) == 1
        assert str(bit_map[0].destination_id) == "m0.r0.f0"

    def test_bit_map_falls_back_to_canonical_id_without_structured_name(
        self, this_context
    ):
        # RN10: a bit_map entry whose destination has no structured_name yet
        # (this register has no parent module, so it never gets one) is no
        # longer skipped -- it's mirrored using the destination's
        # canonical_id instead, closing RN7's partial-snapshot gap.
        # specs/system/004-io-model-migration/ RN10
        self.register["name"] = "reg0"

        self.register.add_field("myField", [0, 4], (4, 8))

        bit_map = self.register.data.bit_map

        assert len(bit_map) == 1
        assert bit_map[0].destination_id == "reg0.myField"


class TestBitMapMirroredToRegisterDataOnDecode:
    """RN7 (specs/system/004-io-model-migration/): decoding a register from
    YAML (`Register.from_yaml_data`, `__decode_register`'s `acquire_bit_map`
    calling `__create_field_to_register_mapping`) must mirror the loaded
    bit-range mapping onto the pydantic `RegisterData.bit_map`
    (`register.data.bit_map`), not just the legacy `Register.bit_map`
    (`core/bits/_bitmap.py`'s live `BitMap`, which already worked before
    RN7). Entered directly at the `Register` class boundary -- not via
    `RegisterMap`/`Module` -- because `RegisterInstance` (what
    `Module.add_register` returns) doesn't forward a `.data` accessor; this
    still exercises the real `acquire_fields` ->
    `backfill_field_structured_names` -> `acquire_bit_map` ->
    `__create_field_to_register_mapping` decode sequence a whole-map load
    goes through, just via `Register.from_yaml_data` directly, matching how
    register-level YAML behaviour is tested elsewhere in
    `tests/ci/unit/core/elements/register/`.
    """

    def test_decoded_register_mirrors_bit_map_to_register_data(self):
        source_register = Register(MemoryConfiguration(), SetCollection())
        source_register._assign_structured_name(StructuredName("m0.r0"))

        source_register.add_field("f1", [3, 5], (3, 5))
        source_register.add_field("f2", [7, 7], (7, 7))

        encoded_yaml_data = source_register.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))

        decoded_register = Register.from_yaml_data(
            encoded_yaml_data, MemoryConfiguration(), SetCollection()
        )

        # RN7: the new pydantic-mirrored bit map.
        bit_map = decoded_register.data.bit_map
        assert len(bit_map) == 2

        mirrored_by_destination = {
            str(entry.destination_id): entry for entry in bit_map
        }
        assert set(mirrored_by_destination) == {"m0.r0.f0", "m0.r0.f1"}

        f0_entry = mirrored_by_destination["m0.r0.f0"]
        assert str(f0_entry.source) == "[3:5]"
        assert str(f0_entry.destination) == "[3:5]"

        f1_entry = mirrored_by_destination["m0.r0.f1"]
        assert str(f1_entry.source) == "[7:7]"
        assert str(f1_entry.destination) == "[7:7]"

        # The pre-existing legacy path still works too, so this test
        # demonstrates the old and new (RN7) mirrored data are consistent
        # after a real YAML decode, guarding against the mirror silently
        # drifting from the legacy source of truth.
        assert len(decoded_register.bit_map.destinations) == 2
        decoded_field_names = {
            field["name"] for field in decoded_register.bit_map.destinations
        }
        assert decoded_field_names == {"f1", "f2"}


class TestNextFieldIndexMirroredToRegisterData:
    """RN13 (specs/system/004-io-model-migration/): the register's real
    local-field-index counter `self.__next_field_index` -- bumped by
    `StructuredName.next_field` in `add_field`/`create_new_field` and, on
    decode, by `backfill_field_structured_names` /
    `acquire_next_field_index` -- must be mirrored (write-through) onto the
    pydantic `RegisterData.next_field_index` (`register.data.next_field_index`,
    alias `nextFieldIndex`, default 0), which is never updated today. RM6
    later switches encode to `model_dump`; this slice keeps the value correct
    ahead of that.
    """

    def test_add_field_mirrors_counter_to_register_data(self):
        # specs/system/004-io-model-migration/ RN13
        register = Register(MemoryConfiguration(), SetCollection())
        register._assign_structured_name(StructuredName("m0.r0"))

        register.add_field("myField", [0, 4], (4, 8))

        assert register.data.next_field_index == 1

        register.add_field("otherField", [8, 12], (8, 12))

        assert register.data.next_field_index == 2

    def test_decoded_register_mirrors_counter_to_register_data(self):
        # specs/system/004-io-model-migration/ RN13
        source_register = Register(MemoryConfiguration(), SetCollection())
        source_register._assign_structured_name(StructuredName("m0.r0"))

        source_register.add_field("f1", [3, 5], (3, 5))
        source_register.add_field("f2", [7, 7], (7, 7))

        encoded_yaml_data = source_register.to_yaml_data()

        decoded_register = Register.from_yaml_data(
            encoded_yaml_data, MemoryConfiguration(), SetCollection()
        )

        assert decoded_register.data.next_field_index == 2


class TestRegisterUserDefinedMirror:
    """specs/system/004-io-model-migration/ slice UD2.

    After a user-defined parameter is set, ``register.data.user_defined``
    must reflect the live legacy ``__user_data`` (key -> Parameter.value).
    Mirrors UD1's ``TestFieldUserDefinedMirror``
    (tests/ci/unit/core/elements/field/test_field_data.py). Unlike Field,
    RegisterData is constructed once in Register.__init__ and never rebuilt,
    so there is no "survives rebuild" case to pin here.
    """

    def test_set_item_mirrors_onto_data(self):
        under_test = Register(MemoryConfiguration(), SetCollection())

        under_test["myKey"] = "v"

        assert under_test.data.user_defined == {"myKey": "v"}

    def test_from_yaml_data_mirrors_onto_data(self):
        under_test = Register.from_yaml_data(
            {
                "register": {
                    "name": "r",
                    "constraints": {},
                    "bitFields": [],
                    "bitmap": [],
                    "myKey": "v",
                }
            },
            MemoryConfiguration(),
            SetCollection(),
        )

        assert under_test.data.user_defined == {"myKey": "v"}


class TestRegisterFromData:
    """specs/system/004-io-model-migration/ slice RM5.3 (RED).

    `Register.from_data` builds a `Register` directly from an
    already-validated `RegisterData` instance (attribute reads), replacing
    the legacy dict+parse-helpers `__decode_register` path used by
    `from_yaml_data`. Mirrors `TestFieldFromData`'s style (tests/ci/unit/
    core/elements/field/test_field_data.py), pinning `from_data`'s own
    direct behavior rather than going through YAML dicts.
    """

    def test_basic_scalar_wiring(self):
        model = RegisterData(
            name="r0",
            structured_name=None,
            constraints=ConstraintCollection(),
            bit_fields=[],
            bit_map=[],
            description="a desc",
            summary="a summary",
            mode=Modes.RO,
            is_public=False,
            next_field_index=0,
        )

        register = Register.from_data(
            model, MemoryConfiguration(), SetCollection()
        )

        assert register["name"] == "r0"
        assert register["description"] == "a desc"
        assert register["summary"] == "a summary"
        assert register["mode"] == "ro"
        assert register["public"] is False

    def test_structured_name_consumed_not_recomputed(self):
        # No `parent` module is passed to `from_data`, so a backfill-derived
        # structured_name is impossible -- the only way `register.
        # structured_name` can end up "m0.r0" is by `from_data` directly
        # assigning whatever the model already carries.
        model = RegisterData(
            name="r0",
            structured_name=str(StructuredName("m0.r0")),
            constraints=ConstraintCollection(),
            bit_fields=[],
            bit_map=[],
        )

        register = Register.from_data(
            model, MemoryConfiguration(), SetCollection()
        )

        assert register.structured_name == StructuredName("m0.r0")

    def test_next_field_index_consumed_not_recomputed(self):
        # Empty bit_fields would naively count to 0 if next_field_index were
        # recomputed instead of read directly off the model.
        model = RegisterData(
            name="r0",
            constraints=ConstraintCollection(),
            bit_fields=[],
            bit_map=[],
            next_field_index=7,
        )

        register = Register.from_data(
            model, MemoryConfiguration(), SetCollection()
        )

        assert register.data.next_field_index == 7

    def test_constraints_present(self):
        model = RegisterData(
            name="r0",
            constraints=ConstraintCollection(fixed_address=0x10),
            bit_fields=[],
            bit_map=[],
        )

        register = Register.from_data(
            model, MemoryConfiguration(), SetCollection()
        )

        assert register["constraints"]["fixedAddress"] == 0x10

    def test_constraints_absent_empty_table(self):
        model = RegisterData(
            name="r0",
            constraints=ConstraintCollection(),
            bit_fields=[],
            bit_map=[],
        )

        register = Register.from_data(
            model, MemoryConfiguration(), SetCollection()
        )

        assert len(register["constraints"]) == 0

    def test_fields_wired_via_field_from_data(self):
        model = RegisterData(
            name="r0",
            constraints=ConstraintCollection(),
            bit_fields=[
                FieldEncapsulation(
                    field=FieldData(
                        name="myGlobalField",
                        parent=None,
                        reset_value=0,
                        size=4,
                        structured_name=None,
                    )
                )
            ],
            bit_map=[],
        )
        set_collection = SetCollection()

        register = Register.from_data(
            model, MemoryConfiguration(), set_collection
        )

        assert "myGlobalField" in register["fields"]
        assert register["fields"]["myGlobalField"]["size"] == 4
        assert any(
            f.canonical_id == "myGlobalField" for f in set_collection.field_set
        )

    def test_bit_map_wired_via_typed_bit_map_data(self):
        model = RegisterData(
            name="r0",
            constraints=ConstraintCollection(),
            bit_fields=[
                FieldEncapsulation(
                    field=FieldData(
                        name="myGlobalField",
                        parent=None,
                        reset_value=0,
                        size=4,
                        structured_name=None,
                    )
                )
            ],
            bit_map=[
                # BitMapData.create's `destination`/`source` params are
                # type-hinted as BitRangeData, but the model field's
                # pydantic core schema (BitRangeData.
                # __get_pydantic_core_schema__) validates from a raw
                # "[start:end]" string and constructs the BitRangeData
                # itself -- passing an already-built BitRangeData instance
                # fails validation (confirmed empirically). Match the
                # project's own usage (_register.py's
                # __mirror_bit_map_to_base passes
                # `destination_interval.to_yaml_data()["range"]`, a str).
                BitMapData.create(
                    target="myGlobalField",
                    destination="[0:3]",
                    source="[0:3]",
                )
            ],
        )
        set_collection = SetCollection()

        register = Register.from_data(
            model, MemoryConfiguration(), set_collection
        )

        assert (
            register["fields"]["myGlobalField"] in register.bit_map.destinations
        )

    def test_user_defined_parameters_mirrored(self):
        model = RegisterData(
            name="r0",
            constraints=ConstraintCollection(),
            bit_fields=[],
            bit_map=[],
            user_defined={"my-parameter": "some value"},
        )

        register = Register.from_data(
            model, MemoryConfiguration(), SetCollection()
        )

        assert register["my-parameter"] == "some value"
        assert register.user_parameters == {"my-parameter": "some value"}


class TestRegisterYamlDataPreservesLegacyStrictnessAndNullTolerance:
    """Regression locks for two CURRENT `Register.from_yaml_data` behaviors
    that the upcoming RM5.3 rewrite (dict -> `RegisterData.model_validate`
    -> `Register.from_data`) must not silently drop, even though
    `RegisterData.name` is `Optional[str] = None` and would otherwise make
    a missing "name" key validate cleanly. These already PASS against the
    current, unmodified `__decode_register` path -- they exist purely to
    catch a future regression.
    """

    def test_missing_name_key_raises_parse_error(self):
        yaml_data = {
            "register": {
                "constraints": {},
                "bitFields": [],
                "bitmap": [],
            }
        }

        with pytest.raises(
            ParseError, match="Parameter is not in yaml data, 'name'"
        ):
            Register.from_yaml_data(
                yaml_data, MemoryConfiguration(), SetCollection()
            )

    @pytest.mark.parametrize(
        "key,null_value,expected_default",
        [
            ("description", None, ""),
            ("summary", None, ""),
            ("mode", None, "rw"),
            ("public", None, True),
        ],
    )
    def test_explicit_null_falls_back_to_default(
        self, key, null_value, expected_default
    ):
        yaml_data = {
            "register": {
                "name": "r0",
                "constraints": {},
                "bitFields": [],
                "bitmap": [],
                key: null_value,
            }
        }

        decoded = Register.from_yaml_data(
            yaml_data, MemoryConfiguration(), SetCollection()
        )

        assert decoded[key] == expected_default
