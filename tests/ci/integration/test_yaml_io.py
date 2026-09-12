#  Copyright (c) 2017 Russell Smiley
#
#  This file is part of registermap.
#
#  You should have received a copy of the GNU General Public License
#  along with registermap.  If not, see <http://www.gnu.org/licenses/>.

import copy
import logging

import pydantic
import pytest
import yaml

from registermap.core._registermap import ParseError, RegisterMap, load, save
from registermap.core.elements.field import Field
from registermap.core.elements.module import Module
from registermap.core.elements.register import Register
from registermap.core.io_model import FieldData
from registermap.core.io_model import RegisterMap as IoModelRegisterMap
from registermap.core.memory import MemoryConfiguration
from registermap.core.set import SetCollection

log = logging.getLogger(__name__)


_STRUCTURED_NAME_KEYS = frozenset(
    {
        "structuredName",
        "nextRegisterIndex",
        "nextFieldIndex",
        "nextModuleGlobalFieldIndex",
    }
)


def strip_structured_name_keys(data):
    """Recursively strip all `_STRUCTURED_NAME_KEYS` from a nested dict/list
    structure, simulating a genuine pre-006 YAML file (one predating
    `structured_name`/counter persistence entirely) without hand-writing the
    whole legacy YAML schema by hand.
    """
    if isinstance(data, dict):
        return {
            key: strip_structured_name_keys(value)
            for key, value in data.items()
            if key not in _STRUCTURED_NAME_KEYS
        }
    elif isinstance(data, list):
        return [strip_structured_name_keys(item) for item in data]
    else:
        return data


def assert_no_structured_name_keys(data):
    """Recursively assert none of `_STRUCTURED_NAME_KEYS` appear anywhere in
    a nested dict/list structure.
    """
    if isinstance(data, dict):
        for key, value in data.items():
            assert key not in _STRUCTURED_NAME_KEYS
            assert_no_structured_name_keys(value)
    elif isinstance(data, list):
        for item in data:
            assert_no_structured_name_keys(item)


class TestYamlLoadSave:
    def test_encode_decode(self):
        m = RegisterMap()

        m.memory.address_bits = 48
        m.memory.base_address = 0x1000
        m.memory.memory_unit_bits = 16
        m.memory.page_size_memory_units = 128
        m["description"] = "some description"
        m["summary"] = "a summary"
        self._create_sample_module(m, "m1")

        encoded_yaml_data = m.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))
        decoded_map = RegisterMap.from_yaml_data(encoded_yaml_data)

        assert decoded_map.memory.address_bits == m.memory.address_bits
        assert decoded_map.memory.base_address == m.memory.base_address
        assert decoded_map.memory.memory_unit_bits == m.memory.memory_unit_bits
        assert (
            decoded_map.memory.page_size_memory_units
            == m.memory.page_size_memory_units
        )
        assert decoded_map["description"] == m["description"]
        assert decoded_map["summary"] == m["summary"]

        assert len(decoded_map["modules"]) == len(m["modules"])
        assert decoded_map["modules"]["m1"]["name"] == "m1"

    def _create_sample_module(self, this_map, module_name):
        sample_module = this_map.add_module(module_name)

        register_name = "r1"
        sample_module.add_register(register_name)

        sample_module["registers"][register_name]["constraints"][
            "fixedAddress"
        ] = 0x1010
        sample_module["registers"][register_name]["description"] = (
            "some description"
        )
        sample_module["registers"][register_name]["mode"] = "ro"
        sample_module["registers"][register_name]["public"] = False
        sample_module["registers"][register_name]["summary"] = "a summary"

        sample_module["registers"][register_name].add_field(
            "f1", [3, 5], (3, 5)
        )
        sample_module["registers"][register_name].add_field(
            "f2", [7, 7], (7, 7)
        )

    def test_from_bad_yaml_data_raises(self):
        yaml_data = {"mode": "ro"}

        with pytest.raises(
            ParseError, match="^RegisterMap is not defined in yaml data"
        ):
            RegisterMap.from_yaml_data(yaml_data, optional=False)

    def test_optional_yaml_data(self):
        yaml_data = {"mode": "ro"}

        m = RegisterMap.from_yaml_data(yaml_data, optional=True)

        assert m.memory.address_bits is None
        assert m.memory.base_address == 0
        assert m.memory.memory_unit_bits == 8
        assert m.memory.page_size_memory_units is None
        assert len(m["modules"]) == 0

    def test_synchronization(self):
        this_map = RegisterMap()

        this_map.memory.address_bits = 48
        this_map.memory.base_address = 0
        this_map.memory.memory_unit_bits = 8
        this_map.memory.page_size_memory_units = None

        m1 = this_map.add_module("m1")
        r1 = m1.add_register("r1")
        m2 = this_map.add_module("m2")
        r2 = m2.add_register("r2")
        r2.add_field("f2", [3, 10], (3, 10))
        r2["constraints"]["fixedAddress"] = 0x15

        encoded_yaml_data = this_map.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))
        decoded_map = RegisterMap.from_yaml_data(encoded_yaml_data)

        # Changing the base address for each map must mean that elements end up
        # with the same addresses.
        this_map.memory.base_address = 0x10
        decoded_map.memory.base_address = 0x10

        # Existing registers and modules must reflect the base address change.
        assert decoded_map["modules"]["m1"].base_address == m1.base_address
        assert (
            decoded_map["modules"]["m1"]["registers"]["r1"].start_address
            == r1.start_address
        )
        assert decoded_map["modules"]["m2"].base_address == m2.base_address
        assert (
            decoded_map["modules"]["m2"]["registers"]["r2"].start_address
            == r2.start_address
        )


class TestStructuredNameCutoverTokens:
    """Tasks 18-19 (FR-7): `field.parent` and bitmap `destinationId` are
    populated from `structured_name`, not name/`canonical_id`, once the
    referenced element has one. Confirms the raw YAML actually carries
    structured_name tokens (not names) and that reloading resolves every
    reference correctly -- bit-map destinations and a local field's
    `parent` -- through the real public API end to end.
    """

    def test_parent_and_destination_id_are_structured_name_tokens(self):
        this_map = RegisterMap()
        module1 = this_map.add_module("myModule")
        register1 = module1.add_register("myRegister")
        register1.add_field("myLocalField", [3, 0])
        register1.add_field("myGlobalField", [7, 4], is_global=True)

        encoded_yaml_data = this_map.to_yaml_data()
        log.debug("Encoded yaml data: " + repr(encoded_yaml_data))

        register_yaml = encoded_yaml_data["registermap"]["modules"][0][
            "module"
        ]["registers"][0]["register"]
        local_field_yaml = register_yaml["bitFields"][0]["field"]
        bitmap_yaml = register_yaml["bitmap"]

        # field.parent is the parent register's structured_name token, not
        # its name.
        assert local_field_yaml["parent"] == "m0.r0"
        assert local_field_yaml["parent"] != "myModule.myRegister"

        # bitmap destinationId values are structured_name tokens too, not
        # canonical_id names -- the local field's ("m0.r0.f0") and the
        # global field's ("m1", drawn from the shared module/global-field
        # counter, not register-scoped).
        destination_ids = {entry["destinationId"] for entry in bitmap_yaml}
        assert destination_ids == {"m0.r0.f0", "m1"}
        assert "myModule.myRegister.myLocalField" not in destination_ids
        assert "myGlobalField" not in destination_ids

        decoded_map = RegisterMap.from_yaml_data(encoded_yaml_data)
        decoded_register = decoded_map["modules"]["myModule"]["registers"][
            "myRegister"
        ]
        decoded_local_field = decoded_register["fields"]["myLocalField"]
        decoded_global_field = decoded_register["fields"]["myGlobalField"]

        # References resolve correctly after reload: the local field's
        # parent is the reloaded register (Field.parent holds the
        # underlying Register, not the RegisterInstance wrapper, hence
        # structured_name equality rather than object identity), and both
        # fields are resolved as bit-map destinations.
        assert (
            decoded_local_field.parent.structured_name
            == decoded_register.structured_name
        )
        assert decoded_local_field in decoded_register.bit_map.destinations
        assert decoded_global_field in decoded_register.bit_map.destinations


class TestStructuredNameBackfillOnLoad:
    """Task 15: a genuine pre-006 YAML file/dict -- one with NONE of the
    `structuredName`/counter keys anywhere in it -- must still load
    successfully, with every module/register/field receiving a freshly
    assigned, non-colliding `structured_name` as if it had just been created
    through the normal public API (the "backfill" case), and every counter
    left in a state consistent with what was just backfilled.
    """

    def test_backfill_assigns_structured_names_and_leaves_counters_consistent(
        self,
    ):
        this_map = RegisterMap()
        module1 = this_map.add_module("myModule")
        register1 = module1.add_register("myRegister")
        register1.add_field("myLocalField", [3, 0])
        register1.add_field("myGlobalField", [7, 4], is_global=True)

        encoded_yaml_data = this_map.to_yaml_data()
        legacy_yaml_data = strip_structured_name_keys(encoded_yaml_data)
        log.debug("Legacy (stripped) yaml data: " + repr(legacy_yaml_data))

        # Sanity-check the fixture is genuinely pre-006 shaped: none of the
        # structured_name/counter keys appear anywhere in the nested
        # structure, proving this test exercises the backfill path and not
        # the present-value path.
        assert_no_structured_name_keys(legacy_yaml_data)

        decoded_map = RegisterMap.from_yaml_data(legacy_yaml_data)

        decoded_module = decoded_map["modules"]["myModule"]
        decoded_register = decoded_module["registers"]["myRegister"]
        decoded_local_field = decoded_register["fields"]["myLocalField"]
        decoded_global_field = decoded_register["fields"]["myGlobalField"]

        assert decoded_module.structured_name is not None
        assert str(decoded_module.structured_name) == "m0"
        assert decoded_register.structured_name is not None
        assert str(decoded_register.structured_name) == "m0.r0"
        assert decoded_local_field.structured_name is not None
        assert str(decoded_local_field.structured_name) == "m0.r0.f0"
        assert decoded_global_field.structured_name is not None
        assert str(decoded_global_field.structured_name) == "m1"

        # Counters were left consistent with what was just backfilled, not
        # just individually correct-looking: further elements added after
        # backfill must not collide with anything above.
        another_module = decoded_map.add_module("anotherModule")
        assert str(another_module.structured_name) == "m2"

        another_register = decoded_module.add_register("anotherRegister")
        assert str(another_register.structured_name) == "m0.r1"

        another_local_field = another_register.add_field(
            "anotherLocalField", [1, 0]
        )
        assert str(another_local_field.structured_name) == "m0.r1.f0"

        another_global_field = another_register.add_field(
            "anotherGlobalField", [2, 2], is_global=True
        )
        assert str(another_global_field.structured_name) == "m3"


_PRE_006_YAML_FIXTURE = """
registermap:
  description: ''
  memory_space:
    addressBits: null
    baseAddress: 0
    memoryUnitBits: 8
    pageSizeMemoryUnits: null
  modules:
  - module:
      _address: 0
      _spanMemoryUnits: 1
      constraints: {}
      description: ''
      instances: 1
      name: myModule
      registers:
      - register:
          _address: 0
          _size_memory_units: 1
          bitFields:
          - field:
              description: ''
              name: myLocalField
              parent: myModule.myRegister
              resetValue: 0x0
              size: 4
              summary: ''
          - field:
              description: ''
              name: myGlobalField
              resetValue: 0x0
              size: 4
              summary: ''
          bitmap:
          - destination: '[0:3]'
            destinationId: myModule.myRegister.myLocalField
            source: '[0:3]'
          - destination: '[0:3]'
            destinationId: myGlobalField
            source: '[4:7]'
          constraints: {}
          description: ''
          global: false
          mode: rw
          name: myRegister
          public: true
          summary: ''
      summary: ''
  summary: ''
"""


