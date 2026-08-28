# Design: `io_model` Pydantic Migration

Status: Approved (retroactive, describes an ongoing migration — update "migration status"
below as it progresses)
Implements: `requirements.md` in this directory

## Summary

`core/io_model/` defines the target pydantic data model. Migration proceeds class-by-class: a
`core/elements/` (or `core/`) class that used to own its data directly in a `Parameter`
dict instead constructs and holds a private `io_model` instance, and rewrites its public
properties to delegate to it. Callers see no difference. The reference implementation of this
pattern is `core/memory/_configuration.py`.

## Affected components

| Component | Role |
|---|---|
| `registermap/core/io_model/registermap.py` | pydantic `RegisterMap` — top-level document model |
| `registermap/core/io_model/memory.py` | pydantic `MemoryConfiguration` |
| `registermap/core/io_model/module.py` | pydantic `ModuleEncapsulation` |
| `registermap/core/io_model/register.py` | pydantic `Register` |
| `registermap/core/io_model/field.py` | pydantic `Field` |
| `registermap/core/io_model/bitmap.py` | pydantic `BitMap` |
| `registermap/core/io_model/constraints.py` | pydantic constraint model(s) |
| `registermap/core/io_model/_default_values.py`, `_names.py` | shared defaults / naming helpers for the pydantic models |
| `registermap/core/memory/_configuration.py` | reference example of a migrated wrapper class (`MemoryConfiguration` wrapping `io_model.MemoryConfiguration` as `MemoryConfigurationBase`) |

## Domain model changes

This spec *is* the description of how domain model changes should be made from now on
(constitution.md §4): new fields go into `core/io_model/` first.

## Wrapping pattern (reference: `core/memory/_configuration.py`)

```python
from ..io_model import MemoryConfiguration as MemoryConfigurationBase


class MemoryConfiguration(
    AddressObservedElement, SizeObservedElement, yaml.Export, yaml.Import
):
    __base: MemoryConfigurationBase  # real source of truth

    def __init__(self):
        super().__init__()
        self.__base = MemoryConfigurationBase()
        ...

    @property
    def address_bits(self):
        return self.__base.address_bits  # delegates to the pydantic model
```

The wrapper class:

1. Keeps its existing base classes (`AddressObservedElement`, `SizeObservedElement`,
   `yaml.Export`/`yaml.Import`) so it still participates in the Observer/Observable
   propagation mechanism ([[001-domain-model-and-propagation]]) and legacy YAML mixins exactly
   as before.
2. Holds the pydantic model as a private attribute (`__base`); callers use
   the wrapper's own property API. For the `Field` migration a read-only
   accessor (`Field.data`, returning `__base`) is additionally exposed so
   the delegation is observable and testable through a public interface
   rather than private-name poking; it is read-only — mutating it would
   bypass the legacy storage.
3. Computes any derived/cached values (e.g. `__maximum_memory_address`) in the wrapper based
   on the pydantic model's validated fields, rather than duplicating validation logic.
4. Leaves the wrapper's own `from_yaml_data`/`to_yaml_data` in place but comments them as
   obsolete once the pydantic model's own serialization fully covers the same shape
   (`_configuration.py:311,321`) — they are not deleted immediately, since other code/tests
   may still call them during the transition.

## Migration status (update as classes move)

As of this writing:

- **Migrated (wraps `io_model`)**: `core/memory/_configuration.py`'s `MemoryConfiguration`.
- **Partially migrated**: `core/elements/field/_field.py`'s `Field` now constructs a private
  `FieldData` as `__base` (slice B1) and its `description`/`summary`/`name` parameters write
  through to it via `__setitem__` + `__write_through_to_base` + the YAML decode paths; YAML
  output stays byte-identical and error types preserved. `__base`'s `structured_name` is
  `None` until the owning Register/RegisterMap calls `_assign_structured_name`, which fills it
  (the caller assigns the real name — never baked in at construction). `resetValue`/`size`
  write through `__base` too, and `FieldData` now carries a `model_validator` enforcing
  `reset_value <= 2**size - 1` (non-negative both). **Intentional compat tightening (user-approved,
  B3):** two maps the legacy path silently tolerated now reject with `ConfigurationError` at the
  `Field` boundary — shrinking `size` below an existing `resetValue`, and YAML-decode of an
  over-capacity `resetValue` (legacy issued no error in either case). `parent`, `global`, and
  local/global conversion still live in the legacy `Parameter` dict / element state — later
  slices migrate them, keeping the `memory/_configuration.py` reference pattern.
