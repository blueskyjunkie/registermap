"""
Test that Module delegates its core parameters to the io_model ModuleData
model, observable through the public `data` property.
"""
#
# Copyright 2026 Russell Smiley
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

from registermap.core.elements.module import Module
from registermap.core.io_model import (
    ConstraintCollection,
    ModuleData,
    StructuredName,
)
from registermap.core.io_model._register import (
    RegisterData,
    RegisterEncapsulation,
)
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection
from registermap.exceptions import ConfigurationError

log = logging.getLogger(__name__)


class TestModuleDelegatesToModuleData:
    @pytest.fixture()
    def this_context(self):
        self.module = Module(MemoryConfiguration(), SetCollection())

    def test_constructs_private_module_data_model(self, this_context):
        # MN1: the public `data` property exposes the pydantic model so the
        # delegation is observable without private access.
        # specs/system/004-io-model-migration/ MN1
        data = self.module.data

        assert isinstance(data, ModuleData)
        assert data.description == ""
        assert data.summary == ""
        assert data.name is None
        assert data.structured_name is None
        assert data.instances == 1

    def test_description_writes_through_to_base(self, this_context):
        # specs/system/004-io-model-migration/ MN1
        self.module["description"] = "hi"

        assert self.module.data.description == "hi"

    def test_summary_writes_through_to_base(self, this_context):
        # specs/system/004-io-model-migration/ MN1
        self.module["summary"] = "hi"

        assert self.module.data.summary == "hi"

    def test_name_writes_through_to_base(self, this_context):
        # specs/system/004-io-model-migration/ MN2
        self.module["name"] = "m"

        assert self.module.data.name == "m"

    def test_assigns_structured_name_to_base(self, this_context):
        # structured_name is assigned once by the owning container via
        # _assign_structured_name, the cross-class owner contract. The public
        # `data` / `structured_name` surfaces observe what the caller
        # assigned.
        # specs/system/004-io-model-migration/ MN1
        self.module._assign_structured_name(StructuredName("m0"))

        assert self.module.data.structured_name == StructuredName("m0")
        assert self.module.structured_name == StructuredName("m0")

    def test_instances_writes_through_to_base(self, this_context):
        # specs/system/004-io-model-migration/ MN3
        self.module["instances"] = 4

        assert self.module.data.instances == 4

    @pytest.mark.parametrize("key", ["description", "summary", "name"])
    def test_non_str_scalar_setitem_raises(self, this_context, key):
        # specs/system/004-io-model-migration/ MN4: description/summary/name
        # now read from __base unconditionally, so a non-str value can no
        # longer be tolerated on the legacy path (it would silently normalize
        # to the base default on read). Reject it with a type error at the
        # boundary instead -- Field B3 precedent. Supersedes MN1's
        # test_non_str_description_left_unmirrored.
        with pytest.raises(ConfigurationError, match="must be a string"):
            self.module[key] = 42

    @pytest.mark.parametrize("key", ["description", "summary", "name"])
    def test_scalar_read_flips_to_base(self, this_context, key):
        # specs/system/004-io-model-migration/ MN4: __getitem__ reads the
        # scalar from the pydantic model.
        self.module[key] = "value-{0}".format(key)

        # Mutating __base directly is not the supported path, but it is the
        # cleanest way to prove the read comes from __base and not the legacy
        # Parameter.
        setattr(self.module.data, key, "changed")

        assert self.module[key] == "changed"

    def test_canonical_id_reads_name_from_base(self, this_context):
        # specs/system/004-io-model-migration/ MN4
        self.module["name"] = "m"
        setattr(self.module.data, "name", "changed")

        assert self.module.canonical_id == "changed"

    def test_instances_read_flips_to_base(self, this_context):
        # specs/system/004-io-model-migration/ MN4
        self.module["instances"] = 4
        self.module.data.instances = 7

        assert self.module["instances"] == 7

    def test_bool_instances_left_unmirrored(self, this_context):
        # specs/system/004-io-model-migration/ MN3: the __setitem__ mirror is
        # int-guarded AND bool-guarded (isinstance(True, int) is True, and
        # ModuleData has no validate_assignment) -- a bool must not land on the
        # pydantic model, while the legacy Parameter path still holds it.
        self.module["instances"] = True

        # `True == 1`, so an equality check would pass even if the bool leaked
        # through -- assert on the type to actually pin the bool exclusion.
        assert self.module.data.instances == 1
        assert type(self.module.data.instances) is int
        assert not isinstance(self.module.data.instances, bool)
        # MN4: a bool was never mirrored, so the read-flip falls back to the
        # legacy Parameter path for it rather than returning __base's default.
        assert self.module["instances"] is True

    def test_constraints_write_through_to_base(self, this_context):
        # MN5: mutating a module's live constraint table mirrors onto the
        # pydantic model's ConstraintCollection (a ConstraintTable notifier
        # fires the mirror; the table bypasses Module.__setitem__), matching
        # RN5's Register precedent.
        # specs/system/004-io-model-migration/ MN5
        self.module["constraints"]["fixedAddress"] = 0x100

        assert self.module.data.constraints.fixed_address == 0x100

    def test_constraint_removal_mirrors_to_base(self, this_context):
        # MN5: deleting a constraint also re-mirrors the collection.
        # specs/system/004-io-model-migration/ MN5
        self.module["constraints"]["fixedAddress"] = 0x100
        del self.module["constraints"]["fixedAddress"]

        assert self.module.data.constraints.fixed_address is None

    def test_add_register_mirrors_to_base(self, this_context):
        # MN7: adding a register mirrors it onto ModuleData.registers as a
        # RegisterEncapsulation wrapping that register's own live
        # RegisterData (RegisterInstance.data), matching RN1's per-register
        # precedent one level up the hierarchy.
        # specs/system/004-io-model-migration/ MN7
        register = self.module.add_register("r0")

        assert len(self.module.data.registers) == 1
        assert isinstance(self.module.data.registers[0], RegisterEncapsulation)
        assert self.module.data.registers[0].register.name == "r0"
        assert self.module.data.registers[0].register is register.data