class TestStructuredNameBackwardCompatibleFixture:
    """Task 16: a genuine hand-written pre-`006` YAML *file* -- text an actual
    user's on-disk register map could have looked like before this spec, with
    `parent`/`destinationId` still holding `canonical_id` values (the
    pre-`018`/`019` shape) and none of the `structuredName`/counter keys
    anywhere -- loads via `registermap.load` (not `RegisterMap.from_yaml_data`
    on an in-memory dict, task 15's own test), backfills every element's
    `structured_name`, and survives a save/reload/extend round trip with no
    collisions. Mirrors `005` task 12's hand-written legacy-YAML-text fixture
    (`tests/ci/unit/core/io_model/test_registermap.py`), one layer up through
    the legacy loader.
    """

    def test_hand_written_pre_006_fixture_loads_and_backfills(self, tmp_path):
        fixture_path = tmp_path / "pre_006.yml"
        fixture_path.write_text(_PRE_006_YAML_FIXTURE)

        loaded_map = load(str(fixture_path))

        loaded_module = loaded_map["modules"]["myModule"]
        loaded_register = loaded_module["registers"]["myRegister"]
        loaded_local_field = loaded_register["fields"]["myLocalField"]
        loaded_global_field = loaded_register["fields"]["myGlobalField"]

        assert str(loaded_module.structured_name) == "m0"
        assert str(loaded_register.structured_name) == "m0.r0"
        assert str(loaded_local_field.structured_name) == "m0.r0.f0"
        assert str(loaded_global_field.structured_name) == "m1"

        resaved_path = tmp_path / "resaved.yml"
        save(str(resaved_path), loaded_map)

        reloaded_map = load(str(resaved_path))
        reloaded_module = reloaded_map["modules"]["myModule"]

        # Counters survived the save/reload round trip, not just the
        # in-memory backfill: further elements added after reloading must
        # not collide with anything backfilled from the original fixture.
        another_module = reloaded_map.add_module("anotherModule")
        assert str(another_module.structured_name) == "m2"

        another_register = reloaded_module.add_register("anotherRegister")
        assert str(another_register.structured_name) == "m0.r1"

        another_local_field = another_register.add_field(
            "anotherLocalField", [1, 0]
        )
        assert str(another_local_field.structured_name) == "m0.r1.f0"

        another_global_field = another_register.add_field(
            "anotherGlobalField", [2, 2], is_global=True
        )
        assert str(another_global_field.structured_name) == "m3"


class TestIoModelRegisterMapLoadCamelCaseOnDisk:
    """Slice RM0 (specs/system/004-io-model-migration/, tasks.md 22.1):
    `io_model.RegisterMap.load(data)` hand-walks the raw dict looking for
    snake_case keys (`bit_fields`, `next_register_index`, `next_field_index`,
    `next_module_global_field_index`, `structured_name`), but the real legacy
    on-disk encoder emits camelCase (`bitFields`, `nextRegisterIndex`,
    `nextFieldIndex`, `nextModuleGlobalFieldIndex`, `structuredName`). So the
    per-field backfill loop -- keyed on `register_dict.get("bit_fields", [])`
    -- is a silent no-op on a genuine on-disk document, and the
    module/global-field counter never sees the fields it should have
    consumed. RM0 reworks `load()` to operate on alias-normalized keys.

    Test 1 (`test_pre_006_camelcase_fixture_backfills_fields_and_counters`)
    is the RED regression test for RM0: it fails against current code at
    `assert 'None' == 'm0.r0.f0'` because the field-backfill loop keys on
    `bit_fields` while the on-disk doc carries `bitFields`.

    Test 2 (`test_post_006_camelcase_fixture_preserves_counters_and_names`)
    PASSES against current code -- pydantic v2 gives the camelCase `alias`
    priority over the snake_case keys the buggy hand-walk injects, and
    field-level `structuredName` survives `model_validate` untouched, so a
    genuine post-006 camelCase document already loads correctly. It is a
    characterization / refactor-safety guard for task 22.2's planned
    `model_validate -> backfill -> re-validate` rewrite of `load()` (a
    careless implementation -- e.g. a bare `model_dump()` without
    `by_alias=True` -- could regress counters or renumber already-named
    elements). It must keep passing after the 22.2 rewrite.
    """

    def test_pre_006_camelcase_fixture_backfills_fields_and_counters(self):
        loaded = IoModelRegisterMap.load(
            yaml.safe_load(_PRE_006_YAML_FIXTURE)["registermap"]
        )

        module = loaded.modules[0].module
        register = module.registers[0].register
        local_field = register.bit_fields[0].field
        global_field = register.bit_fields[1].field

        assert local_field.name == "myLocalField"
        assert global_field.name == "myGlobalField"

        assert str(module.structured_name) == "m0"
        assert str(register.structured_name) == "m0.r0"
        # Currently broken: the field loop keys on `bit_fields`, the fixture
        # carries `bitFields`, so no field is backfilled.
        assert str(local_field.structured_name) == "m0.r0.f0"
        assert str(global_field.structured_name) == "m1"

        assert module.next_register_index == 1
        assert register.next_field_index == 1
        # m0 consumed by the module, m1 by the global field.
        assert loaded.next_module_global_field_index == 2

    def test_post_006_camelcase_fixture_preserves_counters_and_names(
        self, tmp_path
    ):
        map_ = RegisterMap()
        mod1 = map_.add_module("mod1")
        r0 = mod1.add_register("r0")
        r0.add_field("lf", [3, 0])
        r0.add_field("gf", [7, 4], is_global=True)
        r1 = mod1.add_register("r1")
        r1.add_field("lf1", [3, 0])
        mod2 = map_.add_module("mod2")
        mod2.add_register("r0b")

        saved_path = tmp_path / "post_006.yml"
        save(str(saved_path), map_)
        doc = yaml.safe_load(saved_path.read_text())["registermap"]

        # Read every expected value out of the on-disk doc -- never
        # hard-coded -- so this stays a pure "load() preserves what is on
        # disk" characterization guard.
        doc_next_module_global_field_index = doc["nextModuleGlobalFieldIndex"]

        doc_mod1 = doc["modules"][0]["module"]
        doc_mod2 = doc["modules"][1]["module"]
        doc_mod1_name = doc_mod1["structuredName"]
        doc_mod1_next_register_index = doc_mod1["nextRegisterIndex"]
        doc_mod2_name = doc_mod2["structuredName"]
        doc_mod2_next_register_index = doc_mod2["nextRegisterIndex"]

        doc_mod1_r0 = doc_mod1["registers"][0]["register"]
        doc_mod1_r1 = doc_mod1["registers"][1]["register"]
        doc_mod2_r0b = doc_mod2["registers"][0]["register"]
        doc_mod1_r0_name = doc_mod1_r0["structuredName"]
        doc_mod1_r0_next_field_index = doc_mod1_r0["nextFieldIndex"]
        doc_mod1_r1_name = doc_mod1_r1["structuredName"]
        doc_mod1_r1_next_field_index = doc_mod1_r1["nextFieldIndex"]
        doc_mod2_r0b_name = doc_mod2_r0b["structuredName"]
        doc_mod2_r0b_next_field_index = doc_mod2_r0b["nextFieldIndex"]

        doc_lf_name = doc_mod1_r0["bitFields"][0]["field"]["structuredName"]
        doc_gf_name = doc_mod1_r0["bitFields"][1]["field"]["structuredName"]
        doc_lf1_name = doc_mod1_r1["bitFields"][0]["field"]["structuredName"]

        # Fixture guard: the on-disk doc really does carry the counter /
        # name shape this test pins (mod2 named "m2", not renumbered to
        # "m1"; the module/global-field counter seeded past the global
        # field).
        assert doc_next_module_global_field_index == 3
        assert doc_mod1_name == "m0"
        assert doc_mod1_next_register_index == 2
        assert doc_mod2_name == "m2"
        assert doc_mod2_next_register_index == 1
        assert doc_mod1_r0_name == "m0.r0"
        assert doc_mod1_r0_next_field_index == 1
        assert doc_mod1_r1_name == "m0.r1"
        assert doc_mod1_r1_next_field_index == 1
        assert doc_mod2_r0b_name == "m2.r0"
        assert doc_mod2_r0b_next_field_index == 0
        assert doc_lf_name == "m0.r0.f0"
        assert doc_gf_name == "m1"
        assert doc_lf1_name == "m0.r1.f0"

        loaded = IoModelRegisterMap.load(doc)

        loaded_mod1 = loaded.modules[0].module
        loaded_mod2 = loaded.modules[1].module
        loaded_mod1_r0 = loaded_mod1.registers[0].register
        loaded_mod1_r1 = loaded_mod1.registers[1].register
        loaded_mod2_r0b = loaded_mod2.registers[0].register
        loaded_lf = loaded_mod1_r0.bit_fields[0].field
        loaded_gf = loaded_mod1_r0.bit_fields[1].field
        loaded_lf1 = loaded_mod1_r1.bit_fields[0].field

        # Counters seeded from the on-disk values, not recomputed.
        assert (
            loaded.next_module_global_field_index
            == doc_next_module_global_field_index
        )
        assert loaded_mod1.next_register_index == doc_mod1_next_register_index
        assert loaded_mod2.next_register_index == doc_mod2_next_register_index
        assert loaded_mod1_r0.next_field_index == doc_mod1_r0_next_field_index
        assert loaded_mod1_r1.next_field_index == doc_mod1_r1_next_field_index
        assert loaded_mod2_r0b.next_field_index == doc_mod2_r0b_next_field_index

        # Already-named elements preserved exactly -- mod2 stays "m2", not
        # renumbered to "m1".
        assert str(loaded_mod1.structured_name) == doc_mod1_name
        assert str(loaded_mod2.structured_name) == doc_mod2_name
        assert str(loaded_mod1_r0.structured_name) == doc_mod1_r0_name
        assert str(loaded_mod1_r1.structured_name) == doc_mod1_r1_name
        assert str(loaded_mod2_r0b.structured_name) == doc_mod2_r0b_name
        assert str(loaded_lf.structured_name) == doc_lf_name
        assert str(loaded_gf.structured_name) == doc_gf_name
        assert str(loaded_lf1.structured_name) == doc_lf1_name


class TestIoModelValidationGateOrdering:
    """Slice RM5.1 (specs/system/004-io-model-migration/, tasks.md 27.1):
    `RegisterMap.from_yaml_data` must call `io_model.RegisterMap.load(...)`
    FIRST -- before any legacy `acquire_*` closure runs -- so `io_model`
    genuinely becomes the validation gate (FR-1), not decoration bolted on
    top of a decode path that would have accepted or rejected the same
    document anyway. Today `from_yaml_data` runs the legacy `acquire_*`
    chain directly on the raw dict with no `io_model.RegisterMap.load()`
    call anywhere in it, so this is RED for two independent reasons: (1)
    `acquire_memory_space` -- the first `acquire_*` closure `from_yaml_data`
    invokes -- calls `MemoryConfiguration.from_yaml_data` well before the
    malformed field is ever reached, so the monkeypatched stand-in below
    trips immediately; and (2), even ignoring ordering, the exception that
    eventually surfaces from the legacy field-parsing closures is
    `registermap.exceptions.ParseError` ("Parameter is not in yaml data,
    'resetValue'"), not `pydantic.ValidationError`. RM5.1 makes `io_model`
    reject the document up front, so neither `MemoryConfiguration.
    from_yaml_data` nor anything past it ever runs.
    """

    def test_from_yaml_data_validates_via_io_model_before_acquire_runs(
        self, monkeypatch
    ):
        malformed_document = yaml.safe_load(_PRE_006_YAML_FIXTURE)
        del malformed_document["registermap"]["modules"][0]["module"][
            "registers"
        ][0]["register"]["bitFields"][0]["field"]["resetValue"]

        def fail_if_called(*args, **kwargs):
            pytest.fail(
                "acquire_* ran before io_model validation: "
                "MemoryConfiguration.from_yaml_data was called"
            )

        monkeypatch.setattr(
            MemoryConfiguration, "from_yaml_data", fail_if_called
        )

        with pytest.raises(pydantic.ValidationError):
            RegisterMap.from_yaml_data(malformed_document)


class TestIoModelMissingNameRaisesThroughRealLoadPath:
    """Regression found during RM5.6's audit of the io_model migration
    (specs/system/004-io-model-migration/): `ModuleData`/`RegisterData`
    (`registermap/core/io_model/_module.py`,
    `registermap/core/io_model/_register.py`) both declare `name:
    Optional[str] = None`. As of RM5.5 (`a0f52b9`), the real production
    top-level entry point `RegisterMap.from_yaml_data` validates the whole
    document tree in one `RegisterMapData.load()` call, then builds objects
    via `RegisterMap.from_data()` -> `Module.from_data()` ->
    `Register.from_data()`. It no longer calls `Module.from_yaml_data`/
    `Register.from_yaml_data`'s own dict-level pre-checks for nested
    elements (those still exist at
    `registermap/core/elements/module/_module.py:864-865` and
    `registermap/core/elements/register/_register.py:975-976`, but are now
    unreachable from this real path).

    So a module (or register) document that omits the `name` key entirely
    now silently decodes with `name=None` instead of raising, when loaded
    via the real `RegisterMap.from_yaml_data` path. Before RM5.5 this always
    raised `registermap.exceptions.ParseError("Parameter is not in yaml
    data, 'name'")`. `pydantic.ValidationError` is asserted here (not
    `ParseError`) to match the precedent set by
    `TestIoModelValidationGateOrdering.
    test_from_yaml_data_validates_via_io_model_before_acquire_runs` above,
    for a different missing-key case via the same
    `RegisterMap.from_yaml_data` path -- that is the exception type the
    model-level fix for this regression is expected to produce.

    Both tests below are RED against current code: a knock-on `ParseError` is
    raised from parent-name matching in `Field.from_data.__apply_parent`,
    rather than `pydantic.ValidationError` being raised during model
    validation.
    """

    def test_missing_module_name_raises(self):
        malformed_document = yaml.safe_load(_PRE_006_YAML_FIXTURE)
        del malformed_document["registermap"]["modules"][0]["module"]["name"]

        with pytest.raises(pydantic.ValidationError):
            RegisterMap.from_yaml_data(malformed_document)

    def test_missing_register_name_raises(self):
        malformed_document = yaml.safe_load(_PRE_006_YAML_FIXTURE)
        del malformed_document["registermap"]["modules"][0]["module"][
            "registers"
        ][0]["register"]["name"]

        with pytest.raises(pydantic.ValidationError):
            RegisterMap.from_yaml_data(malformed_document)