- **strict legacy YAML decode (`description`/`summary` non-str)** — **B5, user-approved**: the legacy
  decode silently round-tripped a non-string `description`/`summary` (e.g. `description: 42`); it now raises
  `ConfigurationError` at the `Field` boundary (guards added in `acquire_description`/`acquire_summary`),
  mirroring B3's approved tightening.
- **scalar read-flip (B6)** — `Field`'s five scalar core parameters (`name`/`description`/`summary`/
  `reset_value`/`size`) now read from `FieldData` everywhere (at `__getitem__`, `core_parameters`,
  `canonical_id`, `size_bits`, `to_yaml_data`). **YAML-shape note, B6 (user-facing):** a decoded field that
  OMITS the optional `description`/`summary` key previously serialized `null` for it; it now normalizes to
  `""` (the FieldData default), since `__base` is a typed `str`. This is a deliberate compat-surface
  tightening in the same approved B3/B5 family — flagged here per constitution §6. `parent`/`global`/
  user params/bit_map reads remain legacy.
- **Register slice RN1**: `Register` builds a private pydantic `RegisterData` as `__base` (public
  read-only `register.data`), mirrors `description`/`summary` write-through (str-guarded, no strict
  hardening — mirroring Field's B1), and syncs the caller-assigned `structured_name` via
  `_assign_structured_name` (`RegisterData.structured_name` is now `OptionalStructuredName`, default
  `None`, matching the Field correction). `name` is seeded as the placeholder `"unassigned"` (legacy
  `Register`'s `name` starts `None`; that split is intended until a later name write-through +
  read-flip slice) and `constraints`/`bit_fields`/`bit_map` are inert snapshots until their own
  slices. Recommended next order (architecture reviewer): RN2 `name`, RN3 `mode`/`public`/`is_global`,
  RN4 scalar read-flip (may re-normalize some YAML like Field B6 — flag per §6), RN5 constraints,
  RN6 bit_fields/bit_map.
- **Register slice RN2**: `name` joins `description`/`summary` in the Register write-through
  (`register["name"] = ...` and the YAML `acquire_name` decode both mirror str-guarded onto
  `__base.name`; reads/`canonical_id` stay legacy). Also fixed: RN1's test file was accidentally
  committed as `test_register_data_py` (no `.py` extension, so pytest never collected its 4 tests);
  renamed to `test_register_data.py` so RN1+RN2 are all exercised.
- **Register slice RN3** (user-approved Modes alignment): `io_model.Modes` redefined from `r/w/rw` to
  the legacy `ModeParameter` vocabulary (`ro/rw/wo/w1c/w0c`) so the model accepts/serializes every
  real register mode; `Register` mirrors `mode` (coerced via `Modes(...)`, membership-guarded on
  decode) and `public` (`bool` guard → `__base.is_public`). `global`/`is_global` is deliberately
  NOT mirrored (legacy `GlobalParameter` is derived/read-only — its setter asserts).
- **Register slice RN4** (scalar read-flip): `description`/`summary`/`mode`/`public` now READ from
  `RegisterData.__base` at `__getitem__`, `core_parameters`, and `__encode_core_parameters`
  (serialized in place; `Modes` emitted as `.value` so yaml doesn't hit the object representer).
  `name` is deliberately NOT flipped (legacy default `None` vs required `RegisterData.name` —
  split from RN1 persists; closed later by RN9), and `global`/`constraints`/`fields`/user params
  stay legacy.
  **YAML-shape note, RN4 (§6, B6-family tightening):** a decoded register whose optional
  `description`/`summary` were omitted previously serialized `null`; now normalizes to `""`.
  Likewise a legacy-tolerated junk `mode` value (outside the vocabulary) previously round-tripped
  verbatim; it now reads/emits the `""`-family default `"rw"`. Valid maps are unaffected.
  RN5 constraints / RN6 bit_fields/bit_map next (their `__base` snapshots are inert until then —
  write-through must land BEFORE flipping those reads).
- **Register slice RN5** (constraints write-through): `ConstraintTable` gains a generic
  `constraints_change_notifier` `Observable` (fired on `__setitem__`/`__delitem__`/load, distinct
  from the per-key address/size notifiers); a new `ConstraintsChangeObserver`
  (`core/observer/_constraints.py`) lets `Register` re-mirror its live constraint table onto
  `RegisterData.__base.constraints` (`review_constraints_change`, built from
  `table.to_yaml_data()["constraints"]` → `ConstraintCollection.model_validate`, pydantic
  `ValidationError`→`ConfigurationError`); `acquire_constraints` mirrors the initial load. This
  closes the "mutations bypass `Register.__setitem__`" gap the live-table path created. RN6
  advisory (architecture reviewer): wire the same notifier+mirror into `Module`/`Field` as their
  pydantic backings land, and consider a `to_constraint_collection()` helper to avoid the YAML
  round-trip as the conversion surface.
- **Register slice RN6** (bit_fields write-through, partial): `Register` gains
  `__mirror_bit_fields_to_base`, called after `add_field` and after the YAML `acquire_fields` load
  path, rebuilding `RegisterData.__base.bit_fields` from the live field set — each `Field`'s public
  `data` (a `FieldData`) wrapped in a `FieldEncapsulation`. No read-path change yet
  (`register["fields"]`/encode still legacy). `bit_map` mirroring is not part of this slice — until
  it lands, `RegisterData.bit_map` stays an inert snapshot.
- **Register slice RN7** (bit_map write-through, partial): `Register` gains
  `__mirror_bit_map_to_base`, rebuilding `RegisterData.__base.bit_map` (a `BitMapCollection`) from
  the live `BitMap` (`self.__bit_map.interval_map`), wired at both `map_bits` call sites:
  `create_new_field` (direct `add_field`) and `__create_field_to_register_mapping` (covers
  `link_to_existing_global_field`/`link_to_existing_local_field` and the YAML-load
  `acquire_bit_map` path). `io_model/_bitmap.py`'s `BitMapData.destination_id` gained a
  `pydantic.Field(alias="destinationId")` + `populate_by_name=True` (merged onto the existing
  `use_attribute_docstrings=True`), matching the `ConstraintCollection` aliasing precedent so
  `BitMapData` can validate the legacy YAML dict shape — no on-disk YAML shape change
  (`model_dump()` default stays `by_alias=False`). **Known limitation (partial snapshot, same
  pattern as RN6's `bit_fields`, not a B3/B5/B6-style compat tightening):** only bit_map entries
  whose destination already has a `structured_name` are mirrored; entries whose destination still
  falls back to `canonical_id` (pre-structured-name legacy data, or any field on a register/module
  lacking a `structured_name` — e.g. a bare `Register(MemoryConfiguration(), SetCollection())` with
  no parent module, a pattern this test suite uses widely) are silently skipped, not raised for.
  `RegisterData.bit_map` therefore stays incomplete for any register/field predating full
  `structured_name` assignment until a future slice closes the gap. RN7 follow-up gap
  (architecture reviewer, not addressed this slice): `RegisterInstance`
  (`core/elements/register/_instance.py`, what `Module.add_register` returns) has no `.data`
  forwarding accessor, so `RegisterData.bit_map` (and the rest of `RegisterData`) is currently
  unreachable from a `RegisterMap`/`Module`-level consumer — only reachable via the internal,
  unwrapped `Register` — worth tracking before a future slice builds a feature that expects to
  read the mirror through the public `RegisterInstance` API.
- **Register slice RN8** (constraints read-flip + `RegisterInstance.data`): `Register.core_parameters`/
  `__encode_core_parameters` now read `"constraints"` from `RegisterData.__base.constraints` (kept
  accurate by RN5's write-through), via a NEW, separate `_BASE_SERIALIZE_ONLY_KEYS` dict deliberately
  NOT merged into `_BASE_READ_KEYS`. `__getitem__("constraints")` is deliberately left legacy — it
  still returns the live `ConstraintTable` object, because `RegisterInstance`'s constraint notifiers
  call `.address_change_notifier.add_observer(...)`/`.apply_address_constraints(...)` on it and tests
  do `register["constraints"]["fixedAddress"] = x` item-assignment, neither of which a static pydantic
  snapshot supports. General rule this establishes: a key backing a live, Observer-participating
  collaborator object stays on the legacy `__getitem__` path; only the serialize/introspect surface
  moves. YAML output verified byte-identical — `ConstraintCollection`'s aliases match
  `ConstraintTable.to_yaml_data()`'s legacy keys by construction, and both now dump via the same
  `model_dump(by_alias=True, exclude_none=True)` call, confirmed by the full `tests/ci/integration`
  suite staying green. **`bit_fields`/"fields" reads investigated and explicitly NOT flipped**
  (deferred, same posture as RN6/RN7's bit_map): `FieldEncapsulation`/`FieldData` has a real YAML-shape
  incompatibility with legacy `Field.to_yaml_data()`, not a B3/B5/B6-style normalization — (1)
  `FieldData.reset_value` is a plain `int`, legacy always wraps it `HexInt(...)` for hex output; (2)
  `FieldData.parent` is a full `OptionalStructuredName` object with no equivalent of legacy's fallback
  to a plain `canonical_id` string for a parent register lacking a `structured_name`; (3) legacy omits
  the `"parent"` key entirely for global fields, which a naive `model_dump()` wouldn't replicate without
  `exclude_none=True` matching exactly. Stays fully legacy (`__getitem__`, `core_parameters`, YAML)
  until a future slice reconciles `FieldData`'s serialization with the legacy shape. **`bit_map` reads
  also remain NOT flipped**, per RN7's still-open partial-snapshot limitation (entries falling back to
  `canonical_id` are silently skipped from the mirror) — unsafe to flip until that gap closes or every
  field is guaranteed a `structured_name` before mirroring is consulted. **Part B:** `RegisterInstance`
  (`core/elements/register/_instance.py`) gains a `data` property forwarding to the wrapped
  `Register.data`, matching the file's existing `bit_map`/`canonical_id`/`structured_name` delegation
  style (docstring repeats the read-only/bypasses-write-through caveat) — closes RN7's own follow-up
  gap: `RegisterInstance`, what `Module.add_register` actually returns, previously had no way to reach
  `RegisterData` at all. Forward-looking note for `Module`'s eventual migration: generalize the
  "live-collaborator-object key stays on `__getitem__`; only serialize/introspect moves" split into the
  "Wrapping pattern" section above — `Module` will likely hit the same shape wrapping a `ConstraintTable`/
  `BitMap`/similar object.
- **Register slice RN9** (`name` model fix + read-flip, closing RN1's gap): `RegisterData.name`
  changed from a required `str` with placeholder default `"unassigned"` to `typing.Optional[str] =
  None`, matching legacy `Register`'s own `None` default (`Register.__init__` now constructs
  `RegisterData(name=None, ...)`); `Field`'s equivalent (`FieldData.name: str = "unassigned"`) was
  checked as a possible reusable pattern but doesn't apply — Field's own legacy default really is
  `"unassigned"`, so only `RegisterData` had the mismatch. This is a pure model-semantics correction,
  not a compat tightening (legacy default was already `None`), so no user approval was needed unlike
  the B3/B5/B6 precedent. `name` then joins `_BASE_READ_KEYS`, so `__getitem__`, `core_parameters`,
  and `__encode_core_parameters`/`to_yaml_data` read it from `__base`; `canonical_id` (which reads
  `__base.name` directly, not via `_BASE_READ_KEYS`) is flipped too, in both its parent-module and
  no-parent-module branches. `__setitem__` write-through and the YAML `acquire_name` decode mirror
  (both from RN2) are unchanged. YAML output verified byte-identical — `acquire_name` already requires
  the key, so there's no RN4-style omitted-key normalization — confirmed by the full
  `tests/ci/integration` suite staying green. Closes RN1's `name` gap entirely: write-through (RN2) +
  correct model default + read-flip (both RN9) put `name` on the same fully-migrated footing as
  `description`/`summary`/`mode`/`public`.
- **Register slice RN10** (bit_map structured_name gap closed): `BitMapData.destination_id`
  (`core/io_model/_bitmap.py`) widened from a required `StructuredName` to `typing.Union[StructuredName,
  str]`, validated by a `pydantic.PlainValidator` (`_coerce_destination_id`) rather than relying on
  pydantic's smart-union member-fallback — `StructuredName.__init__` raises a bare `RuntimeError` (not
  `ValueError`) for a non-matching string, which aborts smart-union dispatch instead of trying the next
  member, so the fallback is done explicitly (try `StructuredName(value)`, catch `RuntimeError`, else
  keep the plain string). `BitMapData.create()`'s `target` parameter is now typed
  `typing.Union[StructuredName, str]` to match. `Register.__mirror_bit_map_to_base` (RN7) no longer
  skips a destination lacking a `structured_name`; it now falls back to `destination.canonical_id`
  (always available via the `MapElement` protocol), so `RegisterData.bit_map` is a complete snapshot
  regardless of whether the owning module/register/field chain has been assigned structured names yet.
  This closes RN7's own follow-up gap and unblocks a future `bit_map` read-flip slice — `register["bit_map"]`/
  `to_yaml_data` are still legacy this slice, matching RN6/RN8's precedent of separating write-through
  from read-flip. `FieldData.parent`'s equivalent gap (`core/io_model/_field.py`, flagged in RN8) is
  narrower in scope (a single `Optional[StructuredName]` field, not a collection) and was intentionally
  left untouched — the same `PlainValidator` pattern applies there directly if a future slice needs it,
  but doing so wasn't necessary to close RN10.
- **Field slice B7** (`FieldData` serialization reconciliation, closing RN8's `bit_fields`/`fields`
  blocker): two of the three gaps RN8 flagged as blocking a `bit_fields`/`fields` read-flip are closed.
  (1) `FieldData.parent` (`core/io_model/_field.py`) widened from `OptionalStructuredName` to
  `typing.Union[StructuredName, str, None]`, reusing RN10's `PlainValidator` pattern exactly
  (`_coerce_parent`, wrapping the existing `field_parent` invariant check for real `StructuredName`
  values, falling back to the plain canonical_id string on `StructuredName`'s `RuntimeError`) — so a
  local field's parent whose register hasn't been assigned a `structured_name` yet no longer has no
  representation at all. (2) `FieldData.reset_value` gained a `@pydantic.field_serializer` wrapping the
  value in `HexInt` (imported from `export/io/yaml/parameters/encode.py`, the same module
  `core/elements/field/_field.py` already imports it from — `core/` importing from `export/` for this
  purpose is established precedent, not a new layering violation) on every `model_dump()`, matching
  legacy `Field.__encode_core_parameters`'s always-hex-wrapped `resetValue` so a future read-flip
  doesn't silently renormalize hex output to decimal (a B6-family YAML-shape concern, but this one has
  no matching legacy YAML string to begin with — hex was already the only shape). The serializer's
  Python-level return type is annotated `int`, not `HexInt`, only because pydantic can't build a core
  schema for a bare `int` subclass lacking `__get_pydantic_core_schema__`; the runtime-returned object
  is still a real `HexInt`, so a subsequent `yaml.dump` still hits its custom representer. (3) The third
  RN8-flagged gap — legacy omits the `"parent"` key entirely for global fields, `model_dump()` doesn't
  by default — needed no model change: `parent`/`structured_name` already default/fall through to
  `None`, so any call site doing `model_dump(exclude_none=True)` already matches (verified by a new
  regression test; no production change). `bit_fields`/`fields` reads are still legacy this slice — B7
  is model-capability work only, the same "capability slice before read-flip slice" split RN6/RN7
  established for `Register`; a future slice can now flip `Register`'s `bit_fields`/`"fields"` read path
  the way RN8 flipped `constraints`.
- **Register slice RN11** (`bit_fields`/`"fields"` read-flip, closing RN8's blocker): `core_parameters`
  and `__encode_core_parameters`/`to_yaml_data()` now read a register's fields from
  `RegisterData.bit_fields`, not the legacy `BitFieldsParameter`/live `Field` dict — the last of the
  three `Register` collection keys (`constraints` RN8, `bit_map` capability-only RN7/RN10, now `fields`)
  to get a read-flip. `__getitem__("fields")` deliberately stays legacy, joining `"constraints"`
  in `_BASE_SERIALIZE_ONLY_KEYS` (a `core_parameters`-only flip) rather than `_BASE_READ_KEYS`:
  `export/base/register.py` calls `register["fields"]` expecting the live `Field`-object dict
  (`.values()`/`.items()`), the same "live collaborator object" reasoning RN8 established for
  `constraints`. `__encode_core_parameters`'s YAML-shape handling needed a dedicated branch rather than
  reusing `_BASE_SERIALIZE_ONLY_KEYS`'s generic one: the on-disk top-level key is `"bitFields"`
  (`BitFieldsParameter.__parameter_name`), not `"fields"` (the internal `__core_data` key), and the base
  value is `typing.List[FieldEncapsulation]`, not a single pydantic model with a `.model_dump()` to call
  — each item is dumped individually instead (`{"bitFields": [encapsulation.model_dump(by_alias=True,
  exclude_none=True) for encapsulation in self.__base.bit_fields]}`), reproducing
  `BitFieldsParameter.to_yaml_data()`'s exact shape (a list of `{"field": {...}}` dicts).
  **Correctness fix required to make the flip safe, discovered while implementing this slice (not
  itself a compat tightening):** `Register.__mirror_bit_fields_to_base` (RN6) used to wrap each field's
  `.data` verbatim, but `FieldData.parent`'s own write-through (`core/elements/field/_field.py`'s
  `record_parent`/`convert_to_local`) only fires from the YAML-decode/`convert_to_local` paths, and only
  when the parent register already has a `structured_name` at that moment — plain `add_field` (the
  common construction path) never touches it at all, leaving `field.data.parent` `None` indefinitely.
  Legacy `Field.__encode_core_parameters` was never affected by this because it computes `parent`
  fresh at encode time straight from the live `self.__parent_register` (structured_name if assigned,
  else canonical_id), entirely decoupled from `FieldData.parent`'s own mirror state. `__mirror_bit_fields_to_base`
  now does the same recomputation (`field.parent.structured_name` if not `None` else
  `field.parent.canonical_id`, skipped for global fields via `field["global"]`) via
  `field.data.model_copy(update={"parent": ...})` before wrapping in `FieldEncapsulation` — the same
  "recompute fresh at mirror time, don't trust a possibly-stale write-through" fix RN10 applied to
  `bit_map`. **Residual B7 gap fixed in the same slice:** `FieldData.model_dump()`'s default `"python"`
  mode left `parent`/`structured_name` as raw `StructuredName` objects (needed to keep `reset_value`'s
  `HexInt` wrapping intact — `"json"` mode strips both the `HexInt` subclass and the `StructuredName`
  object, so neither mode alone reproduces legacy's plain-string-always shape); both fields gained their
  own `@pydantic.field_serializer` (`_serialize_parent`/`_serialize_structured_name`, both `str(value) if
  value is not None else None`) so `"python"`-mode `model_dump()` now matches legacy's own explicit
  `str(...)` calls at encode time. YAML output verified byte-identical by the full `tests/ci/integration`
  suite staying green, including `TestStructuredNameCutoverTokens`'s literal `"m0.r0"`/`destinationId`
  assertions. `Register`'s three collection-shaped keys (`constraints`, `bit_map`, `fields`) are now all
  either fully read-flipped (`constraints` RN8, `fields` RN11) or capability-complete pending a future
  read-flip (`bit_map`, blocked only by needing the same care with `__getitem__`'s live-object split
  RN8/RN11 established, not by any remaining model gap after RN10).
- **`io_model` schema exists** for `RegisterMap`, `MemoryConfiguration`, `ModuleEncapsulation`,
  `Register`, `Field`, `BitMap` — but not every corresponding `core/elements/` class has
  been switched to wrap it yet. Check `core/elements/{module,register,field}/*.py` for
  whether a given class still owns its data directly in a `Parameter` dict (not yet migrated)
  or holds a private `io_model`-derived `__base` (migrated) before assuming either state.

## API surface

Unchanged per-class public API before/after migration (Goal 2 / FR-5). No CLI or YAML format
change.

## Alternatives considered

**Rewriting `core/elements/` wholesale against `io_model` in one change** was not
chosen: given the size of `core/elements/` and its test surface, a single large rewrite
would be high-risk and hard to review incrementally, and would block on migrating every
constraint/export consumer simultaneously. The wrapper-per-class approach lets each migration
be reviewed, tested, and shipped independently.

## Export impact

None directly — `export/` consumes `core/elements/` objects' resolved public properties
regardless of whether the underlying class has been migrated to wrap `io_model` yet.

## Test plan

Each migrated class keeps its existing `tests/ci/unit/...` suite passing unchanged (proving
the property API is unaffected), plus new tests directly against the `io_model` pydantic model
itself (validation errors, field defaults) as it's introduced. Round-trip YAML tests in
`tests/ci/integration/` catch any serialization-shape drift introduced by a migration.

## Open questions / risks

- Tracking which classes are migrated vs. legacy currently relies on reading the code
  (`__base`/wrapped-model presence) rather than a single checklist — consider adding a
  "migration status" note to this design.md's table above as each class moves, so it doesn't
  require re-deriving from scratch each time.