class TestNextRegisterIndexMirroredToModuleData:
    """MN9 (specs/system/004-io-model-migration/): the module's real
    local-register-index counter `self.__next_register_index` -- bumped by
    `StructuredName.next_register` in `add_register` /
    `_next_register_structured_name` and, on decode, by
    `acquire_next_register_index` -- must be mirrored (write-through) onto
    the pydantic `ModuleData.next_register_index`
    (`module.data.next_register_index`, alias `nextRegisterIndex`, default
    0), which is never updated today. Mirrors RN13's Register precedent one
    level up the hierarchy. A Module only mints register structured names
    (and advances the counter) once it has a structured_name of its own, so
    the source module is given one via `_assign_structured_name` first.
    """

    def test_add_register_mirrors_counter_to_module_data(self):
        # specs/system/004-io-model-migration/ MN9
        module = Module(MemoryConfiguration(), SetCollection())
        module._assign_structured_name(StructuredName("m0"))

        module.add_register("r0")

        assert module.data.next_register_index == 1

        module.add_register("r1")

        assert module.data.next_register_index == 2


class TestModuleUserDefinedMirror:
    """specs/system/004-io-model-migration/ slice UD3.

    After a user-defined parameter is set, ``module.data.user_defined``
    must reflect the live legacy ``__user_data`` (key -> Parameter.value).
    Mirrors UD2's ``TestRegisterUserDefinedMirror``
    (tests/ci/unit/core/elements/register/test_register_data.py), one level
    up. Like Register, unlike Field, ModuleData is constructed exactly once
    in Module.__init__ and never rebuilt elsewhere, so there is no "survives
    rebuild" case to pin here.
    """

    def test_set_item_mirrors_onto_data(self):
        under_test = Module(MemoryConfiguration(), SetCollection())

        under_test["myKey"] = "v"

        assert under_test.data.user_defined == {"myKey": "v"}