_RM5_1_ORDINARY_DOCUMENT_WITH_GLOBAL_FIELD_FIXTURE = """
registermap:
  description: ''
  memory_space:
    addressBits: null
    baseAddress: 0
    memoryUnitBits: 8
    pageSizeMemoryUnits: null
  modules:
  - module:
      _address: 0
      _spanMemoryUnits: 1
      constraints: {}
      description: ''
      instances: 1
      name: myModule
      registers:
      - register:
          _address: 0
          _size_memory_units: 1
          bitFields:
          - field:
              description: ''
              name: myLocalField
              parent: myModule.myRegister
              resetValue: 0x0
              size: 4
              summary: ''
          - field:
              description: ''
              name: myGlobalField
              resetValue: 0x0
              size: 4
              summary: ''
          bitmap:
          - destination: '[0:3]'
            destinationId: myModule.myRegister.myLocalField
            source: '[0:3]'
          - destination: '[0:3]'
            destinationId: myGlobalField
            source: '[4:7]'
          constraints:
            fixedAddress: 0
          description: ''
          global: false
          mode: rw
          name: myRegister
          public: true
          summary: ''
      summary: ''
  summary: ''
"""


class TestIoModelDumpEmitsNullParentForOrdinaryGlobalField:
    """Slice RM5.1 (specs/system/004-io-model-migration/, tasks.md 27.1),
    intermediate-state regression: `RegisterMap.from_yaml_data` now calls
    `io_model.RegisterMap.load(yaml_data["registermap"])` first (see
    `TestIoModelValidationGateOrdering` above), then feeds the legacy
    `acquire_*` closures `validated.model_dump(by_alias=True)` --
    deliberately WITHOUT `exclude_none=True` yet, that lands in a following
    step of this same slice.

    That intermediate state is broken for an entirely ORDINARY, otherwise
    valid document -- not a contrived one. `FieldData.parent` is
    `Optional[...] = None`, and a real on-disk global field genuinely omits
    `parent` altogether (it has none). Without `exclude_none=True`,
    `model_dump(by_alias=True)` re-materialises that absent field as an
    explicit `parent: null` in the dict handed to the legacy closures.
    `Field.__decode_field`'s `string_parameter(this_data, "parent",
    record_parent, optional=True)`
    (`registermap/export/io/yaml/parameters/parse.py`) gates on dict KEY
    PRESENCE, not on the value being `None`, so it now sees `"parent"`
    present, computes `str(None) == "None"`, and calls
    `record_parent("None")` -- which raises `registermap.exceptions.
    ParseError` ("Parent register does not match YAML specification...")
    because the literal string `"None"` matches neither the parent
    register's `structured_name` nor its `canonical_id`.

    This fixture is otherwise completely ordinary: one module, one
    register with a `fixedAddress` constraint consistent with its decoded
    `_address` (`0`), a local field (`parent` present, as real on-disk
    local fields always carry) and a global field (`parent` absent
    entirely, as real on-disk global fields always are) -- the same shape
    `_PRE_006_YAML_FIXTURE` uses elsewhere in this file, plus the
    `fixedAddress` constraint. The assertions below are written for the
    behaviour this slice is working towards -- decode succeeds, the local
    field's `parent` resolves to the register, the global field's `parent`
    is `None`, and the constraint value reads back unchanged -- and are
    expected to keep passing once a following step in this slice adds
    `exclude_none=True` to the `model_dump(by_alias=True)` call. Right now,
    before that fix, this test is RED: `RegisterMap.from_yaml_data` raises
    `registermap.exceptions.ParseError` on the global field's
    phantom `parent: null` before any of the assertions below run.
    """

    def test_ordinary_document_with_global_field_decodes_and_resolves(self):
        document = yaml.safe_load(
            _RM5_1_ORDINARY_DOCUMENT_WITH_GLOBAL_FIELD_FIXTURE
        )

        decoded_map = RegisterMap.from_yaml_data(document)

        decoded_register = decoded_map["modules"]["myModule"]["registers"][
            "myRegister"
        ]
        decoded_local_field = decoded_register["fields"]["myLocalField"]
        decoded_global_field = decoded_register["fields"]["myGlobalField"]

        assert (
            decoded_local_field.parent.structured_name
            == decoded_register.structured_name
        )
        assert decoded_global_field.parent is None
        assert decoded_register["constraints"]["fixedAddress"] == 0


def _find_field_data_by_name(register_data, field_name: str) -> FieldData:
    """The `FieldData` instance named `field_name` among `register_data`'s
    `bit_fields` -- matched by name rather than relying on list order, since
    that is the more robust and self-documenting way to pair a validated
    `io_model` field with its corresponding legacy-decoded `Field`.
    """
    for encapsulation in register_data.bit_fields:
        if encapsulation.field.name == field_name:
            return encapsulation.field
    raise AssertionError("field {0} not found in bit_fields".format(field_name))


class TestFieldFromDataMatchesShimDecodedField:
    """Slice RM5.2 (specs/system/004-io-model-migration/, tasks.md 27.2):
    proves `Field.from_data(model, parent_register=...)` -- a new
    typed-attribute-reading alternative to the legacy dict-based
    `Field.from_yaml_data` -- builds a `Field` object-graph-equivalent to
    decoding the SAME document through the existing, already-validated-by-
    `io_model` `RegisterMap.from_yaml_data` chain. This is the required
    "proof of behavioral equivalence" for RM5.2's new capability.

    `Field.from_data` does not exist yet -- a parallel unit-test-writer pass
    is adding failing unit tests for its low-level behaviour -- so this is
    RED for the simplest possible reason: `AttributeError: type object
    'Field' has no attribute 'from_data'`.

    Case A exercises a structured-name parent (a freshly built map, matching
    parent by `structured_name`); Case B reuses
    `_RM5_1_ORDINARY_DOCUMENT_WITH_GLOBAL_FIELD_FIXTURE` -- a hand-written,
    pre-structured-name document whose local field's on-disk `parent` is
    still the bare `canonical_id` string `"myModule.myRegister"` -- to
    exercise the canonical_id-fallback parent-matching path instead. Both
    cases cover a local field (parent set) and a global field (parent
    `None`, plus a user-defined parameter on the global field, to also
    exercise `model.user_defined`).
    """

    def test_from_data_matches_shim_decoded_field_for_structured_name_parent(
        self,
    ):
        this_map = RegisterMap()
        module = this_map.add_module("myModule")
        register = module.add_register("myRegister")
        register.add_field("myLocalField", (0, 3))
        global_field = register.add_field(
            "myGlobalField", (4, 7), is_global=True
        )
        global_field["meta"] = "tag"

        saved = this_map.to_yaml_data()

        decoded_map = RegisterMap.from_yaml_data(saved)
        decoded_register = decoded_map["modules"]["myModule"]["registers"][
            "myRegister"
        ]
        shim_local = decoded_register["fields"]["myLocalField"]
        shim_global = decoded_register["fields"]["myGlobalField"]

        validated = IoModelRegisterMap.load(saved["registermap"])
        validated_register = validated.modules[0].module.registers[0].register
        local_field_data = _find_field_data_by_name(
            validated_register, "myLocalField"
        )
        global_field_data = _find_field_data_by_name(
            validated_register, "myGlobalField"
        )

        new_local = Field.from_data(
            local_field_data, parent_register=shim_local.parent
        )
        new_global = Field.from_data(global_field_data)

        self._assert_field_equivalence(new_local, shim_local)
        self._assert_field_equivalence(new_global, shim_global)

        assert new_local["global"] == shim_local["global"] == False  # noqa: E712
        assert new_global["global"] == shim_global["global"] == True  # noqa: E712

        # Live-collaborator identity: the new path attaches the field to the
        # exact same live parent object the shim path did.
        assert new_local.parent is shim_local.parent

    def test_from_data_matches_shim_decoded_field_for_canonical_id_parent(
        self,
    ):
        document = yaml.safe_load(
            _RM5_1_ORDINARY_DOCUMENT_WITH_GLOBAL_FIELD_FIXTURE
        )

        decoded_map = RegisterMap.from_yaml_data(document)
        decoded_register = decoded_map["modules"]["myModule"]["registers"][
            "myRegister"
        ]
        shim_local = decoded_register["fields"]["myLocalField"]
        shim_global = decoded_register["fields"]["myGlobalField"]

        validated = IoModelRegisterMap.load(document["registermap"])
        validated_register = validated.modules[0].module.registers[0].register
        local_field_data = _find_field_data_by_name(
            validated_register, "myLocalField"
        )
        global_field_data = _find_field_data_by_name(
            validated_register, "myGlobalField"
        )

        new_local = Field.from_data(
            local_field_data, parent_register=shim_local.parent
        )
        new_global = Field.from_data(global_field_data)

        self._assert_field_equivalence(new_local, shim_local)
        self._assert_field_equivalence(new_global, shim_global)

        assert new_local["global"] == shim_local["global"] == False  # noqa: E712
        assert new_global["global"] == shim_global["global"] == True  # noqa: E712

        # Live-collaborator identity: the new path attaches the field to the
        # exact same live parent object the shim path did.
        assert new_local.parent is shim_local.parent

    @staticmethod
    def _assert_field_equivalence(new_field, shim_field):
        assert new_field.to_yaml_data() == shim_field.to_yaml_data()
        assert new_field.core_parameters == shim_field.core_parameters
        assert new_field.user_parameters == shim_field.user_parameters
        assert new_field.structured_name == shim_field.structured_name


class TestRegisterFromDataMatchesShimDecodedRegister:
    """Slice RM5.3 (specs/system/004-io-model-migration/, tasks.md 27.3):
    proves `Register.from_data(model, memory_space, set_collection,
    parent=...)` -- a new typed-attribute-reading alternative to the legacy
    dict-based `Register.from_yaml_data` -- builds a `Register`
    object-graph-equivalent to decoding the SAME document through the
    existing, already-validated-by-`io_model` `RegisterMap.from_yaml_data`
    chain (which itself already goes through RM5.2's `Field.from_data` for
    each field). This is the required "proof of behavioral equivalence" for
    RM5.3's new capability, one level up from `TestFieldFromDataMatchesShim
    DecodedField` above.

    `Register.from_data` does not exist yet -- a parallel unit-test-writer
    pass is adding failing unit tests for its low-level behaviour -- so this
    is RED for the simplest possible reason: `AttributeError: type object
    'Register' has no attribute 'from_data'`.

    Case A exercises a structured-name parent (a freshly built map, with a
    `fixedAddress` constraint, a register-level user-defined parameter, one
    local + one global field, and a field-level user-defined parameter on
    the global field). Case B reuses
    `_RM5_1_ORDINARY_DOCUMENT_WITH_GLOBAL_FIELD_FIXTURE` -- a hand-written,
    pre-structured-name document whose local field's on-disk `parent` is
    still the bare `canonical_id` string `"myModule.myRegister"` -- to
    exercise the canonical_id-fallback parent-matching path instead, and its
    own pre-existing `fixedAddress: 0` register-level constraint.
    """

    def test_from_data_matches_shim_decoded_register_for_structured_name_parent(
        self,
    ):
        this_map = RegisterMap()
        module = this_map.add_module("myModule")
        register = module.add_register("myRegister")
        register["constraints"]["fixedAddress"] = 0x0
        register.add_field("myLocalField", (0, 3))
        global_field = register.add_field(
            "myGlobalField", (4, 7), is_global=True
        )
        global_field["meta"] = "tag"

        saved = this_map.to_yaml_data()

        decoded_map = RegisterMap.from_yaml_data(saved)
        shim_register = decoded_map["modules"]["myModule"]["registers"][
            "myRegister"
        ]

        validated = IoModelRegisterMap.load(saved["registermap"])
        validated_register = validated.modules[0].module.registers[0].register

        new_register = Register.from_data(
            validated_register,
            shim_register.memory,
            SetCollection(),
            parent=shim_register.parent,
        )

        # Register-level (and field-level) user-defined parameters do not
        # currently survive `Module.to_yaml_data()`'s encoding -- it
        # deliberately excludes `user_defined` when serializing each
        # register, pending a later io_model-migration slice (RM5.4/5.5)
        # that retires `Module`'s own legacy encoding -- so that round trip
        # is out of scope for this test.
        self._assert_register_equivalence(new_register, shim_register)

    def test_from_data_matches_shim_decoded_register_for_canonical_id_parent(
        self,
    ):
        document = yaml.safe_load(
            _RM5_1_ORDINARY_DOCUMENT_WITH_GLOBAL_FIELD_FIXTURE
        )

        decoded_map = RegisterMap.from_yaml_data(document)
        shim_register = decoded_map["modules"]["myModule"]["registers"][
            "myRegister"
        ]

        validated = IoModelRegisterMap.load(document["registermap"])
        validated_register = validated.modules[0].module.registers[0].register

        new_register = Register.from_data(
            validated_register,
            shim_register.memory,
            SetCollection(),
            parent=shim_register.parent,
        )

        self._assert_register_equivalence(new_register, shim_register)

    @staticmethod
    def _assert_register_equivalence(new_register, shim_register):
        shim_yaml_data = copy.deepcopy(shim_register.to_yaml_data())
        shim_yaml_data["register"].pop("_address", None)
        assert new_register.to_yaml_data() == shim_yaml_data
        assert new_register.structured_name == shim_register.structured_name

        if len(shim_register["constraints"]) > 0:
            assert (
                new_register["constraints"]["fixedAddress"]
                == shim_register["constraints"]["fixedAddress"]
            )

        assert set(new_register["fields"].keys()) == set(
            shim_register["fields"].keys()
        )
        for name in shim_register["fields"].keys():
            assert (
                new_register["fields"][name].to_yaml_data()
                == shim_register["fields"][name].to_yaml_data()
            )

        assert (
            new_register.data.next_field_index
            == shim_register.data.next_field_index
        )

        assert new_register["fields"]["myLocalField"].parent is new_register
        assert (
            shim_register["fields"]["myLocalField"].parent.canonical_id
            == shim_register.canonical_id
        )

        assert set(
            f.canonical_id for f in new_register.bit_map.destinations
        ) == set(f.canonical_id for f in shim_register.bit_map.destinations)


class TestModuleFromDataMatchesShimDecodedModule:
    """Slice RM5.4 (specs/system/004-io-model-migration/, tasks.md 27.4):
    proves `Module.from_data(model, memory_space, set_collection)` -- a new
    typed-attribute-reading alternative to the legacy dict-based
    `Module.from_yaml_data` -- builds a `Module` object-graph-equivalent to
    decoding the SAME document through the existing, already-validated-by-
    `io_model` `RegisterMap.from_yaml_data` chain (which itself already goes
    through RM5.3's `Register.from_data` for each register, via a new
    `RegisterInstance.from_data`). This is the required "proof of behavioral
    equivalence" for RM5.4's new capability, one level up from
    `TestRegisterFromDataMatchesShimDecodedRegister` above.

    `Module.from_data` does not exist yet -- a parallel unit-test-writer pass
    is adding failing unit tests for its low-level behaviour -- so this is
    RED for the simplest possible reason: `AttributeError: type object
    'Module' has no attribute 'from_data'`.

    The multi-instance case below guards the MN11 bugfix (`Module.
    __decode_module`'s `instances` decode handler, see
    `TestMultiInstanceModuleRoundTrip` above): `Module.from_data` must accept
    an `instances > 1` `ModuleData` without raising, and must read
    `instances` straight off the model rather than silently collapsing back
    to the historical default of 1.
    """

    def test_from_data_matches_shim_decoded_module_for_basic_case(self):
        this_map = RegisterMap()
        module = this_map.add_module("myModule")
        register = module.add_register("myRegister")
        register["constraints"]["fixedAddress"] = 0x0
        # Module-level (not register-level) user-defined parameter: Module.
        # to_yaml_data() already excludes register-level user_defined from
        # its own encoding of each register (a pre-existing, unrelated gap
        # noted in RM5.3's design.md, out of scope for this slice's
        # equivalence test), but a module-level one round-trips fine.
        module["myParam"] = "value"

        saved = this_map.to_yaml_data()

        decoded_map = RegisterMap.from_yaml_data(saved)
        shim_module = decoded_map["modules"]["myModule"]

        validated = IoModelRegisterMap.load(saved["registermap"])
        validated_module = validated.modules[0].module

        new_module = Module.from_data(
            validated_module, shim_module.memory, SetCollection()
        )

        self._assert_module_equivalence(new_module, shim_module)

    def test_from_data_does_not_raise_for_multi_instance_module(self):
        # THE MN11 CASE. Reuses TestMultiInstanceModuleRoundTrip's exact
        # register/field fixture shape: a field wide enough that a single
        # instance spans multiple memory units, so `instances` genuinely
        # enlarges the module rather than exercising a trivial 1*1 layout.
        this_map = RegisterMap()
        this_map.memory.address_bits = 32
        this_map.memory.base_address = 0
        this_map.memory.memory_unit_bits = 8

        module1 = this_map.add_module("m1")
        register1 = module1.add_register("r1")
        register1.add_field("f1", [0, 15], (0, 15))

        module1["instances"] = 4
        assert module1["instances"] == 4

        saved = this_map.to_yaml_data()

        decoded_map = RegisterMap.from_yaml_data(saved)
        shim_module = decoded_map["modules"]["m1"]

        validated = IoModelRegisterMap.load(saved["registermap"])
        validated_module = validated.modules[0].module

        # `Module.from_data` is called standalone here, never chained to a
        # `previous_element` (that only happens inside a full RegisterMap
        # decode/build). Realizing the multi-instance address/span layout
        # requires that chaining, so it is out of scope for this direct
        # `from_data` call -- `TestMultiInstanceModuleRoundTrip` (above)
        # already covers that, at the full `RegisterMap.from_yaml_data`
        # level, and stays untouched by this slice. The critical assertion
        # here is narrower: `Module.from_data` must not raise for an
        # `instances > 1` model, and `instances` itself must round-trip
        # correctly -- guarding the exact MN11 regression (a decode handler
        # that set the count before element realization used to trip the
        # `len(self.__element) == instances` assertion in
        # `__recalculate_instance_start_addresses`).
        new_module = Module.from_data(
            validated_module, shim_module.memory, SetCollection()
        )

        assert new_module.data.instances == 4
        assert new_module.data.instances == shim_module.data.instances

    def test_from_data_matches_shim_module_no_registers_or_constraints(
        self,
    ):
        this_map = RegisterMap()
        this_map.add_module("myModule")

        saved = this_map.to_yaml_data()

        decoded_map = RegisterMap.from_yaml_data(saved)
        shim_module = decoded_map["modules"]["myModule"]

        validated = IoModelRegisterMap.load(saved["registermap"])
        validated_module = validated.modules[0].module

        new_module = Module.from_data(
            validated_module, shim_module.memory, SetCollection()
        )

        self._assert_module_equivalence(new_module, shim_module)

    def test_from_data_matches_shim_decoded_module_with_multiple_registers(
        self,
    ):
        this_map = RegisterMap()
        module = this_map.add_module("myModule")
        module.add_register("myFirstRegister")
        module.add_register("mySecondRegister")
        module.add_register("myThirdRegister")
        module["constraints"]["fixedAddress"] = 0x100

        saved = this_map.to_yaml_data()

        decoded_map = RegisterMap.from_yaml_data(saved)
        shim_module = decoded_map["modules"]["myModule"]

        validated = IoModelRegisterMap.load(saved["registermap"])
        validated_module = validated.modules[0].module

        new_module = Module.from_data(
            validated_module, shim_module.memory, SetCollection()
        )

        self._assert_module_equivalence(new_module, shim_module)

    @staticmethod
    def _assert_module_equivalence(new_module, shim_module):
        new_yaml_data = copy.deepcopy(new_module.to_yaml_data())
        shim_yaml_data = copy.deepcopy(shim_module.to_yaml_data())

        # `_address`/`_spanMemoryUnits` are always emitted by Module.
        # to_yaml_data() (unlike Register, where `_address` is only added by
        # the RegisterInstance wrapper) -- but `new_module` was never chained
        # to a `previous_element` inside this test (that only happens via a
        # full RegisterMap decode/build), so its own base_address/
        # span_memory_units are not meaningfully comparable to shim_module's
        # realized ones. Pop both keys from BOTH sides before comparing.
        for yaml_data in (new_yaml_data, shim_yaml_data):
            yaml_data["module"].pop("_address", None)
            yaml_data["module"].pop("_spanMemoryUnits", None)
            # Each embedded register entry likewise carries a live `_address`
            # merged in from the corresponding live register object, which is
            # equally unrealized for new_module's (also-unchained) registers.
            for register_entry in yaml_data["module"]["registers"]:
                register_entry["register"].pop("_address", None)

        assert new_yaml_data == shim_yaml_data

        assert new_module.structured_name == shim_module.structured_name

        if len(shim_module["constraints"]) > 0:
            assert (
                new_module["constraints"]["fixedAddress"]
                == shim_module["constraints"]["fixedAddress"]
            )

        assert set(new_module["registers"].keys()) == set(
            shim_module["registers"].keys()
        )
        for name in shim_module["registers"].keys():
            new_register_yaml = copy.deepcopy(
                new_module["registers"][name].to_yaml_data()
            )
            shim_register_yaml = copy.deepcopy(
                shim_module["registers"][name].to_yaml_data()
            )
            new_register_yaml["register"].pop("_address", None)
            shim_register_yaml["register"].pop("_address", None)
            assert new_register_yaml == shim_register_yaml

        assert (
            new_module.data.next_register_index
            == shim_module.data.next_register_index
        )


class TestRegisterMapFromDataMatchesShimDecodedRegisterMap:
    """Slice RM5.5 (specs/system/004-io-model-migration/, tasks.md 27.5):
    proves `RegisterMap.from_data(model)` -- a new typed-attribute-reading
    alternative to the legacy normalize-then-reparse "RM5.1 shim" inside the
    existing `RegisterMap.from_yaml_data` -- builds a `RegisterMap` object-
    graph-equivalent to decoding the SAME document through the current,
    still-fully-working `RegisterMap.from_yaml_data` (which itself already
    goes through RM5.4's `Module.from_data` for each module, via RM5.3's
    `Register.from_data`/`RegisterInstance.from_data`). This is the required
    "proof of behavioral equivalence" for RM5.5's new capability, one level
    up from `TestModuleFromDataMatchesShimDecodedModule` above.

    `RegisterMap.from_data` does not exist yet -- design.md's RM5.5 assigns
    deleting the RM5.1 shim (the `model_dump`/`flatten_user_defined`/
    `acquire_*` machinery in `RegisterMap.from_yaml_data`) to a separate,
    parallel implementer step once this classmethod lands -- so this is RED
    for the simplest possible reason: `AttributeError: type object
    'RegisterMap' has no attribute 'from_data'`.
    """

    def test_from_data_matches_shim_decoded_register_map_for_basic_case(
        self,
    ):
        this_map = RegisterMap()
        module = this_map.add_module("myModule")
        register = module.add_register("myRegister")
        register["constraints"]["fixedAddress"] = 0x0
        module["myParam"] = "value"

        saved = this_map.to_yaml_data()

        shim_map = RegisterMap.from_yaml_data(saved)

        validated = IoModelRegisterMap.load(saved["registermap"])

        new_map = RegisterMap.from_data(validated)

        assert new_map.to_yaml_data() == shim_map.to_yaml_data()
        assert (
            new_map.data.next_module_global_field_index
            == shim_map.data.next_module_global_field_index
        )
        assert new_map.memory.data is new_map.data.memory_space

    def test_from_data_matches_shim_register_map_no_modules_or_constraints(
        self,
    ):
        this_map = RegisterMap()

        saved = this_map.to_yaml_data()

        shim_map = RegisterMap.from_yaml_data(saved)

        validated = IoModelRegisterMap.load(saved["registermap"])

        new_map = RegisterMap.from_data(validated)

        assert new_map.to_yaml_data() == shim_map.to_yaml_data()