class TestModuleFromData:
    """specs/system/004-io-model-migration/ next slice (RED).

    `Module.from_data` builds a `Module` directly from an
    already-validated `ModuleData`, mirroring `Register.from_data`'s
    pattern one level up (test_register_data.py's `TestRegisterFromData`):
    constraints via `ConstraintsParameter.from_data`/`ConstraintTable.
    from_data`, registers via the new `RegisterInstance.from_data` per
    entry in `model.registers`, `structured_name`/`next_register_index`
    consumed directly from the model.
    """

    def test_basic_scalar_wiring(self):
        model = ModuleData(
            description="a desc",
            summary="a summary",
            name="m0",
            constraints=ConstraintCollection(),
            registers=[],
        )

        module = Module.from_data(model, MemoryConfiguration(), SetCollection())

        assert module["description"] == "a desc"
        assert module["summary"] == "a summary"
        assert module["name"] == "m0"

    def test_none_name_does_not_raise(self):
        model = ModuleData(
            name=None,
            constraints=ConstraintCollection(),
            registers=[],
        )

        module = Module.from_data(model, MemoryConfiguration(), SetCollection())

        assert module["name"] is None

    def test_structured_name_consumed_not_recomputed(self):
        # No backfill call is possible via from_data directly (that only
        # happens through RegisterMap/set_collection wiring), so the only
        # way module.structured_name can end up "m0" is by from_data
        # directly assigning whatever the model already carries.
        set_collection = SetCollection()
        counter_before = set_collection.next_module_global_field_index
        model = ModuleData(
            name="m0",
            structured_name=str(StructuredName("m0")),
            constraints=ConstraintCollection(),
            registers=[],
        )

        module = Module.from_data(model, MemoryConfiguration(), set_collection)

        assert module.structured_name == StructuredName("m0")
        assert set_collection.next_module_global_field_index == counter_before

    def test_next_register_index_consumed_not_recomputed(self):
        # Empty registers would naively derive 0 if next_register_index were
        # recomputed instead of read directly off the model.
        model = ModuleData(
            name="m0",
            constraints=ConstraintCollection(),
            registers=[],
            next_register_index=7,
        )

        module = Module.from_data(model, MemoryConfiguration(), SetCollection())

        assert module.data.next_register_index == 7

    def test_constraints_present(self):
        model = ModuleData(
            name="m0",
            constraints=ConstraintCollection(fixed_address=0x10),
            registers=[],
        )

        module = Module.from_data(model, MemoryConfiguration(), SetCollection())

        assert module["constraints"]["fixedAddress"] == 0x10

    def test_constraints_absent_empty_table(self):
        model = ModuleData(
            name="m0",
            constraints=ConstraintCollection(),
            registers=[],
        )

        module = Module.from_data(model, MemoryConfiguration(), SetCollection())

        assert len(module["constraints"]) == 0

    def test_registers_wired_via_register_instance_from_data(self):
        model = ModuleData(
            name="m0",
            constraints=ConstraintCollection(),
            registers=[
                RegisterEncapsulation(
                    register=RegisterData(
                        name="r0",
                        constraints=ConstraintCollection(),
                        bit_fields=[],
                        bit_map=[],
                    )
                )
            ],
        )
        set_collection = SetCollection()

        module = Module.from_data(model, MemoryConfiguration(), set_collection)

        assert "r0" in module["registers"]
        wired_register = module["registers"]["r0"]
        assert wired_register.canonical_id == "m0.r0"
        assert wired_register["name"] == "r0"
        assert any(
            r.canonical_id == "m0.r0" for r in set_collection.register_set
        )

    def test_multiple_registers_preserve_order(self):
        model = ModuleData(
            name="m0",
            constraints=ConstraintCollection(),
            registers=[
                RegisterEncapsulation(
                    register=RegisterData(
                        name="r0",
                        constraints=ConstraintCollection(),
                        bit_fields=[],
                        bit_map=[],
                    )
                ),
                RegisterEncapsulation(
                    register=RegisterData(
                        name="r1",
                        constraints=ConstraintCollection(),
                        bit_fields=[],
                        bit_map=[],
                    )
                ),
            ],
        )

        module = Module.from_data(model, MemoryConfiguration(), SetCollection())

        assert list(module["registers"].keys()) == ["r0", "r1"]

    def test_user_defined_parameters_mirrored(self):
        model = ModuleData(
            name="m0",
            constraints=ConstraintCollection(),
            registers=[],
            user_defined={"myKey": "v"},
        )

        module = Module.from_data(model, MemoryConfiguration(), SetCollection())

        assert module["myKey"] == "v"
        assert module.data.user_defined == {"myKey": "v"}

    def test_instances_with_fixed_size_constraint_does_not_raise(self):
        # MN11 regression: naively doing `module["instances"] = model.
        # instances` goes through Module.__setitem__, which unconditionally
        # calls notify_observers() on the already-constructed "instances"
        # Parameter -- wired to Module's own size-change observer since
        # __init__. Firing that BEFORE the module is chained to a
        # previous_element (base_address/start_address still None, exactly
        # the state from_data builds a module in) with a
        # fixedSizeMemoryUnits constraint present crashes inside
        # review_size_change's apply_size_constraints (FixedSizeMemoryUnits.
        # validate asserts its input is an int, gets None).
        model = ModuleData(
            name="m0",
            constraints=ConstraintCollection(fixed_size=4),
            registers=[
                RegisterEncapsulation(
                    register=RegisterData(
                        name="r0",
                        constraints=ConstraintCollection(),
                        bit_fields=[],
                        bit_map=[],
                    )
                )
            ],
            instances=2,
        )

        module = Module.from_data(model, MemoryConfiguration(), SetCollection())

        assert module.data.instances == 2
        assert module["instances"] == 2

    def test_instances_defaults_without_size_constraint(self):
        model = ModuleData(
            name="m0",
            constraints=ConstraintCollection(),
            registers=[],
        )

        module = Module.from_data(model, MemoryConfiguration(), SetCollection())

        assert module["instances"] == 1