class TestBitMapDestinationMatchDoesNotCrossFieldIdentifierTypes:
    """Regression test: `acquire_bit_map` (task 19) must match a bitmap
    entry's `destinationId` against each candidate field's OWN preferred
    identifier (`structured_name` if it has one, else `canonical_id`) --
    not accept a match via *either* identifier type regardless of which one
    that particular field actually uses. Otherwise a coincidental text
    collision between one field's user-named `canonical_id` and a
    *different* field's counter-derived `structured_name` (e.g. field
    `f1`'s canonical_id `"m1.r1.f1"` colliding with a later field's
    structured_name of the same text -- both plausible, short,
    dot-separated tokens) makes `len(found_objects) == 1` false, an
    `AssertionError` that isn't even a `ParseError`. Reproduced from a real
    CI failure in `tests/ci/export/yaml/define_simple_register_map.py`, which
    names modules `m1`/`m2`/`m3` -- the same token shape
    `StructuredName.next_module_global_field` assigns by counter, so a
    later module's structured_name is near-guaranteed to collide with an
    earlier module's canonical-id-based field names.
    """

    def test_reload_does_not_raise_on_canonical_id_structured_name_collision(
        self,
    ):
        this_map = RegisterMap()

        module1 = this_map.add_module("m1")
        register1 = module1.add_register("r1")
        field1 = register1.add_field("f1", (0, 3))

        module2 = this_map.add_module("m2")
        # A throwaway first register so r3 lands at register index 1,
        # matching field1's structured_name "m0.r0.f0" -- not the collision
        # itself, but needed to reproduce the exact shape below.
        module2.add_register("r2")
        register3 = module2.add_register("r3")
        register3.add_field("f4", (0, 1))
        field5 = register3.add_field("f5", (2, 3))

        # Confirm the fixture actually exercises the collision this test
        # guards against, rather than silently passing for an unrelated
        # reason if the counters/canonical_id format ever change.
        assert field1.canonical_id == str(field5.structured_name)

        encoded_yaml_data = this_map.to_yaml_data()

        decoded_map = RegisterMap.from_yaml_data(encoded_yaml_data)

        decoded_field1 = decoded_map["modules"]["m1"]["registers"]["r1"][
            "fields"
        ]["f1"]
        decoded_field5 = decoded_map["modules"]["m2"]["registers"]["r3"][
            "fields"
        ]["f5"]
        assert (
            decoded_field1
            in decoded_map["modules"]["m1"]["registers"][
                "r1"
            ].bit_map.destinations
        )
        assert (
            decoded_field5
            in decoded_map["modules"]["m2"]["registers"][
                "r3"
            ].bit_map.destinations
        )


def _all_structured_names(register_map):
    """Every module/register/field `structured_name` currently in
    `register_map`, one string per element (`set_collection`'s three sets
    cover the whole map -- no separate walk of `modules`/`registers`/
    `fields` nesting needed).
    """
    set_collection = register_map.set_collection
    return (
        [str(module.structured_name) for module in set_collection.module_set]
        + [
            str(register.structured_name)
            for register in set_collection.register_set
        ]
        + [str(field.structured_name) for field in set_collection.field_set]
    )


class TestStructuredNameNoCollisionsRoundTrip:
    """Task 17: round-trips `005` FR-8's no-collision guarantee through the
    legacy layer end to end -- build a register map entirely through the
    legacy public API (`RegisterMap.add_module`, `Module.addRegister`,
    `Register.addField`/`addField(is_global=True)`, several of each, both
    local and global fields, exercising every `structured_name` shape),
    save, reload, add further modules/registers/fields, and confirm every
    `structured_name` in the final map is unique -- not just a handful of
    spot-checked expected values (tasks 15/16's tests each already do
    that), but every element the map actually holds.
    """

    def test_no_structured_name_collisions_after_reload_and_extension(self):
        this_map = RegisterMap()

        module1 = this_map.add_module("module1")
        register1 = module1.add_register("register1")
        register1.add_field("localField1", [3, 0])
        register1.add_field("globalField1", [7, 4], is_global=True)
        register2 = module1.add_register("register2")
        register2.add_field("localField2", [1, 0])

        module2 = this_map.add_module("module2")
        register3 = module2.add_register("register3")
        register3.add_field("localField3", [2, 0])
        register3.add_field("globalField2", [3, 3], is_global=True)

        names_before_round_trip = _all_structured_names(this_map)
        assert len(names_before_round_trip) == len(set(names_before_round_trip))

        encoded_yaml_data = this_map.to_yaml_data()
        reloaded_map = RegisterMap.from_yaml_data(encoded_yaml_data)

        module3 = reloaded_map.add_module("module3")
        register4 = module3.add_register("register4")
        register4.add_field("localField4", [0, 0])
        register4.add_field("globalField3", [1, 1], is_global=True)

        # A register added to an already-reloaded module, not just a
        # brand-new one, to exercise that module's own (reloaded)
        # next_register_index counter too.
        reloaded_module1 = reloaded_map["modules"]["module1"]
        register5 = reloaded_module1.add_register("register5")
        register5.add_field("localField5", [0, 0])

        names_after_round_trip = _all_structured_names(reloaded_map)
        assert "None" not in names_after_round_trip
        assert len(names_after_round_trip) == len(set(names_after_round_trip))
        # The round trip only added elements, never lost any: 1 module + 1
        # register + 2 fields added via module3/register4, plus 1 register +
        # 1 field added onto the reloaded module1, on top of everything
        # already in the map before the round trip.
        assert len(names_after_round_trip) == len(names_before_round_trip) + 6


def _module_yaml(register_map_yaml_data, module_index=0):
    """The encoded `module` sub-dict at `module_index` of an encoded
    whole-map YAML structure.
    """
    return register_map_yaml_data["registermap"]["modules"][module_index][
        "module"
    ]


class TestModuleNextRegisterIndexSurvivesDoubleRoundTrip:
    """Slice MN9 (specs/system/004-io-model-migration/):
    `Module.__decode_module`'s `acquire_user_defined_parameters` has the
    same phantom-capture bug slice 1b (B7.5-followup) fixed for
    `Register`. Its guard
    `name not in self.__core_data and not name.startswith("_")` misses the
    serialize-only on-disk keys `structuredName` and `nextRegisterIndex` --
    both consumed by `acquire_structured_name` / `acquire_next_register_index`
    but stored on `self.__structured_name` / `self.__next_register_index`,
    never in `__core_data`. So both get phantom-captured into `__user_data`
    and re-emitted STALE by `__encode_user_parameters` over the
    freshly-mirrored core value (`to_yaml_data` `.update()`s user params
    after core params).

    Only manifests on a SECOND load -> `add_register` -> save cycle: a single
    round trip re-emits a still-correct counter (see the passing
    `TestStructuredNameNoCollisionsRoundTrip`), so this is a DOUBLE round
    trip. With the bug the stale `nextRegisterIndex` is fed back on the third
    load, and the register added there collides with the one added on the
    second load (both get structured_name `m0.r1`).
    """

    def test_next_register_index_not_stale_after_double_round_trip(self):
        this_map = RegisterMap()

        module1 = this_map.add_module("myModule")
        register1 = module1.add_register("myRegister")
        register1.add_field("f1", [3, 0])

        yaml1 = this_map.to_yaml_data()
        next_register_index_after_build = _module_yaml(yaml1)[
            "nextRegisterIndex"
        ]

        map2 = RegisterMap.from_yaml_data(yaml1)
        map2["modules"]["myModule"].add_register("extraRegister1")

        yaml2 = map2.to_yaml_data()
        next_register_index_after_first_reload = _module_yaml(yaml2)[
            "nextRegisterIndex"
        ]

        map3 = RegisterMap.from_yaml_data(yaml2)
        map3["modules"]["myModule"].add_register("extraRegister2")

        # Primary marker: with the stale counter fed back on the second
        # reload, `extraRegister2` gets the same structured_name as
        # `extraRegister1` (both `m0.r1`).
        names = _all_structured_names(map3)
        assert "None" not in names
        assert len(names) == len(set(names))

        # Counter marker: the counter fed back on the second reload advanced
        # for the register added after the first reload -- it must not have
        # regressed to the stale load-time value.
        assert (
            next_register_index_after_first_reload
            > next_register_index_after_build
        )


def _field_yaml(register_map_yaml_data, field_name):
    """The encoded `field` sub-dict for `field_name` in the first
    register of the first module of an encoded whole-map YAML structure.
    """
    register_yaml = register_map_yaml_data["registermap"]["modules"][0][
        "module"
    ]["registers"][0]["register"]
    for encapsulation in register_yaml["bitFields"]:
        if encapsulation["field"]["name"] == field_name:
            return encapsulation["field"]
    raise AssertionError("field {0} not in encoded YAML".format(field_name))


class TestFieldSizeMutationAfterSaveRoundTrip:
    """Slice B7.5 (sub-task 1.3): a field whose `size` is mutated *after*
    the map was last serialized must serialize its NEW size on the next
    save. `Field._commit_base` reassigns the field's pydantic `__base` on
    every `size` write, and `Register`'s bit_fields pydantic mirror used
    to run only at add_field / YAML-decode time -- so a save that
    happened, then a field mutation, then a second save re-emitted the
    STALE pre-mutation size from the snapshot captured at the first save.
    Whole-map save -> mutate -> save, one layer up from the
    Register-level unit regression test in
    tests/ci/unit/core/elements/register/test_register_data.py.
    """

    def test_second_save_reflects_field_size_mutated_after_first_save(self):
        this_map = RegisterMap()
        this_map.memory.address_bits = 32
        this_map.memory.base_address = 0
        this_map.memory.memory_unit_bits = 8

        module1 = this_map.add_module("m1")
        register1 = module1.add_register("r1")
        the_field = register1.add_field("f1", [0, 3], (0, 3))
        assert the_field["size"] == 4

        yaml_before_mutation = this_map.to_yaml_data()
        assert _field_yaml(yaml_before_mutation, "f1")["size"] == 4

        # Mutate to a clearly different, larger, register-valid size after
        # the map has already been serialized once.
        the_field["size"] = 16

        yaml_after_mutation = this_map.to_yaml_data()

        assert _field_yaml(yaml_after_mutation, "f1")["size"] == 16
        assert (
            _field_yaml(yaml_after_mutation, "f1")["size"]
            != _field_yaml(yaml_before_mutation, "f1")["size"]
        )

        # And the save is genuinely round-trippable at the new size.
        reloaded_map = RegisterMap.from_yaml_data(yaml_after_mutation)
        assert (
            reloaded_map["modules"]["m1"]["registers"]["r1"]["fields"]["f1"][
                "size"
            ]
            == 16
        )


class TestFieldSizeMutationAfterReloadRoundTrip:
    """Slice 1b (B7.5-followup) owns this test. Literal scenario: build a
    map, save it, reload it via `RegisterMap.from_yaml_data`, mutate a
    reloaded field's `size`, save again -- the re-saved YAML must show the
    new size. This is the `save -> mutate -> save` sibling
    `TestFieldSizeMutationAfterSaveRoundTrip` with a real reload inserted
    before the mutation.

    Historically this was broken by a decode bug, separate from the B7.5
    mirror-freshness fix: `Register.__decode_register`'s
    `acquire_user_defined_parameters` phantom-captured the serialize-only
    on-disk keys `bitFields`, `bitmap`, `structuredName`, `nextFieldIndex`
    as user parameters. Each key *is* consumed by an `acquire_*` handler,
    but the handler stores the decoded value elsewhere than `__core_data`
    under that key name -- `bitFields` lands in `__core_data["fields"]` (a
    different key); `bitmap`/`structuredName`/`nextFieldIndex` land on
    dedicated instance attributes (`__bit_map`/`__structured_name`/
    `__next_field_index`), not `__core_data` at all -- so
    `acquire_user_defined_parameters`'s `name not in self.__core_data`
    guard saw the on-disk key as unclaimed and captured it.
    `__encode_user_parameters` plus `to_yaml_data`'s `.update()` then
    re-emitted those stale load-time dicts, letting the stale `bitFields`
    overwrite the freshly-mirrored core one, so a `field['size']` mutation
    made after `from_yaml_data` was not serialized on the next save. The
    fix excluded those keys (`_PHANTOM_USER_PARAM_ON_DISK_KEYS` in
    `_register.py`) from user-param capture.
    """

    def test_resave_after_reload_reflects_field_size_mutation(self):
        this_map = RegisterMap()
        this_map.memory.address_bits = 32
        this_map.memory.base_address = 0
        this_map.memory.memory_unit_bits = 8

        module1 = this_map.add_module("m1")
        register1 = module1.add_register("r1")
        original_field = register1.add_field("f1", [0, 3], (0, 3))
        assert original_field["size"] == 4

        first_save = this_map.to_yaml_data()

        reloaded_map = RegisterMap.from_yaml_data(first_save)
        reloaded_field = reloaded_map["modules"]["m1"]["registers"]["r1"][
            "fields"
        ]["f1"]
        assert reloaded_field["size"] == 4

        # Baseline: reload, then immediately re-save without mutating.
        resave_baseline = reloaded_map.to_yaml_data()
        assert _field_yaml(resave_baseline, "f1")["size"] == 4

        # Mutate the reloaded field to a clearly different, register-valid
        # size, then save again.
        reloaded_field["size"] = 16

        resave_after_mutation = reloaded_map.to_yaml_data()

        assert _field_yaml(resave_after_mutation, "f1")["size"] == 16
        assert (
            _field_yaml(resave_after_mutation, "f1")["size"]
            != _field_yaml(resave_baseline, "f1")["size"]
        )


class TestReloadedRegisterHasNoPhantomUserParameters:
    """Slice 1b drift guard for `_PHANTOM_USER_PARAM_ON_DISK_KEYS` in
    `registermap/core/elements/register/_register.py`.

    `Register.__decode_register`'s `acquire_user_defined_parameters` walks
    every on-disk key and captures as a user-defined parameter anything it
    doesn't recognise as core (`name not in self.__core_data`). Four keys
    the encoder emits -- `bitFields`, `bitmap`, `structuredName`,
    `nextFieldIndex` -- ARE each consumed by a dedicated `acquire_*`
    handler, but each handler stashes the decoded value somewhere other
    than `__core_data` under that key name (`bitFields` -> `__core_data
    ["fields"]`, a different key; `bitmap`/`structuredName`/`nextFieldIndex`
    -> the `__bit_map`/`__structured_name`/`__next_field_index` instance
    attributes), so the guard sees them as unclaimed and phantom-captures
    them. `to_yaml_data` then re-emits those stale load-time copies over
    the freshly mirrored core values. The fix excludes the four via
    `_PHANTOM_USER_PARAM_ON_DISK_KEYS`.

    `TestFieldSizeMutationAfterReloadRoundTrip` already exercises the
    `bitFields` case (through a field-size mutation). This test is the
    cheap all-four pin: those four key names are also written as bare
    string literals at ~4 encode sites (`__encode_core_parameters`'s
    `"bitFields"` branch and its `structuredName`/`nextFieldIndex`
    appends, plus `BitMap.to_yaml_data`'s `bitmap`), with nothing tying
    those literals back to the frozenset. A future serialize-only on-disk
    key added to the encoder without also being added to
    `_PHANTOM_USER_PARAM_ON_DISK_KEYS` would silently reintroduce
    phantom-capture; this test fails the moment any of the current four
    regresses.
    """

    def test_reloaded_register_captured_no_phantom_user_parameters(self):
        this_map = RegisterMap()
        this_map.memory.address_bits = 32
        this_map.memory.base_address = 0
        this_map.memory.memory_unit_bits = 8

        # Added via add_module/add_register so the register is assigned a
        # structured_name (=> encoded YAML carries `structuredName`); a
        # local AND a global field so it carries `bitFields`, `bitmap` and
        # a non-trivial `nextFieldIndex`.
        module1 = this_map.add_module("m1")
        register1 = module1.add_register("r1")
        register1.add_field("localField", [3, 0], (3, 0))
        register1.add_field("globalField", [7, 4], (3, 0), is_global=True)

        encoded_yaml_data = this_map.to_yaml_data()

        # Fixture sanity: the encoded register really does carry all four
        # on-disk keys the frozenset guards, so a pass here means the
        # exclusion worked and not that the keys were simply absent.
        register_yaml = encoded_yaml_data["registermap"]["modules"][0][
            "module"
        ]["registers"][0]["register"]
        for phantom_key in (
            "bitFields",
            "bitmap",
            "structuredName",
            "nextFieldIndex",
        ):
            assert phantom_key in register_yaml

        reloaded_map = RegisterMap.from_yaml_data(encoded_yaml_data)
        reloaded_register = reloaded_map["modules"]["m1"]["registers"]["r1"]

        # `user_parameters` is a public property on `Register` but the
        # `RegisterInstance` wrapper `map["modules"][m]["registers"][r]`
        # returns does not forward it (nor expose a `.register` accessor),
        # so reach the wrapped `Register` through its one private hop --
        # still the real public `user_parameters` property, not raw
        # `__user_data`.
        wrapped_register = reloaded_register._RegisterInstance__register
        assert wrapped_register.user_parameters == {}

        # Public-surface cross-check: none of the four keys is reachable as
        # a register parameter via `__getitem__` (it raises `KeyError` for
        # anything not in core or user data, and none of the four is a
        # core key).
        for phantom_key in (
            "bitFields",
            "bitmap",
            "structuredName",
            "nextFieldIndex",
        ):
            with pytest.raises(KeyError):
                reloaded_register[phantom_key]


_UD0_LEGACY_USER_PARAMS_FIXTURE = """
registermap:
  description: ''
  memory_space:
    addressBits: null
    baseAddress: 0
    memoryUnitBits: 8
    pageSizeMemoryUnits: null
  modules:
  - module:
      _address: 0
      _spanMemoryUnits: 1
      constraints: {}
      description: ''
      instances: 1
      moduleMeta: mv
      name: m1
      registers:
      - register:
          _address: 0
          _size_memory_units: 1
          bitFields:
          - field:
              description: ''
              fieldMeta: fv
              name: f1
              parent: m1.r1
              resetValue: 0x0
              size: 4
              summary: ''
          bitmap:
          - destination: '[0:3]'
            destinationId: m1.r1.f1
            source: '[0:3]'
          constraints: {}
          description: ''
          global: false
          mode: rw
          name: r1
          public: true
          registerMeta: rv
          summary: ''
      summary: ''
  summary: ''
"""


class TestUserDefinedParametersRoundTrip:
    """RM6 (specs/system/004-io-model-migration/, tasks.md §28) completes the
    pydantic io_model migration of user-defined parameters. UD0/UD1/UD2 added
    the `user_defined` field and per-element mirrors; RM6 routes the whole-tree
    encode through `model_dump(by_alias=True, exclude_none=True)`, placing
    module/register/field user params in a nested `userDefined:` mapping (the
    sanctioned RM6 on-disk shape change per tasks.md §28.2, not a bug to
    suppress). This is the guard that module/register/field user params
    survive the whole-map round trip after RM6 lands.
    """

    def test_legacy_user_params_load_readable_and_byte_identical(self):
        fixture = yaml.safe_load(_UD0_LEGACY_USER_PARAMS_FIXTURE)

        loaded = RegisterMap.from_yaml_data(fixture)

        # User params on the module, register and field are readable through
        # the normal `element['name']` item access after a legacy load.
        loaded_module = loaded["modules"]["m1"]
        loaded_register = loaded_module["registers"]["r1"]
        loaded_field = loaded_register["fields"]["f1"]

        assert loaded_module["moduleMeta"] == "mv"
        assert loaded_register["registerMeta"] == "rv"
        assert loaded_field["fieldMeta"] == "fv"

        # Byte-identical re-encode: the first encode canonicalises the
        # hand-written fixture (structured_name backfill etc.); a second
        # decode/encode of that canonical form must reproduce it exactly.
        first = loaded.to_yaml_data()
        second = RegisterMap.from_yaml_data(copy.deepcopy(first)).to_yaml_data()

        assert second == first

        # After RM6, module-level user params are nested under userDefined:
        first_module_yaml = first["registermap"]["modules"][0]["module"]
        assert first_module_yaml["userDefined"]["moduleMeta"] == "mv"

    def test_io_model_load_sweeps_user_params_onto_nested_models(self):
        inner = yaml.safe_load(_UD0_LEGACY_USER_PARAMS_FIXTURE)["registermap"]

        model = IoModelRegisterMap.load(inner)

        module = model.modules[0].module
        register = module.registers[0].register
        field = register.bit_fields[0].field

        assert module.user_defined == {"moduleMeta": "mv"}
        assert register.user_defined == {"registerMeta": "rv"}
        assert field.user_defined == {"fieldMeta": "fv"}


class TestRegisterAndFieldUserParamsSurviveWholeMapRoundTrip:
    """RM6 (specs/system/004-io-model-migration/) regression test, closing a
    bug found during UD0. `Module.__encode_core_parameters`'s MN8 (commit
    `6cfb217`) `registers` branch rebuilds the module-level register list
    purely from the io_model `RegisterData`, and `Register
    .__encode_core_parameters`'s RN11 `fields` branch unconditionally
    excludes `user_defined` from its own `model_dump` (to avoid emitting a
    stray `userDefined: {}`). Nothing mirrored a live register's / field's
    `__user_data` onto its `__base`, so a user parameter set via
    `register['x'] = ...` / `field['x'] = ...` was dropped from a whole-map
    `RegisterMap.to_yaml_data()` -- a `docs/user-defined-parameters.rst` /
    constitution.md 6 round-trip regression that shipped with MN8. Module-
    level params survived (they are read from the live `Module`), and an
    isolated `Register.to_yaml_data()` / `Field.to_yaml_data()` still round-
    tripped.

    RM6 fixes this by routing the whole-tree encode through
    `model_dump(by_alias=True, exclude_none=True)` on the pydantic
    `io_model` backing store, so register/field `user_defined` content is no
    longer dropped.
    """

    def test_register_and_field_user_params_round_trip_through_whole_map(self):
        this_map = RegisterMap()
        this_map.memory.address_bits = 32
        this_map.memory.base_address = 0
        this_map.memory.memory_unit_bits = 8

        module = this_map.add_module("m1")
        register = module.add_register("r1")
        register.add_field("f1", [3, 0], (3, 0))

        module["moduleMeta"] = "mv"
        register["registerMeta"] = "rv"
        module["registers"]["r1"]["fields"]["f1"]["fieldMeta"] = "fv"

        reloaded = RegisterMap.from_yaml_data(this_map.to_yaml_data())

        reloaded_module = reloaded["modules"]["m1"]
        reloaded_register = reloaded_module["registers"]["r1"]
        reloaded_field = reloaded_register["fields"]["f1"]

        assert reloaded_module["moduleMeta"] == "mv"
        assert reloaded_register["registerMeta"] == "rv"
        assert reloaded_field["fieldMeta"] == "fv"


class TestWholeMapEncodeRoutesThroughModelDump:
    """RM6 (specs/system/004-io-model-migration/ tasks.md 28) drives
    `RegisterMap.to_yaml_data()` / `Module.to_yaml_data()` off a whole-tree
    `model_dump(by_alias=True, exclude_none=True)` on the pydantic
    `io_model` backing store, replacing the hand-rolled per-element
    `__encode_*` chains (MN8's `registers` branch, RN11's `fields` branch,
    ...). This test pins the module-level encode's shape against an
    independently computed `model_dump` of the same live `io_model`
    `ModuleData` (via `RegisterMap.data`, the read-only io_model mirror
    property), rather than re-deriving expectations from the legacy encode
    path itself -- the same "pin against an independent source of truth"
    technique `TestModuleConstraintsSerializedRepresentation` /
    `TestModuleRegistersSerializedRepresentation` use against the live
    legacy encoders, just on the other side of the RM6 flip.

    The one legacy addition `model_dump` alone does not produce is the pair
    of computed keys `_address`/`_spanMemoryUnits`, which the encode path
    injects from the live `Module`'s computed `base_address`/
    `span_memory_units` properties (there is no pydantic field backing
    them); this test asserts those explicitly alongside the model_dump
    parity check.
    """

    def test_module_encode_matches_model_dump_plus_computed_address_keys(
        self,
    ):
        this_map = RegisterMap()
        this_map.memory.address_bits = 32
        this_map.memory.base_address = 0
        this_map.memory.memory_unit_bits = 8

        module = this_map.add_module("m1")
        register = module.add_register("r1")
        register.add_field("f1", [3, 0], (3, 0))

        # User-defined content at every level, so a naive encode that (like
        # the pre-RM6 MN8/RN11 chains) drops `user_defined` somewhere in the
        # tree is caught here too, not just in
        # TestRegisterAndFieldUserParamsSurviveWholeMapRoundTrip.
        module["moduleMeta"] = "mv"
        register["registerMeta"] = "rv"
        module["registers"]["r1"]["fields"]["f1"]["fieldMeta"] = "fv"

        encoded_module = this_map.to_yaml_data()["registermap"]["modules"][0][
            "module"
        ]

        # Independently computed expectation: a plain model_dump of the same
        # live io_model ModuleData, via the read-only `RegisterMap.data`
        # mirror property -- no mock/spy on model_dump itself.
        # RM6: Must also strip empty userDefined dicts and inject
        # register-level computed keys.
        module_data = this_map.data.modules[0].module
        expected_dump = module_data.model_dump(by_alias=True, exclude_none=True)

        if expected_dump.get("userDefined") == {}:
            del expected_dump["userDefined"]

        # Inject register-level computed keys (RM6 adds these at module level)
        for register_entry, live_register in zip(
            expected_dump["registers"], module["registers"].values()
        ):
            register_dict = register_entry["register"]
            register_dict["_address"] = live_register.start_address
            register_dict["_size_memory_units"] = (
                live_register.size_memory_units
            )
            if register_dict.get("userDefined") == {}:
                del register_dict["userDefined"]
            for field_entry in register_dict.get("bitFields", []):
                field_dict = field_entry["field"]
                if field_dict.get("userDefined") == {}:
                    del field_dict["userDefined"]

        for key, value in expected_dump.items():
            assert key in encoded_module
            assert encoded_module[key] == value

        # The two computed keys model_dump cannot produce (no pydantic field
        # backs them) -- injected from the live Module's computed properties.
        assert encoded_module["_address"] == module.base_address
        assert encoded_module["_spanMemoryUnits"] == module.span_memory_units


class TestMultiInstanceModuleRoundTrip:
    """A register map whose module is saved with `instances >= 2` must reload
    with that instance count intact AND with its multi-instance address/span
    layout preserved -- not just the scalar.

    This enforces the fix landed in slice MN11
    (specs/system/004-io-model-migration/): `Module.__decode_module` now has
    an `instances` decode handler, so a saved `instances` count round-trips
    through YAML load/save instead of silently collapsing to `1`. The bug was
    pre-existing, not introduced by MN3. MN3 had added only the `__setitem__`
    write-through of `instances` onto the pydantic `ModuleData` (visible via
    `module.data.instances`); the YAML-decode side -- including realizing the
    multi-instance address/span layout before element realization -- was
    deferred to this slice. This test was xfail-pinned (`strict=True`) until
    MN11 landed; the marker has now been removed.

    Every pre-existing YAML round-trip test only ever exercises `instances: 1`.
    """

    def test_multi_instance_layout_survives_save_load_double_round_trip(
        self, tmp_path
    ):
        this_map = RegisterMap()
        this_map.memory.address_bits = 32
        this_map.memory.base_address = 0
        this_map.memory.memory_unit_bits = 8

        module1 = this_map.add_module("m1")
        register1 = module1.add_register("r1")
        # A field wide enough that a single instance spans multiple memory
        # units, so the instance multiple is a non-trivial layout, not 1*1.
        register1.add_field("f1", [0, 15], (0, 15))

        module1["instances"] = 4
        assert module1["instances"] == 4

        expected_span = module1.span_memory_units
        expected_base_address = module1.base_address
        expected_end_address = module1.end_address
        # Fixture guard: `instances` genuinely enlarges the module -- 4
        # instances of a >=2-memory-unit register span at least 8 units, so a
        # silent collapse to `instances: 1` would visibly shrink the span.
        single_instance_span = expected_span // 4
        assert single_instance_span >= 2
        assert expected_span == single_instance_span * 4

        # --- first round trip ------------------------------------------------
        first_path = tmp_path / "first.yml"
        save(str(first_path), this_map)
        first_encoded = this_map.to_yaml_data()
        first_loaded = load(str(first_path))
        first_loaded_module = first_loaded["modules"]["m1"]

        assert first_loaded_module["instances"] == 4
        # The pydantic mirror on the decode side -- part of the deferred slice,
        # NOT wired by MN3 (which only added the __setitem__ write-through).
        assert first_loaded_module.data.instances == 4
        # The multi-instance layout round-trips, not just the scalar.
        assert first_loaded_module.span_memory_units == expected_span
        assert first_loaded_module.base_address == expected_base_address
        assert first_loaded_module.end_address == expected_end_address

        # --- second round trip (guards the "second round-trip" bug class) ---
        second_path = tmp_path / "second.yml"
        save(str(second_path), first_loaded)
        second_encoded = first_loaded.to_yaml_data()
        second_loaded = load(str(second_path))
        second_loaded_module = second_loaded["modules"]["m1"]

        assert second_loaded_module["instances"] == 4
        assert second_loaded_module.data.instances == 4
        assert second_loaded_module.span_memory_units == expected_span
        assert second_loaded_module.base_address == expected_base_address
        assert second_loaded_module.end_address == expected_end_address

        # The encoded `instances` key is stable across the double round trip.
        first_instances_yaml = first_encoded["registermap"]["modules"][0][
            "module"
        ]["instances"]
        second_instances_yaml = second_encoded["registermap"]["modules"][0][
            "module"
        ]["instances"]
        assert first_instances_yaml == 4
        assert second_instances_yaml == first_instances_yaml


_MODULE_OMITS_DESCRIPTION_SUMMARY_FIXTURE = """
registermap:
  description: ''
  memory_space:
    addressBits: null
    baseAddress: 0
    memoryUnitBits: 8
    pageSizeMemoryUnits: null
  modules:
  - module:
      _address: 0
      _spanMemoryUnits: 1
      constraints: {}
      instances: 1
      name: myModule
      registers:
      - register:
          _address: 0
          _size_memory_units: 1
          bitFields:
          - field:
              description: ''
              name: myField
              parent: myModule.myRegister
              resetValue: 0x0
              size: 4
              summary: ''
          bitmap:
          - destination: '[0:3]'
            destinationId: myModule.myRegister.myField
            source: '[0:3]'
          constraints: {}
          description: ''
          global: false
          mode: rw
          name: myRegister
          public: true
          summary: ''
  summary: ''
"""


class TestModuleOmittedScalarsNormalizeOnRoundTrip:
    """Slice MN4 (specs/system/004-io-model-migration/), §6 user sign-off: a
    module whose optional `description`/`summary` keys are absent on disk
    previously re-serialized them as `null` (the legacy `Parameter` held
    `None`). After MN4 flips the scalar reads to the pydantic `ModuleData`,
    they normalize to `""` -- the model default. Valid maps that set both
    are unaffected; this pins the one on-disk shape change.
    """

    def test_omitted_module_description_summary_serialize_empty_string(
        self, tmp_path
    ):
        fixture_path = tmp_path / "omitted.yml"
        fixture_path.write_text(_MODULE_OMITS_DESCRIPTION_SUMMARY_FIXTURE)

        loaded_map = load(str(fixture_path))
        loaded_module = loaded_map["modules"]["myModule"]

        assert loaded_module["description"] == ""
        assert loaded_module["summary"] == ""

        resaved_path = tmp_path / "resaved.yml"
        save(str(resaved_path), loaded_map)
        reencoded_module = loaded_map.to_yaml_data()["registermap"]["modules"][
            0
        ]["module"]

        assert reencoded_module["description"] == ""
        assert reencoded_module["summary"] == ""

        # The normalized shape is stable on reload.
        reloaded_module = load(str(resaved_path))["modules"]["myModule"]
        assert reloaded_module["description"] == ""
        assert reloaded_module["summary"] == ""


class TestModuleConstraintsSerializedRepresentation:
    """MN6 (specs/system/004-io-model-migration/) guard: `Module`'s
    `__encode_core_parameters` now serializes the `constraints` YAML key by
    reading `self.__base.constraints` (the pydantic `ConstraintCollection`
    kept in sync by MN5's write-through) via
    `model_dump(by_alias=True, exclude_none=True)`, instead of the live
    legacy `ConstraintTable.to_yaml_data()["constraints"]` -- the same
    `_BASE_SERIALIZE_ONLY_KEYS` flip RN8 did for `Register`. This MUST NOT
    change the encoded shape: same camelCase on-disk keys
    (`fixedAddress`/`alignment`/`fixedSize` -- distinct from the
    `fixedAddress`/`alignmentMemoryUnits`/`fixedSizeMemoryUnits` item-access
    keys `module["constraints"][...]` uses; `ConstraintCollection`'s pydantic
    field aliases carry the on-disk names), same plain-int values, no
    extra/missing keys, and the whole map still round-trips byte-identically
    through save/load. `module["constraints"]` (item access) is unchanged --
    still the live `ConstraintTable`.
    """

    def test_module_constraints_round_trip_byte_identical(self, tmp_path):
        this_map = RegisterMap()
        this_map.memory.address_bits = 32
        this_map.memory.base_address = 0
        this_map.memory.memory_unit_bits = 8

        module1 = this_map.add_module("m1")
        module1["constraints"]["fixedAddress"] = 0x100
        module1["constraints"]["alignmentMemoryUnits"] = 4
        module1["constraints"]["fixedSizeMemoryUnits"] = 16

        # The live legacy table is untouched by MN6 (live-collaborator rule)
        # -- its own encoding is the pre-MN6 expected shape to pin against.
        legacy_encoded_constraints = module1["constraints"].to_yaml_data()[
            "constraints"
        ]
        assert legacy_encoded_constraints == {
            "fixedAddress": 0x100,
            "alignment": 4,
            "fixedSize": 16,
        }

        first_path = tmp_path / "first.yml"
        save(str(first_path), this_map)
        first_encoded = this_map.to_yaml_data()
        first_loaded = load(str(first_path))

        first_module_yaml = first_encoded["registermap"]["modules"][0]["module"]
        assert first_module_yaml["constraints"] == legacy_encoded_constraints
        for value in first_module_yaml["constraints"].values():
            assert isinstance(value, int)

        # Loaded module's own live constraints (item access) are unaffected.
        assert first_loaded["modules"]["m1"]["constraints"].to_yaml_data()[
            "constraints"
        ] == {
            "fixedAddress": 0x100,
            "alignment": 4,
            "fixedSize": 16,
        }

        # Second round trip: still byte-identical after reload.
        second_path = tmp_path / "second.yml"
        save(str(second_path), first_loaded)
        second_encoded = first_loaded.to_yaml_data()
        second_module_yaml = second_encoded["registermap"]["modules"][0][
            "module"
        ]

        assert (
            second_module_yaml["constraints"]
            == first_module_yaml["constraints"]
        )
        assert second_module_yaml["constraints"] == legacy_encoded_constraints


class TestModuleRegistersSerializedRepresentation:
    """MN8 (specs/system/004-io-model-migration/) guard: `Module`'s
    `__encode_core_parameters` now serializes the `registers` YAML key from
    the pydantic `ModuleData.registers` snapshot (kept fresh by MN7's
    write-through / `__mirror_registers_to_base`) via a per-register
    two-mode `model_dump` (python mode for `bit_fields`, to preserve the
    `HexInt` subclass on `resetValue`; json mode for `bit_map`, to
    stringify `StructuredName`/`BitRangeData`) plus a merge of the live
    `_address`/`_size_memory_units` computed properties -- instead of the
    live legacy `RegisterInstance.to_yaml_data()` per register. This MUST
    NOT change the encoded shape: a multi-module, multi-register map must
    serialize byte-identically to what the untouched legacy
    `RegisterInstance.to_yaml_data()` produces for each register, exercising
    every branch the MN8 rewrite touches -- a non-trivial `resetValue`
    (HexInt-as-hex, not decimal), a non-default `mode`, the `bitmap` list
    (stringified `destinationId`/`destination`/`source`), a real
    `structuredName` from the normal `RegisterMap`/module flow, and register
    order within a module.
    """

    def test_module_registers_round_trip_byte_identical(self, tmp_path):
        this_map = RegisterMap()
        this_map.memory.address_bits = 32
        this_map.memory.base_address = 0
        this_map.memory.memory_unit_bits = 8

        module1 = this_map.add_module("m1")
        register1a = module1.add_register("r1a")
        field1a = register1a.add_field("f1", [3, 0])
        # Non-trivial resetValue -- must dump as HexInt (hex), not a plain
        # decimal int, the regression class MN8 had to avoid reintroducing.
        field1a["resetValue"] = 10
        register1b = module1.add_register("r1b")
        # Non-default mode, to catch Modes enum -> str conversion.
        register1b["mode"] = "ro"
        register1b.add_field("f2", [7, 0], (7, 0))

        module2 = this_map.add_module("m2")
        register2a = module2.add_register("r2a")
        register2a.add_field("f3", [1, 0])
        register2b = module2.add_register("r2b")
        register2b.add_field("f4", [2, 0])

        # The live legacy per-register encoder is untouched by MN8 (MN8 only
        # changed how Module assembles the "registers" list, not
        # RegisterInstance/Register.to_yaml_data themselves) -- its own
        # encoding is the pre-MN8 expected shape to pin against, the same
        # technique MN6's own precedent test uses for constraints. RM6 adds
        # _address and _size_memory_units computed keys at the module level
        # during to_yaml_data.
        expected_registers_m1 = [
            register1a.to_yaml_data(),
            register1b.to_yaml_data(),
        ]
        expected_registers_m2 = [
            register2a.to_yaml_data(),
            register2b.to_yaml_data(),
        ]

        # Strip empty userDefined dicts (specs/system/004-io-model-migration/
        # RM6: user_defined defaults to {}, never None, so exclude_none=True
        # never omits it on its own -- register encode path now strips it
        # explicitly when empty)
        for register_list in [expected_registers_m1, expected_registers_m2]:
            for register_entry in register_list:
                register_dict = register_entry["register"]
                if register_dict.get("userDefined") == {}:
                    del register_dict["userDefined"]
                for field_entry in register_dict.get("bitFields", []):
                    field_dict = field_entry["field"]
                    if field_dict.get("userDefined") == {}:
                        del field_dict["userDefined"]

        # Inject computed keys that Module.to_yaml_data adds
        for register_entry, live_register in zip(
            expected_registers_m1, [register1a, register1b]
        ):
            register_entry["register"]["_address"] = live_register.start_address
            register_entry["register"]["_size_memory_units"] = (
                live_register.size_memory_units
            )
        for register_entry, live_register in zip(
            expected_registers_m2, [register2a, register2b]
        ):
            register_entry["register"]["_address"] = live_register.start_address
            register_entry["register"]["_size_memory_units"] = (
                live_register.size_memory_units
            )

        encoded = this_map.to_yaml_data()
        modules_yaml = encoded["registermap"]["modules"]
        module1_yaml = next(
            entry["module"]
            for entry in modules_yaml
            if entry["module"]["name"] == "m1"
        )
        module2_yaml = next(
            entry["module"]
            for entry in modules_yaml
            if entry["module"]["name"] == "m2"
        )

        assert module1_yaml["registers"] == expected_registers_m1
        assert module2_yaml["registers"] == expected_registers_m2

        # Register order within a module is preserved (YAML list order).
        assert [
            entry["register"]["name"] for entry in module1_yaml["registers"]
        ] == ["r1a", "r1b"]
        assert [
            entry["register"]["name"] for entry in module2_yaml["registers"]
        ] == ["r2a", "r2b"]

        # resetValue on f1 -- the HexInt-preserving branch. A regression to
        # plain int would still equal 10 here but dump as decimal below.
        f1_yaml = module1_yaml["registers"][0]["register"]["bitFields"][0][
            "field"
        ]
        assert f1_yaml["name"] == "f1"
        assert f1_yaml["resetValue"] == 10

        # Non-default mode -- the Modes enum -> str conversion branch.
        r1b_yaml = module1_yaml["registers"][1]["register"]
        assert r1b_yaml["mode"] == "ro"
        assert isinstance(r1b_yaml["mode"], str)

        # bitmap entries -- the json-mode stringification branch. Values
        # must be plain strings (StructuredName/BitRangeData stringified),
        # not the objects themselves.
        bitmap_entry = module1_yaml["registers"][0]["register"]["bitmap"][0]
        assert isinstance(bitmap_entry["destinationId"], str)
        assert isinstance(bitmap_entry["destination"], str)
        assert isinstance(bitmap_entry["source"], str)

        # structuredName -- the manual str(...) conversion branch, a real
        # token from the normal RegisterMap/module/add_register flow, not a
        # bare Register().
        assert register1a.structured_name is not None
        assert module1_yaml["registers"][0]["register"][
            "structuredName"
        ] == str(register1a.structured_name)

        # Full YAML dump -> safe_load round trip, proving the structure
        # survives real YAML serialization (not just the Python dict
        # shape). The dumped text must carry the hex literal "0xa", not the
        # decimal "10" -- the concrete on-disk symptom of the HexInt
        # regression class this test guards against.
        dumped_text = yaml.dump(encoded)
        assert "0xa" in dumped_text
        assert "resetValue: 10\n" not in dumped_text

        reloaded_data = yaml.safe_load(dumped_text)
        reloaded_module1 = next(
            entry["module"]
            for entry in reloaded_data["registermap"]["modules"]
            if entry["module"]["name"] == "m1"
        )
        assert [
            entry["register"]["name"] for entry in reloaded_module1["registers"]
        ] == ["r1a", "r1b"]
        assert (
            reloaded_module1["registers"][0]["register"]["bitFields"][0][
                "field"
            ]["resetValue"]
            == 10
        )
        assert reloaded_module1["registers"][1]["register"]["mode"] == "ro"

        # And genuinely round-trippable through the real public API, not
        # just yaml.safe_load -- save/load via the file-based entry points,
        # confirming save() (which also runs the changed encode path)
        # reproduces the same values.
        saved_path = tmp_path / "map.yml"
        save(str(saved_path), this_map)
        loaded_map = load(str(saved_path))

        assert (
            loaded_map["modules"]["m1"]["registers"]["r1a"]["fields"]["f1"][
                "resetValue"
            ]
            == 10
        )
        assert loaded_map["modules"]["m1"]["registers"]["r1b"]["mode"] == "ro"
        assert list(loaded_map["modules"]["m1"]["registers"].keys()) == [
            "r1a",
            "r1b",
        ]
        assert list(loaded_map["modules"]["m2"]["registers"].keys()) == [
            "r2a",
            "r2b",
        ]


class TestRegisterMapByteIdenticalRoundTrip:
    """Slice RM1 (specs/system/004-io-model-migration/) guard: RM1 makes
    `core.RegisterMap` wrap a private `io_model.RegisterMap` as `__base` and
    adds new decode-side side effects to `RegisterMap.from_yaml_data` --
    str-guarded `description`/`summary` write-through in the
    `acquire_description`/`acquire_summary` closures, plus a
    `__base.memory_space` re-wire in `acquire_memory_space`. RM1 is a
    write-only mirror: `to_yaml_data` still reads the legacy `Parameter`
    dict, so a whole register-map fixture must still round-trip
    byte-identically through the RM1-changed decode/encode path. Mirrors the
    MN6/MN8 `second_encoded == first_encoded` precedent, one level up at the
    whole-map `registermap` dict.
    """

    def test_pre_006_fixture_round_trips_byte_identical(self):
        # The first decode/encode canonicalises the hand-written fixture
        # (structured_name backfill etc.). RM1's decode-side side effects all
        # fire here -- the fixture carries a map-level `description`/`summary`
        # (both str, so the write-through runs) and a `memory_space` block.
        canonical_encoded = RegisterMap.from_yaml_data(
            yaml.safe_load(_PRE_006_YAML_FIXTURE)
        ).to_yaml_data()

        # Fixture guard: the canonical form really does carry the map-level
        # description/summary the RM1 write-through mirrors.
        assert canonical_encoded["registermap"]["description"] == ""
        assert canonical_encoded["registermap"]["summary"] == ""

        re_encoded = RegisterMap.from_yaml_data(
            canonical_encoded
        ).to_yaml_data()

        assert re_encoded == canonical_encoded


class TestFieldParentSerializedRepresentation:
    """Slice B8 (sub-task 3.4) guard: the byte-identical YAML value the
    encode path emits for a field's `parent` key, across the three
    distinct field-parent situations. B8 moves this value's source from a
    fresh recompute off the live parent register (in
    `Field.__encode_core_parameters`) to `FieldData.parent` kept fresh by a
    recompute-fresh mirror -- it MUST NOT change any of these encodings.
    This test passes on the pre-B8 code and pins the existing behaviour.

    The three cases:
      (a) a local field on a register that HAS a `structured_name` -- the
          normal whole-map case; a whole `RegisterMap` assigns every
          module/register/field a `structured_name`, so `parent` is the
          register's `structured_name` token.
      (b) a local field on a register that does NOT have a
          `structured_name`. Unreachable as a whole-map case (a whole-map
          round trip always assigns/backfills structured names), so it is
          exercised at the lowest level that still runs
          `Register.to_yaml_data` / `Register.from_yaml_data`: a bare
          `Register(MemoryConfiguration(), SetCollection())` with an added
          local field, round-tripped on its own. `parent` falls back to
          the register's `canonical_id`.
      (c) a global (module-level) field -- `parent` is omitted from the
          field's YAML entirely.
    """

    def test_parent_encoding_is_byte_identical_across_the_three_cases(
        self, tmp_path
    ):
        # --- cases (a) and (c): whole-map round trip -----------------------
        this_map = RegisterMap()
        module1 = this_map.add_module("myModule")
        register1 = module1.add_register("myRegister")
        register1.add_field("myLocalField", [3, 0])
        register1.add_field("myGlobalField", [7, 4], is_global=True)

        # The whole map gives every register/field a structured_name.
        assert str(register1.structured_name) == "m0.r0"

        map_path = tmp_path / "map.yml"
        save(str(map_path), this_map)
        reloaded_map = load(str(map_path))

        map_yaml = this_map.to_yaml_data()
        local_field_yaml = _field_yaml(map_yaml, "myLocalField")
        global_field_yaml = _field_yaml(map_yaml, "myGlobalField")

        # (a) local field on a structured-named register -> the register's
        # structured_name string, literally "m0.r0".
        assert local_field_yaml["parent"] == "m0.r0"

        # (c) global field -> no `parent` key at all.
        assert "parent" not in global_field_yaml

        # Round trip preserves the linkage.
        reloaded_register = reloaded_map["modules"]["myModule"]["registers"][
            "myRegister"
        ]
        assert (
            reloaded_map.to_yaml_data()["registermap"]["modules"][0]["module"][
                "registers"
            ][0]["register"]["bitFields"][0]["field"]["parent"]
            == "m0.r0"
        )
        assert (
            reloaded_register["fields"]["myLocalField"].parent.structured_name
            == reloaded_register.structured_name
        )

        # --- case (b): bare register, round-tripped on its own ------------
        # A whole RegisterMap round trip always assigns (or backfills) a
        # structured_name for every register, so "local field on a register
        # with no structured_name" cannot be produced at whole-map level.
        # Drop to the Register class boundary, which still exercises the
        # real to_yaml_data / from_yaml_data encode+decode.
        bare_register = Register(MemoryConfiguration(), SetCollection())
        bare_register["name"] = "reg0"
        bare_register.add_field("myField", [0, 4], (4, 8))

        assert bare_register.structured_name is None
        assert bare_register.canonical_id == "reg0"

        bare_yaml = bare_register.to_yaml_data()
        bare_field_yaml = bare_yaml["register"]["bitFields"][0]["field"]

        # (b) local field on a register with no structured_name -> the
        # register's canonical_id string, literally "reg0".
        assert bare_field_yaml["parent"] == "reg0"

        # Round trip on its own, and re-encode: still "reg0".
        decoded_register = Register.from_yaml_data(
            bare_yaml, MemoryConfiguration(), SetCollection()
        )
        re_encoded_field_yaml = decoded_register.to_yaml_data()["register"][
            "bitFields"
        ][0]["field"]
        assert re_encoded_field_yaml["parent"] == "reg0"


# Based on `_PRE_006_YAML_FIXTURE` above, with the top-level `registermap`
# block's `description: ''` and `summary: ''` lines removed (keeps memory
# config + one realistic module, whose own description/summary stay set).
_REGISTERMAP_OMITS_DESCRIPTION_SUMMARY_FIXTURE = """
registermap:
  memory_space:
    addressBits: null
    baseAddress: 0
    memoryUnitBits: 8
    pageSizeMemoryUnits: null
  modules:
  - module:
      _address: 0
      _spanMemoryUnits: 1
      constraints: {}
      description: ''
      instances: 1
      name: myModule
      registers:
      - register:
          _address: 0
          _size_memory_units: 1
          bitFields:
          - field:
              description: ''
              name: myField
              parent: myModule.myRegister
              resetValue: 0x0
              size: 4
              summary: ''
          bitmap:
          - destination: '[0:3]'
            destinationId: myModule.myRegister.myField
            source: '[0:3]'
          constraints: {}
          description: ''
          global: false
          mode: rw
          name: myRegister
          public: true
          summary: ''
      summary: ''
"""


class TestRegisterMapOmittedScalarsNormalizeOnRoundTrip:
    """Slice RM3a (specs/system/004-io-model-migration/), §6 user sign-off: a
    register map whose top-level optional `description`/`summary` keys are
    absent on disk previously re-serialized them as `null` (the legacy
    `Parameter` held `None`). After RM3a flips the top-level scalar reads to
    the pydantic `io_model.RegisterMap` backing model, they normalize to `""`
    -- the model default (`DEFAULT_EMPTY_TEXT`). Same on-disk shape change the
    RN4/MN4 precedent already sanctioned, one level up.
    """

    def test_omitted_registermap_description_summary_serialize_empty_string(
        self, tmp_path
    ):
        # specs/system/004-io-model-migration/ RM3a
        fixture_path = tmp_path / "omitted.yml"
        fixture_path.write_text(_REGISTERMAP_OMITS_DESCRIPTION_SUMMARY_FIXTURE)

        loaded_map = load(str(fixture_path))

        assert loaded_map["description"] == ""
        assert loaded_map["summary"] == ""

        resaved_path = tmp_path / "resaved.yml"
        save(str(resaved_path), loaded_map)
        reencoded = loaded_map.to_yaml_data()["registermap"]

        assert reencoded["description"] == ""
        assert reencoded["summary"] == ""

        # The normalized shape is stable on reload.
        reloaded_map = load(str(resaved_path))
        assert reloaded_map["description"] == ""
        assert reloaded_map["summary"] == ""
