# Design: `io_model` Pydantic Migration

Status: Approved (retroactive, describes an ongoing migration — update "migration status"
below as it progresses)
Implements: `requirements.md` in this directory

Migration status as of 2026-09-12: **complete.** `MemoryConfiguration`, `Field`, `Register`,
`Module`, and top-level `RegisterMap` are all fully migrated; RN14/MN10 (gated on RM5) and
B11 (gated on RM5) are marked superseded-by-RM7 rather than executed standalone, since RM7
deleted the code they would have obsolete-marked. `RegisterMap.from_yaml_data`'s own
`acquire_*` chain and the RM5.1 shim's normalize-then-reparse step are both retired (**Group
RM5 complete**, RM5.0-RM5.6, including RM5.6's final §6 consolidation audit and the
missing-`name` regression it found and fixed). **Group UD complete — slices UD0, UD1, UD2, UD3
all landed** (`userDefined` model field + `load()` sweep, plus the `Field`/`Register`/`Module`
encode mirrors) and the mirrors reach disk for real as of **RM6** (encode via `model_dump`,
which also absorbed the cancelled RM3b and fixed a `memory_space` null-serialization
regression it introduced). **MN11 landed** (`Module.instances` decode fix — the shipped fix
diverged from the design's original hypothesis, see its Group M bullet). **RM7 landed**
(retired the legacy YAML layer outright across `MemoryConfiguration`/the `Parameter`
subclasses/`BitMap`/`Field`/`Register`/`RegisterInstance`/`Module`/`ConstraintTable`; see the
"### End state (RM7, all slices landed)" subsection below and RM7's own "## Migration status"
bullet for the full batch-by-batch account). **Migration complete — Groups F, R, M, RM, and UD
all landed; no remaining slices.** The forward plan (now fully executed) is in "## Remaining
migration slices" below — added and reviewed
(`spec-reviewer` + `architecture-reviewer`, two rounds) and user-approved 2026-08-29;
`tasks.md` in this directory implements it. Group UD as a whole spec-reviewed; §6 sign-off for
UD0 granted 2026-09-10, restated for UD3 in that slice's own bullet. Per-slice detail is in the
"## Migration status" log further down.

## Summary

`core/io_model/` defines the target pydantic data model. Migration proceeds class-by-class: a
`core/elements/` (or `core/`) class that used to own its data directly in a `Parameter`
dict instead constructs and holds a private `io_model` instance, and rewrites its public
properties to delegate to it. Callers see no difference. The reference implementation of this
pattern is `core/memory/_configuration.py`.

## Affected components

| Component | Role |
|---|---|
| `registermap/core/io_model/_registermap.py` | pydantic `RegisterMap` — top-level document model |
| `registermap/core/io_model/memory.py` | pydantic `MemoryConfiguration` |
| `registermap/core/io_model/_module.py` | pydantic `ModuleEncapsulation` |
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
   obsolete once the pydantic model's own serialization fully covers the same shape — they are
   not deleted immediately, since other code/tests may still call them during the transition.
   This describes each slice's own DURING-migration step, not the final state: RM7 later
   deleted every one of these methods outright once nothing called them any more (including
   `MemoryConfiguration`'s own, which this section originally cited by line number — that
   citation is removed since the lines it pointed at no longer contain those methods). See the
   "### End state (RM7, all slices landed)" subsection immediately below for what actually
   shipped.

### End state (RM7, all slices landed)

The migration reaches completion with RM7's retirement of the legacy layer. For the keys backed by live-collaborator objects (`constraints`, `bit_map`, `fields`, `registers`, `modules` at their respective class levels), the pattern achieves steady state:

- **One source of truth:** a single pydantic `__base` model (`FieldData`, `RegisterData`, `ModuleData`, `io_model.RegisterMap`) is the authoritative store, constructed on element creation and mutated in place as needed.
- **Legacy `__getitem__` unchanged for live objects:** a bare `element["constraints"]` / `element["fields"]` / `element["bit_map"]` / `element["registers"]` / `map["modules"]` still returns the live object (the `ConstraintTable`, `Field` dict, `BitMap`, `RegisterInstance` dict, `Module` dict) because `export/` and internal observer wiring require them. This is not a parallel independent storage — the live object *is* constructed/refreshed from `__base` on load and on demand (via property getters like `Module.data`, `RegisterInstance.data`, which call their own mirror-refresh methods before returning `__base`).
- **Serialization reads from `__base`:** `to_yaml_data()` encode paths (now deleted — see below) previously called per-element `__encode_*` chains; RM6 replaced those with a single whole-tree `model_dump(by_alias=True, exclude_none=True)` call that reads every collection value from `__base` directly. The serialized YAML shape is byte-identical to legacy because `__base.model_dump(by_alias=True)` uses the same camelCase aliases legacy encoder keys used by construction.
- **Legacy `from_yaml_data`/`to_yaml_data` deleted for all but `RegisterMap` and the narrow `ConstraintTable`/`BitRange` carve-outs:** Classes that used to implement both directions (`Field`, `Register`, `RegisterInstance`, `Module`) are now single-direction or gone entirely. `RegisterMap.from_yaml_data`/`to_yaml_data` (`core/_registermap.py`) remain the documented entry points — the sole pair implementing `yaml.Export` + `yaml.Import`. `ConstraintTable` and `BitRange` (`core/constraints/_constraint_table.py`, `core/bits/_bitrange.py`) each keep only `to_yaml_data` (their `yaml.Export` base remains), because the legacy encode path for constraints calls them by name from `Module`/`Register`'s own `review_constraints_change` observer-driven methods (RN5-era write-through mirrors), and bit-ranges similarly survive via `Register.__mirror_bit_map_to_base` — neither path is subsumed into the top-level `model_dump` the way the six element classes' methods were.

**Two forward-looking notes, worth triggering on in a future slice:**

- `yaml.Export`/`yaml.Import`'s two-mixin ABC split (`export/io/yaml/abstract.py`) now serves exactly one class (`RegisterMap`) for the `Import` half. Defensible to keep (it documents/enforces that a full-document class implements both directions), but if `RegisterMap` itself ever gets wrapped in a pydantic `io_model.RegisterMap`-backed decode path (following the same pattern the other classes went through), `yaml.Import` could become fully dead — the decode path would be pydantic all the way and no longer need the `Import` mixin.
- `ConstraintTable.to_yaml_data`'s two direct call sites (the constraints-mirror code in `Module.review_constraints_change` and `Register.review_constraints_change`) are the last surviving "call a live collaborator's own serialization method by name" pattern in the codebase. This is expected to remain the shape unless/until a future slice gives `ConstraintCollection` (the pydantic model) first-class ownership of constraints serialization at the `Module`/`Register` level, but per AGENTS.md's note that `ConstraintTable`'s Observer-based behavior has no pydantic equivalent, this would require solving that architectural tension first.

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
  by default — needed no *serialization* change: `model_dump(exclude_none=True)` drops a `None`
  `parent`. **Correction (architecture review of the forward plan, 2026-08):** this bullet
  originally also claimed `parent` "already defaults to `None`". It does not — `FieldData.parent`
  is a required field with no `= None` (unlike `structured_name`), so `FieldData(...)` without
  `parent` and `model_validate` of a legacy global-field dict both raise `ValidationError`. This
  is harmless while field construction goes through `Field.__init__` (which always passes
  `parent=None`), but it blocks RM0/RM5's `model_validate`-first approach — see Group F slice
  **B7.6**. `bit_fields`/`fields` reads are still legacy this slice — B7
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
- **Field slice B7.5** (mirror-freshness fix — first application of the 4th governing pattern in
  "## Remaining migration slices"): `Register.core_parameters` and `Register.__encode_core_parameters`
  now call `__mirror_bit_fields_to_base()` before reading `self.__base` for the `fields` key.
  `__mirror_bit_fields_to_base` (RN6) previously ran only at `add_field` / YAML-decode time, but
  `Field._commit_base` reassigns a fresh `FieldData` on every `size`/`reset_value` write, so RN11's
  `fields` serialize-flip could emit the stale pre-mutation snapshot (e.g. `add_field("f", …)` then
  `f["size"] = …` then `register.to_yaml_data()` served the old size). The observer-driven
  alternative is rejected in the design (`Field` exposes no field-data-changed notifier).
  `__mirror_bit_map_to_base` is deliberately NOT re-run here — `bit_map` isn't serialize-flipped
  until RN12, which adds its own encode-time re-run. Regression tests: `test_register_data.py`'s
  `TestRegisterDelegatesToRegisterData::test_bit_fields_refresh_when_field_size_mutated_after_add`
  and `tests/ci/integration/test_yaml_io.py::TestFieldSizeMutationAfterSaveRoundTrip`.
  **Known residual gap, NOT closed by B7.5** (a genuine `load → mutate field size → save` still
  serializes the stale size): a separate pre-existing decode bug in `Register.__decode_register`'s
  `acquire_user_defined_parameters`. Closed by slice **B7.5-followup (1b)** — see its bullet below
  for the mechanism, fix, and the `Module`/`RegisterMap` audit outcome.
  Architecture review also noted the B7.5 hook makes `Register.core_parameters` (a documented pure
  view) reassign `self.__base.bit_fields` as a side effect of every access — acceptable at current
  scale (only tests call it; RM6 supersedes both hooks with a whole-tree recursive re-mirror).
- **Field slice B7.5-followup (1b)** (decode phantom-capture fix): `Register.__decode_register`'s
  `acquire_user_defined_parameters` phantom-captured the serialize-only on-disk keys
  `bitFields`/`bitmap`/`structuredName`/`nextFieldIndex` as user-defined parameters — each IS
  consumed by an `acquire_*` helper, but the parsed value lands outside `__core_data` under the
  on-disk key (in `__core_data["fields"]`, or on `__bit_map`/`__structured_name`/`__next_field_index`),
  so the `name not in self.__core_data` guard missed it. `__encode_user_parameters` +
  `to_yaml_data`'s `.update()` then re-emitted the stale load-time `bitFields` dict over the
  freshly-mirrored core one — so `from_yaml_data` → `field["size"] = N` → `to_yaml_data()`
  serialized the old size. This is the residual gap B7.5's bullet flagged. Fix: new module-level
  `_PHANTOM_USER_PARAM_ON_DISK_KEYS` frozenset in `_register.py`; `acquire_user_defined_parameters`
  excludes those keys. Coupling note (for future slice authors): the 4 key names are also emitted
  as bare literals at the encode sites (`__encode_core_parameters`'s `bitFields` branch, the
  `structuredName`/`nextFieldIndex` append block, `BitMap.to_yaml_data`). RN12 (`bit_map`
  serialize-flip) / RN13 (`next_field_index` persistence) / B8 (`parent`) route their key through
  `__base` but do not change the on-disk key names, so the frozenset stays valid; any NEW
  serialize-only on-disk key a later slice adds must be added to this frozenset too. §6 note: a
  saved map with a user parameter literally named `bitFields`/`bitmap`/`structuredName`/
  `nextFieldIndex` will now have it silently dropped on decode — such a map was already broken
  (phantom-capture → stale-overwrite collision) and these are effectively reserved serialization
  keys, so this is acceptable. 1b.3 audit outcome: `Module`
  (`core/elements/module/_module.py:608`) has the byte-identical `acquire_user_defined_parameters`
  shape and phantom-captures `structuredName`/`nextRegisterIndex` the same way — DEFERRED to slice
  MN9 (`next_register_index` persistence) / MN7-MN8 (registers-collection serialize-flip), which
  rework Module's exact decode/encode path and add the encode-time re-mirror + round-trip tests
  that would cover it; fixing it in isolation now would need a Module-specific regression test for
  a bug with no trigger in any current flow (a module's `structured_name` is immutable
  post-assignment and nothing does load→add_register→re-save today). The top-level `RegisterMap`
  (`core/_registermap.py`) has NO `acquire_user_defined_parameters` at all — only targeted
  `acquire_*` closures — so there is nothing to audit or fix there; earlier design/tasks
  references to doing this "in RM2" are moot.
- **Field slice B7.6** (sub-model required-field audit for the legacy-omit case — prerequisite
  for RM0/RM5): `FieldData.parent` (`core/io_model/_field.py`) gained an explicit `= None`
  default. In pydantic v2 a `None`-in-union type is NOT an implicit default, so
  `FieldData(name=…, reset_value=…, size=…)` with `parent` omitted, and
  `FieldData.model_validate(<legacy global-field dict, no "parent" key>)`, both raised
  `ValidationError: parent Field required` — the exact case blocking RM0/RM5's
  `model_validate`-first decode of real saved documents (the legacy encoder omits `parent`
  entirely for global fields: `Field.__encode_core_parameters` only appends it for non-global
  fields). The `PlainValidator(_coerce_parent)`, the `_serialize_parent` field_serializer, and
  the `field_parent` invariant check are unchanged; `structured_name` already defaulted to
  `None`. This resolves the correction in the **Field slice B7** bullet above. No existing
  validation is weakened: `Field.__init__` and `Field._commit_base` always pass `parent=`
  explicitly, and the "a local field must have a parent register" rule lives in
  `Field.__decode_field`'s `record_parent` (raises `ParseError` when
  `parent_register is None`), not in `FieldData`.
  This `= None` default is safe only while the encode path ignores `FieldData.parent` —
  `Field.__encode_core_parameters` recomputes `parent` fresh from the live `__parent_register`
  today. Slice B8, which flips the serialized representation to read `FieldData.parent`,
  inherits an ambiguity: `parent is None` will then mean either "genuinely global" or "local
  field whose recompute-fresh mirror never fired" (the `add_field` gap in the RN11 bullet).
  B8 must add a positive consistency check — `parent is None` iff `structured_name` is
  module-global-field-shaped (i.e. `.register is None`) — so a never-fired mirror can't
  silently serialize a local field as global; a required `parent` would NOT have caught this,
  since every live construction path passes `parent=` explicitly. **The check must also handle
  `structured_name is None`** (architecture review of B7.6): the legacy encoder omits
  `structuredName` for an unmigrated field (`Field.__encode_core_parameters` only appends it
  once assigned), so the shape test is undefined there — B8 either skips the check when
  `structured_name is None`, or uses the encode-time-assertion variant keyed off the live
  `__parent_register` instead of the model. Related, lower severity: while B7.6's `= None`
  default is in place but B8's guard is not, `model_validate` of a hand-corrupted local-field
  dict that omits `parent` loads as global instead of raising — unreachable today (legacy
  decode still goes through `record_parent`'s `ParseError`), closed by B8 before RM5 makes
  `model_validate` the decode path. The single-required-field
  encapsulation wrappers (`FieldEncapsulation` / `RegisterEncapsulation` /
  `ModuleEncapsulation`) are intentionally not guarded: legacy always emits their
  `{key: {...}}` shape, so there is no legacy-omit case.
  **Audit of the other sub-models against what the legacy encoder can actually omit (2.3): no
  further model change needed.** `MemoryConfiguration` (all four fields have defaults),
  `ConstraintCollection` (all three default `None`; legacy emits `constraints: {}` when empty),
  `RegisterData` (`constraints`/`bit_fields`/`bit_map` have no default, but
  `Register.__encode_core_parameters` *always* emits `constraints: {}` / `bitFields: []` /
  `bitmap: []`), and `BitMapData` (`destination_id`/`destination`/`source` all required, but a
  legacy bitmap entry always carries all three — no legacy-omit case) each already
  `model_validate` their minimal legacy shape. Regression-guard tests added for all four
  (`tests/ci/unit/core/io_model/test_{memory,constraints,register,bitmap}.py`) so a future
  required-field addition can't silently break loading real saved documents. `ModuleData` /
  `io_model.RegisterMap` are audited in MN0b, where they get their aliases + `Optional`
  corrections. Full unit + integration suite green (981).
- **Field slice B8** (`Field.parent` serialize-flip): `Field.__encode_core_parameters`
  (`core/elements/field/_field.py`) no longer recomputes the emitted `parent` YAML value
  fresh from the live `self.__parent_register`; it reads `self.__base.parent`
  (`FieldData.parent`), kept accurate by a new recompute-fresh mirror
  `Field.__mirror_parent_to_base` — `str(parent.structured_name)` if the live parent
  register has one, else the parent's `canonical_id`, else `None` for a global field (the
  same computation `Register.__mirror_bit_fields_to_base` does and the legacy encoder did
  inline). Emitted string is byte-identical for all three cases: local field on a
  structured-named register → `structured_name`; local field on a bare register (no
  `structured_name`) → `canonical_id`; global field → `parent` key omitted entirely
  (`self.__base.parent is None`). `Field.parent` the *property* is unchanged — still returns
  the live `__parent_register` object (live-collaborator rule), pinned by
  `test_field_data.py::TestFieldParentSerializeFlip::test_parent_property_returns_live_register_object`.
  Byte-identical YAML verified by `tests/ci/integration/test_yaml_io.py::TestFieldParentSerializedRepresentation`
  (all three cases) and the full integration suite incl. `TestStructuredNameCutoverTokens`;
  988 unit+integration green.
  - **Mirror call sites.** Beyond the three the forward-plan bullet named (`record_parent`,
    `convert_to_local`, `convert_to_global`, each replacing the partial B4 mirror), the
    mirror also fires from `Field.__init__` (so `field.data.parent` is correct right after
    `Register.add_field` constructs `Field(parent=self)`, including the bare-register path
    where `_assign_structured_name` never fires) and from `Field._assign_structured_name`
    (the parent register may have just gained its own `structured_name`), and is re-run at
    encode time in `__encode_core_parameters` (the B7.5 "mirror freshness is the mirror's
    job" pattern). The encode-time re-run alone is sufficient for *serialization*
    correctness; the mutation-site calls exist so `field.data.parent` is observably fresh
    between mutations (required by the B8 tests), consistent with the scalar keys'
    per-`__setitem__` write-through.
  - **Consistency-check variant chosen: encode-time check keyed off the live
    `__parent_register`, raising `ConfigurationError`.** Not a `FieldData` `model_validator`
    (it can't see the live parent register); not a bare `assert` (stripped under `python
    -O`, and this guard prevents silently serializing a local field as global — a §6
    corruption). In `__encode_core_parameters`, after the encode-time mirror:
    `if (self.__base.parent is None) != (self.__parent_register is None): raise
    ConfigurationError(...)`. This handles the `structured_name is None` (unmigrated field)
    case the B7.6 bullet flagged, because it never consults the model's `structured_name`.
    With the encode-time mirror re-run immediately preceding it, the check is
    belt-and-suspenders — it can only trip on a future regression where the mirror diverges
    from parent-register truth. New (unreachable-in-practice) error-contract surface:
    `Field.to_yaml_data()` can now raise `ConfigurationError`, propagating through
    `Register`/`RegisterMap.to_yaml_data` → `save()`. RM6 (which deletes the `__encode_*`
    chain) must re-home this guard into its recursive re-mirror step.
  - **Duplicated recompute — deferred.** `Register.__mirror_bit_fields_to_base`
    (`core/elements/register/_register.py`) still recomputes `parent` independently (now
    textually identical to `Field.__mirror_parent_to_base` — both normalized this slice to
    store a plain `str`); kept because it must stay correct for `register.to_yaml_data()`
    after a parent `canonical_id` change without the field itself being encoded. Its
    RN11-era rationale comment (which wrongly claimed `add_field` never populates
    `FieldData.parent`) was corrected. Consolidating the two (Field owns the computation,
    Register delegates) is deferred to RN12 or a dedicated cleanup slice; pinning tests
    exist on both sides so re-divergence is caught.
  - **`__mirror_parent_to_base` kept name-mangled** for consistency with its
    `__mirror_bit_fields_to_base` / `__mirror_bit_map_to_base` siblings. RM6's recursive
    whole-tree re-mirror (driven from `RegisterMap`/`Module`) will need cross-class access —
    rename all three to single-underscore then (the `_assign_structured_name` precedent).
- **Field slice B9** (`global` stays derived — doc + test only, no production code): a field's
  `global` flag is intentionally NOT migrated to `FieldData`. `GlobalParameter`
  (`core/elements/field/_parameters.py`) is a read-only *derived view* — its `.value` is a
  getter-only `@property` (no setter at all; assignment raises `AttributeError`) that
  recomputes `element.parent is None` on every read, so it flips correctly as
  `convert_to_local` / `convert_to_global` re-point the live `Field.__parent_register`
  linkage. `FieldData` (`core/io_model/_field.py`) has no `global` field and deliberately must
  not get one: a global field is identified by `parent is None` plus a
  `module_global_field`-shaped `structured_name`, not a stored boolean. Same rationale as
  `Register.is_global` (RN3), whose legacy `GlobalParameter.value` setter is a hard
  `assert False` and which is likewise not mirrored onto `RegisterData`. The invariant that
  keeps the derived `global` view consistent with the serialized `parent`-omission is B8's
  encode-time check `(FieldData.parent is None) != (Field.__parent_register is None) →
  ConfigurationError` — effectively the guard a stored `global` boolean would otherwise need;
  RM6 must carry it into its recursive re-mirror step (per B8's own note).
  Guard test: `tests/ci/unit/core/elements/field/test_field_global_derived.py` (a single file
  dedicated to this non-migration decision — deliberately not split into `test_field_data.py`
  / `test_field_local_global_conversion.py` so the rationale stays in one place).
  `TestFieldGlobalIsDerivedFromLiveParentLinkage` pins the live-derivation tracking through
  conversions. `TestFieldDataHasNoGlobalField` pins the *schema decision*
  (`"global" not in FieldData.model_fields`) and that the production `Field.data` path never
  emits a `global` core key — the declared-field check is the real guard because `FieldData`'s
  `extra="allow"` (at the time of this slice; UD0 later moves to `extra="ignore"` +
  `userDefined:`) means an injected `global` key (`FieldData(**{"global": True})`) would be
  kept in `__pydantic_extra__` and round-tripped by `model_dump()`, not rejected. Same
  characterization-guard shape as the `*LegacyOmitGuard` classes
  (`tests/ci/unit/core/io_model/test_{bitmap,memory,register,constraints}.py`); passes on
  first run — no red-green.
- **Field slice B10** (user-defined parameters — cross-link only, no code, no test): `Field`'s
  arbitrary user-defined YAML parameters (any non-core, non-`_`-prefixed key, preserved
  verbatim as a generic `Parameter` in `Field.__user_data`) stay on the legacy `Parameter`
  dict for now. `FieldData` carries `model_config = ConfigDict(extra="allow")` (via `006` task
  14) and the wiring was cross-linked to `specs/features/completed/012-io-model-user-defined-parameters/`.
  **SUPERSEDED 2026-09-10 by Group UD (UD0–UD3).** `004` now owns user-param handling: a
  declared `userDefined:` sub-member replaces `extra="allow"` (UD0 reverses the `006` task-14
  flag), and per-class encode mirrors (UD1–UD3) replace the deferred wiring. RM5's prerequisite
  is now "Group UD landed", not "012 complete". This bullet stands as the historical record of
  the deferral it made; the live plan is the Group UD design bullets.
- **Register slice RN12** (`bit_map` serialize-flip): `Register.core_parameters` and
  `Register.__encode_core_parameters` / `to_yaml_data()` now source the `bitmap` YAML key from
  `RegisterData.bit_map` (a `List[BitMapData]`, kept accurate by `__mirror_bit_map_to_base`,
  RN7/RN10) instead of `self.__bit_map.to_yaml_data()` off the live `BitMap`. `Register.bit_map`
  the *property* is unchanged — still returns the live `BitMap` other code calls `map_bits()` on
  (live-collaborator rule, RN8). `core_parameters` gains a `bitmap` key it did not emit before
  (it is not a `__core_data` key); `test_register.py::test_default_core_parameters_property`
  updated for it.
  - **Not added to `_BASE_SERIALIZE_ONLY_KEYS`** (diverges from the forward-plan bullet's /
    tasks.md 7.2's literal wording — all three reviewers flagged it). That dict is only consulted
    as `if key in _BASE_SERIALIZE_ONLY_KEYS` while iterating `self.__core_data`; unlike
    `constraints` (RN8) and `fields` (RN11), `bit_map`/`bitmap` is not a `__core_data` key, so an
    entry would be dead code and would mislead the MN6/MN8 authors who copy this structure. The
    flip is delivered by two dedicated explicit branches in `core_parameters` /
    `__encode_core_parameters`, with a comment above `_BASE_SERIALIZE_ONLY_KEYS` recording why the
    RN8/RN11 dict pattern deliberately stops here. The RN8-established rule ("only the
    serialize/introspect surface moves; `__getitem__`/property stays legacy") is unchanged — only
    the mechanism differs.
  - **Encode-time mirror re-run** (B7.5 "mirror freshness is the mirror's job"): both
    `core_parameters` and `__encode_core_parameters` now call `self.__mirror_bit_map_to_base()`
    before reading `self.__base`, alongside B7.5's existing `__mirror_bit_fields_to_base()` call.
    The two mirrors are independent and idempotent — each rebuilds its list wholesale from live
    state (`self.__core_data["fields"]` / `self.__bit_map.interval_map`), order-insensitive, no
    double-append on repeat calls. RM6's recursive whole-tree re-mirror must cover `bit_map` too
    (with `bit_fields`; `constraints` needs none — it is observer-driven write-through via RN5).
  - **`model_dump(mode="json", ...)`** for the `bitmap` branch, vs RN11's python-mode dump for
    `bitFields`. RN11 needs python mode to keep `FieldData.reset_value`'s `HexInt` wrapping;
    `BitMapData` carries no such type, and python mode would leave `destination_id` as a
    `StructuredName` and `destination`/`source` as `BitRangeData` objects. `mode="json"` yields
    the plain-string shape legacy `BitMap.to_yaml_data()` emits (`{'destinationId': <str>,
    'destination': '[a:b]', 'source': '[c:d]'}`). General rule for the remaining collection slices
    (MN8, RM2, RM6): json mode unless the sub-model carries a type that only survives python mode.
    RM6's single tree-wide `model_dump` will have to reconcile this python-vs-json split across
    `FieldData` and `BitMapData` (field_serializers on every sub-model, or json mode + HexInt
    formatting moved elsewhere) — a latent RM6 decision this slice enlarges.
  - Byte-identical YAML verified for all three cases: structured-named register with a local-field
    bitmap entry, a bare `Register()` (canonical_id fallback — `destinationId` is e.g.
    `"None.myField"`, the `else destination.canonical_id` branch both paths take), and an empty
    bitmap (`bitmap: []`). `yaml.dump`'s default `sort_keys=True` means the per-entry key-order
    difference (`BitMapData`: `destinationId, destination, source`; legacy: `source, destination,
    destinationId`) never reaches disk. Full `tests/ci/unit tests/ci/integration` green (996)
    incl. `TestStructuredNameCutoverTokens`; `make -C tests/ci/export/yaml all` clean.
- **Register slice RN13** (`next_field_index` counter persistence — a **capability slice**,
  mirror-before-flip, same posture as RN5/RN6/RN10, NOT a broken-round-trip fix): the legacy
  `nextFieldIndex` serialize/decode round-trip already worked (`__encode_core_parameters` emits
  `parameter("nextFieldIndex", self.__next_field_index)`; `acquire_next_field_index` reads it
  back). What was missing: `RegisterData.next_field_index` (pydantic field, alias `nextFieldIndex`,
  default `0`) was never updated from the register's real `self.__next_field_index` counter, so
  `register.data.next_field_index` stayed stale at `0` while the real counter advanced — a gap
  RM6's `model_dump` encode cutover would otherwise inherit. Fix: new private
  `Register.__mirror_next_field_index_to_base()` (write-through `self.__base.next_field_index =
  self.__next_field_index`, following the `__mirror_bit_fields_to_base` / `__mirror_bit_map_to_base`
  idiom), called at all three `self.__next_field_index =` write sites — `create_new_field()`,
  `backfill_field_structured_names()`, `acquire_next_field_index.record_value()` — and re-run at
  encode time in `core_parameters` / `__encode_core_parameters` alongside the existing bit_fields /
  bit_map re-runs. The encode-time re-runs are **defensive symmetry only** (one consistent hook for
  RM6's recursive whole-tree re-mirror to fold in), not a B7.5-style freshness fix: unlike
  `Field._commit_base`, nothing reassigns `self.__base`, `self.__next_field_index` is a plain int
  wholly owned by `Register`, and all three write sites mirror — so there is no staleness vector.
  **Legacy serialize path unchanged this slice:** `__encode_core_parameters` still encodes
  `nextFieldIndex` from the raw `self.__next_field_index`; the serialize-flip to read
  `RegisterData.next_field_index` is deferred to RM6. No `_BASE_READ_KEYS` /
  `_BASE_SERIALIZE_ONLY_KEYS` entry added. YAML byte-identical (full `tests/ci/unit
  tests/ci/integration` green, 998, incl. `test_yaml_io.py` / `TestStructuredNameCutoverTokens`).
  **tasks.md 8.1 wording divergence:** the task text ("round-trip … index does not collide")
  describes a scenario that already PASSES via the legacy path; the honest RED used instead was a
  unit assertion that `register.data.next_field_index` equals the real counter after `add_field`
  and after a `from_yaml_data` decode
  (`test_register_data.py::TestNextFieldIndexMirroredToRegisterData`) — same imprecise-wording
  handling as RN12's 7.2 divergence. One of the three counters RM5 depends on (with MN9, RM4).
- **Module slice MN0a** (`io_model` module/registermap file rename — pure move, no behaviour
  change): `git mv` `io_model/module.py` -> `io_model/_module.py` and `io_model/registermap.py`
  -> `io_model/_registermap.py`, matching the one-rename-per-commit `io_model` convention set by
  `f8ea96b` (`register.py` -> `_register.py`) / `e820bc2` (`bitrange.py`). `io_model/__init__.py`
  now re-exports `ModuleData` / `ModuleEncapsulation` (from `._module`) and `ModuleCollection` /
  `RegisterMap` (from `._registermap`) alongside the existing `._register` re-exports; the bare
  name `RegisterMap` is kept (referenced as `io_model.RegisterMap` throughout — design MN0).
  Intra-package import in `_registermap.py` updated to `from ._module import ...`; the four old
  import statements (across 3 `tests/ci/unit/core/io_model/` test files) switched to importing
  through the `core.io_model` package. No `core/elements/` wrapper touched, no model semantics
  changed (MN0b does that). Full unit + integration suite green (998, unchanged — pure rename
  adds/removes no tests).
- **Module slice MN0b** (`ModuleData` / `io_model.RegisterMap` model-semantics — model-only, no
  `core/elements/` wrapper touched, `RegisterMap.load` untouched): applied the three Group M
  preamble corrections plus the legacy camelCase aliasing, mirroring the shipped `RegisterData`
  form in `io_model/_register.py`.
  - `ModuleData` fields changed: `name: str` -> `typing.Optional[str] = None` (legacy
    `Module.name` starts `None`); `structured_name: StructuredName` (required) ->
    `OptionalStructuredName = pydantic.Field(default=None, alias="structuredName")` (legacy
    `Module.__structured_name` starts `None`, filled later by `_assign_structured_name`);
    `instances: int` (required) -> `instances: int = 1` (matches legacy
    `Module.__default_number_instances`); `next_register_index: int = 0` ->
    `pydantic.Field(default=0, alias="nextRegisterIndex")`. Import widened to
    `from ._names import OptionalStructuredName, StructuredName` (`StructuredName` still used by
    `ModuleData.create`, which is unchanged — it always passes `structured_name=` explicitly).
  - `ModuleData.model_config`: `populate_by_name=True` merged onto the existing
    `ConfigDict(extra="allow")` (then kept for spec-012 user-param round-tripping; **UD0 later
    swaps `extra="allow"` → `extra="ignore"` and moves user params to a declared `userDefined:`
    field** — see Group UD).
  - `io_model.RegisterMap`: `next_module_global_field_index: int = 0` ->
    `pydantic.Field(default=0, alias="nextModuleGlobalFieldIndex")`; new
    `model_config = pydantic.ConfigDict(populate_by_name=True)` (the class had none).
    Deliberately no `extra="allow"` — top-level RegisterMap user-defined parameters are out of
    scope: `core/_registermap.py` has no `__user_data` (only `Module`/`Register`/`Field` do),
    so the map root never supported them. Group UD's `userDefined:` work is likewise scoped to
    those three sub-models, not the map root.
  - Aliases set: `structuredName`, `nextRegisterIndex` (`ModuleData`),
    `nextModuleGlobalFieldIndex` (`io_model.RegisterMap`).
  - `ModuleData.constraints` / `registers` audit outcome (B7.6-style): left REQUIRED, no
    default — legacy `Module.__encode_core_parameters` (`core/elements/module/_module.py`)
    always emits `constraints: {}` and `registers: []` even when empty (verified by executing
    `Module(MemoryConfiguration(), SetCollection()).to_yaml_data()`), same as `RegisterData`'s
    `constraints` / `bitFields` / `bitmap`. Covered by regression-guard test
    `test_module.py::TestModuleDataLegacyOmitGuard`, mirroring
    `test_register.py::TestRegisterDataLegacyOmitGuard`.
  - §6 (YAML compat): no serialized-output change. Nothing wraps these models in production
    yet (`io_model.RegisterMap` is called from zero production code; MN1+/RM6 wire them later).
    `model_dump()` default stays `by_alias=False` (snake_case, unchanged); the new aliases match
    the legacy camelCase on-disk keys by construction (the `ConstraintCollection` / `RegisterData`
    aliasing precedent), so no on-disk shape change when they are eventually wired.
  - Tests: 7 new `io_model` unit test methods in 4 new classes —
    `test_module.py::TestModuleDataLegacyKeyAlias` / `TestModuleDataOptionalFieldDefaults` /
    `TestModuleDataLegacyOmitGuard`, `test_registermap.py::TestRegisterMapLegacyKeyAlias`. Full
    unit + integration suite green (1005). `ruff` + `mypy` clean.
- **Module slice MN1**: `Module` builds a private pydantic `ModuleData` as `__base` (public
  read-only `module.data`) — a faithful port of the shipped `Register` slice RN1 / `Field` slice B1
  pattern to `Module` (`core/elements/module/_module.py`). `Module.__init__` constructs
  `self.__base: ModuleData` with all six mirror-relevant fields explicit — `name=None,
  structured_name=None, constraints=ConstraintCollection(), registers=[], description="",
  summary=""` — mirroring RN1's explicit `RegisterData(...)`; `instances` / `next_register_index`
  ride their MN0b defaults (RN1 likewise omits `next_field_index`). The new `module.data` property
  is read-only, docstring shape copied verbatim from `Field.data` / `Register.data`. Mirrored this
  slice: `description` / `summary` write-through in `__setitem__` (str-guarded `isinstance(value,
  str)`, matching RN1's guard exactly) and in the YAML decode helper `__decode_module`'s
  `acquire_description` / `acquire_summary` (str-guarded on `self.__core_data[key].value`, matching
  RN4's `acquire_*` form) — no strict hardening, a non-str legacy `description`/`summary` is left
  un-mirrored and round-trips on the legacy `Parameter` path (Field B1 / Register RN1 precedent).
  `structured_name` syncs via `_assign_structured_name` — `self.__base.structured_name = value`
  after the existing `self.__structured_name = value`, exactly RN1's addition to
  `Register._assign_structured_name`; works because MN0b made `ModuleData.structured_name`
  optional. Still inert this slice: `constraints` / `registers` / `instances` are empty/default
  `__base` snapshots — no observer wired, no write-through, never mutated (MN5-MN8 wire them).
  Reads unchanged: `__getitem__`, `canonical_id`, and the YAML encode path
  (`__encode_core_parameters` / `to_yaml_data`) still read the legacy `Parameter` dict; `__base`
  is a write-only sink this slice. MN4 flips scalar reads and there inherits the RN4/B6
  omitted-key `null`→`""` normalization (gated on §6 sign-off in MN4). YAML output byte-identical
  (encode path untouched); full `tests/ci/unit tests/ci/integration` green (1011); `ruff` + `mypy`
  clean. Tests: `tests/ci/unit/core/elements/module/test_module_data.py` —
  `TestModuleDelegatesToModuleData` (5 methods: construction defaults, description/summary
  write-through, structured_name sync, non-str-left-unmirrored) +
  `TestModuleDataPopulatedOnYamlDecode` (YAML round-trip populates `module.data`), mirroring
  `test_register_data.py::TestRegisterDelegatesToRegisterData`. Recommended next order: MN2 `name`
  write-through, MN3 `instances` write-through (int-guarded), MN4 scalar read-flip.
- **Module slice MN2** (`name` write-through): `name` joins `description`/`summary` in the
  `Module` write-through — `module["name"] = ...` (`__setitem__`, str-guarded
  `isinstance(value, str)`) and the YAML `__decode_module` `acquire_name` decode (str-guarded
  on `self.__core_data["name"].value`) both mirror onto `ModuleData.name`, which is
  `Optional[str] = None` (MN0b) so a str mirrors cleanly; a non-str legacy `name` is left
  un-mirrored on the legacy `Parameter` path (no strict hardening — Field B1 / Register
  RN1/RN2 precedent). Exact port of Register slice RN2. Reads stay legacy this slice:
  `__getitem__`, `canonical_id` (still reads `self.__core_data["name"].value`), and the YAML
  encode path (`__encode_core_parameters` / `to_yaml_data`) are unchanged — `__base.name` is a
  write-only sink until MN4 flips scalar reads. YAML output byte-identical (encode path
  untouched); full `tests/ci/unit tests/ci/integration` green (1013); `ruff` + `mypy` clean.
  Tests: `tests/ci/unit/core/elements/module/test_module_data.py` —
  `TestModuleDelegatesToModuleData::test_name_writes_through_to_base` +
  `TestModuleDataPopulatedOnYamlDecode::test_decoded_module_mirrors_name_to_module_data`.
  Recommended next order: MN3 `instances` write-through (int-guarded), MN4 scalar read-flip.
- **Module slice MN3** (`instances` write-through): `module["instances"] = N` (`__setitem__`)
  mirrors onto `ModuleData.instances` when `N` is an `int` and NOT a `bool` — `isinstance(True,
  int)` is `True` and `ModuleData` has no `validate_assignment`, so a bare `int`-guard would
  store a `bool` verbatim; the explicit `not isinstance(value, bool)` guard blocks it. Permissive
  (Field B3 precedent, not RN3's raising `mode`): a non-int legacy `instances` is left un-mirrored
  on the legacy `Parameter` path, no `ConfigurationError`. **No YAML-decode mirror this slice** —
  `__decode_module` has never had an `instances` handler (pre-existing: a saved `instances >= 2`
  silently collapses to `1` on load), and adding one surfaced a multi-instance-module
  load-realization crash — a decode handler that sets the count before element realization trips
  the `len(self.__element) == instances` assertion in `__recalculate_instance_start_addresses` —
  so it is deferred to its own slice. Reads stay legacy this slice
  (`__base.instances` is a write-only sink until MN4). YAML output byte-identical (encode path
  untouched); full `tests/ci/unit tests/ci/integration` green (1016 passed, 1 xfailed); `ruff` +
  `mypy` clean. Tests: `tests/ci/unit/core/elements/module/test_module_data.py` —
  `TestModuleDelegatesToModuleData::{test_instances_writes_through_to_base,
  test_bool_instances_left_unmirrored}` +
  `TestModuleDataPopulatedOnYamlDecode::test_decoded_module_does_not_yet_mirror_instances`;
  `tests/ci/integration/test_yaml_io.py::TestMultiInstanceModuleRoundTrip` (xfail(strict=True)
  pin on the deferred decode-side round-trip). Recommended next order: MN4 scalar read-flip
  (§6 sign-off on the `null` → `""` normalization).
  ***Superseded (MN11 and its follow-up bugfixes):** `Module.__setitem__` now raises `ConfigurationError` for a `bool`, non-`int`, or `< 1` `instances` before any write; `Module.__getitem__` reads `__base.instances` unconditionally (no legacy fallback); the `ModuleData` validator also rejects `bool`/non-`int` with `ConfigurationError` at YAML load, so load and set agree. `__read_instances` no longer exists, and decode is now `Module.from_data` (`__decode_module`/`acquire_instances` are gone). See the MN11 bullet. The permissive 'non-int left un-mirrored' rule described here no longer holds.*
- **Module slice MN4** (scalar read-flip): `description`/`summary`/`name` now READ from
  `ModuleData.__base` via a `_BASE_READ_KEYS` map at `__getitem__`, `canonical_id` (name), and
  `__encode_core_parameters`. `instances` reads from `__base` too but guarded — a non-`int`/`bool`
  legacy value was never mirrored (MN3), so `__read_instances` returns it from legacy storage
  (the existing `test_bool_instances_left_unmirrored` pins the bool case). **Hardening (user
  sign-off, diverges from RN4):** because the str reads are now unconditional, a non-str
  `description`/`summary`/`name` can no longer round-trip on the legacy path — `__setitem__` and
  the YAML decode (`acquire_str_scalar`, one shared nested helper) now raise
  `ConfigurationError("Module <key> must be a string, not <type>")`, matching Field B3's decode
  guard. RN4 instead let an out-of-type value silently normalize to the base default; **Register
  was aligned to raise in follow-up task 15.5:** `Register.__setitem__` now raises the same
  `ConfigurationError` for non-str `description`/`summary`/`name` (`name=None` allowed — Optional
  in `RegisterData`); YAML decode already raised `pydantic.ValidationError` via the io_model gate. **§6 (approved):**
  a decoded module that OMITS optional `description`/`summary` previously re-serialized `null`;
  the read-flip normalizes it to `""` (`DEFAULT_EMPTY_TEXT`). Valid maps unaffected. Full
  `tests/ci/unit tests/ci/integration` green (1028 passed, 1 xfailed); `ruff` + `mypy` clean.
  Tests: `test_module_data.py` — `TestModuleDelegatesToModuleData::{test_non_str_scalar_setitem_raises,
  test_scalar_read_flips_to_base, test_canonical_id_reads_name_from_base, test_instances_read_flips_to_base}`,
  `TestModuleDataPopulatedOnYamlDecode::{test_decode_non_str_scalar_raises,
  test_decode_omitted_description_summary_serialize_empty_string}`;
  `tests/ci/integration/test_yaml_io.py::TestModuleOmittedScalarsNormalizeOnRoundTrip`.
  Recommended next order: MN5 constraints write-through.
  ***Superseded (MN11 and its follow-up bugfixes):** `Module.__setitem__` now raises `ConfigurationError` for a `bool`, non-`int`, or `< 1` `instances` before any write; `Module.__getitem__` reads `__base.instances` unconditionally (no legacy fallback); the `ModuleData` validator also rejects `bool`/non-`int` with `ConfigurationError` at YAML load, so load and set agree. `__read_instances` no longer exists, and decode is now `Module.from_data` (`__decode_module`/`acquire_instances` are gone). See the MN11 bullet. The guarded `instances` read-flip described here was replaced by the unconditional read.*
- **Module slice MN5** (constraints write-through): reuses RN5's
  `ConstraintsChangeObserver` (`core/observer/_constraints.py`, no new observer type),
  attached to the module's `ConstraintTable`'s `constraints_change_notifier` in
  `__register_constraint_notifiers` (alongside the existing address/size observers), so any
  add/remove/load mutation of the live table re-mirrors onto `ModuleData.__base.constraints`
  via a new `review_constraints_change` (`table.to_yaml_data()["constraints"]` ->
  `ConstraintCollection.model_validate`, pydantic `ValidationError` -> `ConfigurationError`,
  RN5's exact shape). The YAML `acquire_constraints` load path bypasses `__setitem__`, so it
  now calls `review_constraints_change()` explicitly after re-registering notifiers, matching
  RN5's `Register` precedent. No read-path change yet -- `module["constraints"]` still returns
  the live `ConstraintTable` (live-collaborator rule) and `core_parameters`/YAML encode stay
  legacy; that's MN6. Full `tests/ci/unit tests/ci/integration` green (1031 passed, 1
  xfailed); `ruff`/`mypy` clean. Tests: `test_module_data.py` --
  `TestModuleDelegatesToModuleData::{test_constraints_write_through_to_base,
  test_constraint_removal_mirrors_to_base}`,
  `TestModuleDataPopulatedOnYamlDecode::test_decoded_module_mirrors_constraints_to_module_data`.
  Recommended next order: MN6 constraints serialize-flip.
- **MN6 — constraints serialize-flip** (live-collaborator rule unchanged):
  `Module.__encode_core_parameters` now serializes the `constraints` YAML key from
  `self.__base.constraints.model_dump(by_alias=True, exclude_none=True)` (the pydantic
  `ConstraintCollection`, kept fresh by MN5's write-through) instead of the live
  `ConstraintTable.to_yaml_data()["constraints"]`, via a new `_BASE_SERIALIZE_ONLY_KEYS`
  dict -- `_BASE_SERIALIZE_ONLY_KEYS`-style, same shape as RN8's `Register` precedent.
  Module has no `core_parameters` property (MN4 retrospective note), so this is the only
  call site in scope -- `__getitem__`/`__setitem__` are untouched,
  `module["constraints"]` still returns the live `ConstraintTable` unconditionally. YAML
  output verified byte-identical (`ConstraintCollection`'s aliases match
  `ConstraintTable.to_yaml_data()`'s legacy camelCase keys --
  `fixedAddress`/`alignment`/`fixedSize` -- by construction). Full `tests/ci/unit
  tests/ci/integration` green (1033 passed, 1 xfailed); `ruff`/`mypy` clean. Tests:
  `test_module_data.py` --
  `TestModuleDelegatesToModuleData::test_yaml_encode_constraints_reads_from_base`;
  `test_yaml_io.py` --
  `TestModuleConstraintsSerializedRepresentation::test_module_constraints_round_trip_byte_identical`.
  Recommended next order: MN7 registers-collection write-through.
- **Module slice MN7** (registers-collection write-through): `Module` gains
  `__mirror_registers_to_base` (`core/elements/module/_module.py`), rebuilding
  `ModuleData.registers` (a `RegisterCollection` --
  `typing.List[RegisterEncapsulation]`) from the live
  `self.__core_data["registers"].value` dict, each entry wrapping that
  register's own public `data` (a `RegisterData`) in a `RegisterEncapsulation`
  -- the RN6 `__mirror_bit_fields_to_base` shape one level up (Module mirrors
  Register the way Register mirrors Field). Wired at three sites: end of
  `add_register`, the YAML `acquire_registers` decode path (which bypasses
  `__setitem__`, RN5/MN5 precedent), and a defensive re-run at the top of
  `__encode_core_parameters`, matching the B7.5 "mirror freshness is the
  mirror's job" pattern. **Unlike the original B7.5 `bit_fields` case, the
  encode-time re-run here is NOT closing a real staleness bug** (documented in
  both the production comment and the architecture review):
  `RegisterInstance.data`/`Register.data` always returns the same live
  `RegisterData` object -- `Register` never reassigns its own `self.__base`,
  only mutates it in place via `setattr` -- so a scalar mutation on an
  already-mirrored register is already visible through `module.data.registers`
  by reference. The re-run is defensive/belt-and-braces structural consistency,
  same framing as RN13's `__mirror_next_field_index_to_base`, and keeps the hook
  ready for MN8. No recompute-fresh step is needed either (unlike RN6's field
  `parent`): `RegisterData` carries no owning-module reference to go stale.
  Write-through only -- `module["registers"]` and the YAML-encoded `"registers"`
  key both stay on the legacy `RegistersParameter` path this slice; that flip is
  MN8. Full `tests/ci/unit tests/ci/integration` green (1036 passed, 1 xfailed);
  `ruff`/`mypy` clean. Tests: `test_module_data.py` --
  `TestModuleDelegatesToModuleData::{test_add_register_mirrors_to_base,
  test_register_mutation_reflected_after_yaml_encode}`,
  `TestModuleDataPopulatedOnYamlDecode::test_decoded_module_mirrors_registers_to_module_data`.
  Recommended next order: MN8 registers-collection serialize-flip.
- **Module slice MN8** (registers-collection serialize-flip, closing MN7's blocker): `Module`'s
  `to_yaml_data()`/`__encode_core_parameters()` now serialize the `"registers"` YAML key from
  `self.__base.registers` (the `RegisterEncapsulation` snapshot MN7 keeps fresh) via a new
  dedicated `elif key == "registers":` branch, instead of the legacy
  `RegistersParameter.to_yaml_data()` (which iterated the live `RegisterInstance` dict) -- the
  RN11 `bit_fields`/`"bitFields"` precedent one level up (Module wraps Register the way Register
  wraps Field). `module["registers"]` (`__getitem__`) deliberately stays on the legacy live dict
  -- `export/base/module.py` iterates it via `.values()`/`.items()` -- the same "live-collaborator"
  split RN8 established for `constraints` and RN11 for `fields`. Three gaps had to be closed to
  keep the encoded YAML byte-identical, none anticipated by MN7:
  - **`_address`/`_size_memory_units` are not `RegisterData` fields.** Legacy
    `RegisterInstance.to_yaml_data()` adds `_address` on top of `Register.to_yaml_data()`'s own
    `_size_memory_units` -- both are computed live properties (`register.start_address`,
    `register.size_memory_units`), never stored on the pydantic model. The new branch merges both
    back in per register, read from the live `RegisterInstance` (still legacy/live by the same
    "live-collaborator" rule, zipped against `self.__base.registers` in the same iteration order
    `__mirror_registers_to_base` already produces).
  - **A single `mode="json"` `model_dump()` of the whole `RegisterEncapsulation` breaks
    `resetValue`'s hex formatting** -- json mode strips `FieldData.reset_value`'s `HexInt`
    subclass (the exact RN11-documented trade-off: "json mode strips both the `HexInt` subclass
    and the `StructuredName` object"). Fixed with the RN11/RN12 two-mode split reapplied one level
    up: a python-mode dump of everything except `bit_map` (`exclude={"register": {"bit_map"}}`,
    preserving `HexInt`/`StructuredName` via `FieldData`'s own field serializers), then `bit_map`
    dumped separately in json mode per entry (RN12's exact expression), merged back into the same
    per-register dict. `Modes` enum and `structured_name` needed their own explicit
    `str(...)`/`.value` conversion after the python-mode dump (neither has a `RegisterData`-level
    field serializer the way `FieldData.parent`/`reset_value` do).
  - **Per-register nested-field staleness, one level above B7.5.** `Register.data` (the property
    `RegisterInstance.data`/`__mirror_registers_to_base` reads) used to be a bare
    `return self.__base`, with no freshness guarantee -- only `Register.core_parameters`/
    `__encode_core_parameters` called `__mirror_bit_fields_to_base`/`__mirror_bit_map_to_base`/
    `__mirror_next_field_index_to_base` before reading `self.__base`. Harmless while Module's
    encode still went through the always-fresh legacy per-register `to_yaml_data()`; once MN8
    reads `self.__base.registers` directly, a field mutated after `add_field` (the B7.5 scenario)
    could leak stale data into `module.to_yaml_data()`. Two implementation shapes were tried
    (architecture review caught the first): an initial fix added a `Module`-side
    `RegisterInstance._refresh_data_snapshots()` call before wrapping `.data`, which architecture
    review flagged as inverting design.md's own governing pattern ("mirror freshness at serialize
    time is the mirror's responsibility, not the caller's") by making the *caller* responsible for
    triggering a callee's refresh, and further flagged that piggybacking the refresh on
    `core_parameters`'s side effect was fragile/wasteful (discards a full dict rebuild just for
    its side effect). Final shape: `Register.data` itself now calls its own three mirror methods
    before `return self.__base` -- the exact same-class B7.5 shape `core_parameters` already used,
    just applied to the one other property that also needed it. `RegisterInstance.data` is a thin
    pass-through with no side-channel. Any reader of `Register.data`/`RegisterInstance.data`
    (Module, tests, future callers) now gets a guaranteed-fresh snapshot with no caller-side
    knowledge required.
  Full `tests/ci/unit tests/ci/integration` green (1039 passed, 1 xfailed); `ruff`/`mypy` clean.
  Tests: `test_module_data.py` --
  `TestModuleDelegatesToModuleData::{test_yaml_encode_registers_reads_from_base,
  test_bit_fields_refresh_when_field_size_mutated_after_register_add}`; `test_yaml_io.py` --
  `TestModuleRegistersSerializedRepresentation::test_module_registers_round_trip_byte_identical`
  (multi-module, multi-register, `resetValue`/`mode`/`bitmap`/`structuredName` coverage).
  Recommended next order: MN9 `next_register_index` counter persistence.
- **Module slice MN9** (`next_register_index` counter persistence + the deferred
  B7.5-followup(1b) phantom-capture close — a **capability slice**, same posture as RN13; NOT a
  broken-round-trip fix for part 1): two changes, both to `_module.py`.
  *(1) Counter persistence.* `ModuleData.next_register_index` (pydantic field, alias
  `nextRegisterIndex`, default `0`, from MN0b) was never updated from the module's real
  `self.__next_register_index` counter, so `module.data.next_register_index` stayed stale at `0`
  while the counter advanced — a gap RM6's `model_dump` encode cutover would inherit. Fix: new
  private `Module.__mirror_next_register_index_to_base()` (write-through
  `self.__base.next_register_index = self.__next_register_index`, mirroring RN13's
  `__mirror_next_field_index_to_base`), called at all three `self.__next_register_index =` write
  sites — `_next_register_structured_name()`, `add_register()`,
  `acquire_next_register_index.record_value()` — and re-run defensively at encode time in
  `__encode_core_parameters` next to the existing `__mirror_registers_to_base()` re-run. The
  encode-time re-run is defensive symmetry only (one consistent hook for RM6's recursive
  whole-tree re-mirror to fold in), not a B7.5 freshness fix: `self.__next_register_index` is a
  plain int wholly owned by `Module` and every write site mirrors. **Legacy serialize path
  unchanged this slice:** `__encode_core_parameters` still emits `nextRegisterIndex` from the raw
  counter; the serialize-flip to read `ModuleData` is deferred to RM6. No `_BASE_READ_KEYS` /
  `_BASE_SERIALIZE_ONLY_KEYS` entry.
  *(2) Phantom-capture close.* `Module.__decode_module`'s `acquire_user_defined_parameters` had
  the byte-identical bug B7.5-followup(1b) fixed for `Register`: its `name not in self.__core_data`
  guard missed `structuredName` / `nextRegisterIndex` (consumed by `acquire_structured_name` /
  `acquire_next_register_index`, but landing on `self.__structured_name` /
  `self.__next_register_index`, not `__core_data`), so they were phantom-captured into
  `__user_data` and re-emitted stale by `__encode_user_parameters` over the freshly-mirrored core
  `nextRegisterIndex` on a *second* load→`add_register`→save cycle → structured-name collision.
  Fix: new module-level `_PHANTOM_USER_PARAM_ON_DISK_KEYS: typing.FrozenSet[str] =
  frozenset({"structuredName", "nextRegisterIndex"})` (parity with `_register.py:126`, plus a
  spec back-reference the Register version lacks); `acquire_user_defined_parameters` excludes
  those keys. Module has no `bitFields`/`bitmap` at its level, and `registers` / `instances` are
  real `__core_data` keys already covered by the existing guard. Same coupling note as Register:
  the two key names are also emitted as bare literals at the encode site, and any NEW
  serialize-only on-disk key a later slice adds must join the frozenset. §6: a saved map with a
  user parameter literally named `structuredName` / `nextRegisterIndex` now has it silently
  dropped on decode — such a map was already broken (phantom-capture → stale-overwrite collision)
  and these are effectively reserved serialization keys, so this is acceptable (pre-authorized by
  the B7.5-followup(1b) bullet's identical reasoning for the Register keys). The `structuredName`
  half is defensive only — a module's `structured_name` is immutable post-assignment, so no
  current flow triggers it.
  **tasks.md 20.1 wording divergence:** the task text ("round-trip … assert no structured-name
  index collision") describes a scenario a *single* round-trip already passes; the honest RED used
  was a **double** round-trip integration test
  (`test_yaml_io.py::TestModuleNextRegisterIndexSurvivesDoubleRoundTrip` — genuinely RED on the
  collision, caused by the phantom-capture) plus a `module.data.next_register_index` staleness
  unit assertion (`test_module_data.py::TestNextRegisterIndexMirroredToModuleData`, RN13 precedent
  — RED because the mirror is missing; the legacy `nextRegisterIndex` path masks it in any
  round-trip). Same imprecise-wording handling as RN13's 8.1 / RN12's 7.2. Full
  `tests/ci/unit tests/ci/integration` green (1042 passed, 1 xfailed); `ruff`/`mypy` clean. One
  of RM5's three counter prerequisites (with RN13, RM4). Recommended next order: MN10 is gated on
  RM5 — proceed to Group RM (RM0).
- **Register map slice RM0** (`io_model.RegisterMap.load()` reconciled with the real on-disk
  format — a **bugfix slice**, regression test in the same commit): `load()`'s hand-walk keyed
  on **snake_case** dict keys (`bit_fields`, `next_register_index`, `next_field_index`,
  `next_module_global_field_index`, `structured_name`), but the real legacy encoder emits
  **camelCase** (`bitFields`, `nextRegisterIndex`, `nextFieldIndex`, `nextModuleGlobalFieldIndex`,
  `structuredName`; `registers`/`parent` happen to coincide). Against a genuine saved map the
  field-level `structured_name` backfill was a silent no-op (`register_dict.get("bit_fields", [])`
  → `[]`) and the module/global-field counter under-counted (never saw the global fields it
  should have consumed) — silently defeating the FR-8 / §6 legacy-upgrade path `load()` exists
  for. `load()` has zero production callers today and was unit-tested only against snake_case
  fixtures, so it went unnoticed. **Fix:** rework `load()` to a `model_validate`-first shape
  (enabled by MN0b's camelCase aliases + `populate_by_name=True` on `RegisterMap`/`ModuleData`/
  `RegisterData`/`FieldData`): `cls.model_validate(data)` once (accepts BOTH the on-disk
  camelCase shape AND the snake_case field-name shape the existing `test_registermap.py` unit
  tests use), then walk the validated model
  (`validated.modules[i].module.registers[j].register.bit_fields[k].field`, all snake_case
  attributes) backfilling any `structured_name is None` via the same `StructuredName.next_*`
  staticmethods, seeding each running counter from the validated model's own value and writing
  the advanced value back onto the model. Returns the mutated model.
  **tasks.md 22.2 wording divergence:** 22.2 says "…then re-validate"; the implementation
  follows the design bullet's other stated option ("backfill on the validated model") and does
  NOT add a closing `model_validate`. Post-`model_validate` mutation is confined to
  `structured_name` (None → `StructuredName`) and the three non-negative int `next_*_index`
  counters — no model validator reads any of them (`FieldData`'s after-validator touches
  `size`/`reset_value` only) — so a closing `model_validate(validated.model_dump(...))` would
  catch nothing and only reintroduces the by-alias / renumber traps the RM0 guard test exists to
  pin. Same imprecise-wording handling as RN12's 7.2 / RN13's 8.1 / MN9's 20.1. `copy.deepcopy`
  dropped — `model_validate` never aliases the caller's dict
  (`test_original_input_dict_is_not_mutated` still green).
  **Tests** (`tests/ci/integration/test_yaml_io.py::TestIoModelRegisterMapLoadCamelCaseOnDisk`):
  test 1 (`test_pre_006_camelcase_fixture_backfills_fields_and_counters`) is the regression —
  RED before the fix (`assert 'None' == 'm0.r0.f0'` on the field backfill; counters `0` vs
  `1`/`2`) — round-tripping the genuine `_PRE_006_YAML_FIXTURE` through
  `io_model.RegisterMap.load` directly. Test 2
  (`test_post_006_camelcase_fixture_preserves_counters_and_names`) is a characterization guard
  for the 22.2 rewrite: it PASSES before and after (pydantic v2 gives the camelCase alias
  priority, so a post-006 doc already loaded correctly), locking in "don't renumber
  already-named elements / seed counters from the on-disk values" (a 2-module map whose first
  module owns a global field, so `mod2` must stay `m2`, not be renumbered to `m1`). Full
  `tests/ci/unit tests/ci/integration` green (1044 passed, 1 xfailed); `ruff`/`mypy` clean;
  coverage 97%. Unblocks RM5 prerequisite 1. Recommended next order: RM1 (construct
  `io_model.RegisterMap` `__base`, expose `.data`).
- **Register map slice RM1** (`core.RegisterMap` builds a private pydantic
  `io_model.RegisterMap` as `__base`, public read-only `map.data`; mirrors
  `description`/`summary` write-through str-guarded, no strict hardening — the Field B1 /
  Register RN1 / Module MN1 precedent, NOT MN4's raising hardening). The mirror is inlined at
  three sites (`__setitem__` plus `from_yaml_data`'s `acquire_description`/`acquire_summary`
  closures) rather than factored into a `__write_through_to_base`-style helper as `Field`/
  `Module` did — deliberate for two keys; RM3 (scalar read-flip) will revisit. Reads stay
  legacy this slice (no `_BASE_READ_KEYS`); `modules=[]` is an inert snapshot (RM2);
  `next_module_global_field_index` counter is untouched (RM4); `to_yaml_data` unchanged, YAML
  byte-identical (new guard
  `tests/ci/integration/test_yaml_io.py::TestRegisterMapByteIdenticalRoundTrip`).
  **`memory_space` sharing mechanism (recorded per the RM1 bullet's requirement): plain
  construction + plain re-assignment.** `io_model.RegisterMap(memory_space=self.__memory_space.data,
  modules=[])` keeps object identity (`io_model.RegisterMap` has no `validate_assignment`,
  `revalidate_instances` defaults to `never`), and so does the later `__base.memory_space =
  this_map.__memory_space.data` re-assignment — no `model_construct`, no read-through property
  needed. `core.memory.MemoryConfiguration` gained a read-only `data` property exposing its own
  inner `io_model.MemoryConfiguration` (`__base`), matching the `Module`/`Register`/
  `RegisterInstance` `.data` naming. **Decode-path re-wire:** `RegisterMap.from_yaml_data`'s
  `acquire_memory_space` *swaps* `self.__memory_space` for a fresh
  `MemoryConfiguration.from_yaml_data(...)` wrapper, so RM1 re-points `self.__base.memory_space`
  at the new wrapper's `.data` right after the swap (alongside the two observer re-adds already
  there). The identity invariant is pinned at both construction and post-decode by
  `tests/ci/unit/core/test_registermap_data.py`. **Forward note (architecture reviewer):** this
  swap + manual-rewire seam in `acquire_memory_space` is invisible coupling between
  `MemoryConfiguration.from_yaml_data` and `RegisterMap.from_yaml_data`; RM5 (decode inversion)
  will need `core.MemoryConfiguration` to gain a construct-around-existing-model seam (e.g. a
  `_wrap(model)` classmethod) so it can be built around `validated.memory_space` — today's
  swap + manual re-sync collapses into that. Added as RM5 prerequisite 7 below.
- **Register map slice RM2** (modules-collection write-through): `core.RegisterMap` gains
  `__mirror_modules_to_base` (`core/_registermap.py`), rebuilding `io_model.RegisterMap.modules`
  (`ModuleCollection` = `typing.List[ModuleEncapsulation]`) from the live
  `self.__data["modules"].value` dict, each entry wrapping that module's own public `data` (a
  `ModuleData`) in a `ModuleEncapsulation` — the MN7 `__mirror_registers_to_base` shape one level
  up (RegisterMap mirrors Module the way Module mirrors Register). Wired at four sites: end of
  `add_module`, the YAML `acquire_modules` decode closure (bypasses `__setitem__`, RN5/MN5/MN7
  precedent), a defensive re-run at the top of `to_yaml_data` (`core.RegisterMap` has no
  `__encode_core_parameters`, so the hook goes there), and — B7.5 self-refresh — the `data`
  property getter itself.
  **`Module.data` self-refresh WAS needed this slice (the RED test decided it).** Unlike MN7's
  reasoning that `RegisterInstance.data`/`Register.data` returns the same live object so scalar
  mutations show through by reference, the RED test
  `test_registermap_data.py::TestRegisterMapDelegatesToRegisterMapData::test_module_mutation_stays_fresh_in_map_data`
  showed a genuine staleness: mutating a field's `size` *after* its module was added left
  `map.data.modules[i].module.registers[…].register.bit_fields[…].field.size` stale, because
  `Module.data` was a bare `return self.__base` and only `Module.__mirror_registers_to_base` (run
  at add_register / decode / encode) rebuilds that nested list — nothing re-ran it on a bare
  `.data` read. Fix, matching what MN8 did to `Register.data`: `Module.data`'s getter now calls
  `self.__mirror_registers_to_base()` + `self.__mirror_next_register_index_to_base()` before
  `return self.__base` (no constraints re-mirror — observer-driven, same as `Register.data`).
  `RegisterMap.__mirror_modules_to_base` stays a thin wrapper with no caller-side refresh
  knowledge (it reads `module.data`, now self-fresh) — the MN8 "mirror freshness is the mirror's
  responsibility, not the caller's" rule holds one level up.
  Write-through only — `map["modules"]` and the YAML-encoded `"modules"` key both stay on the
  legacy `ModulesParameter` path this slice; that flip is RM3. YAML byte-identical
  (`tests/ci/integration/test_yaml_io.py::TestRegisterMapByteIdenticalRoundTrip` green). Full
  `tests/ci/unit tests/ci/integration` green (1053 passed, 1 xfailed); `ruff`/`mypy` clean;
  coverage 97%. Tests: `tests/ci/unit/core/test_registermap_data.py` —
  `TestRegisterMapDelegatesToRegisterMapData::{test_add_module_mirrors_to_base,
  test_module_mutation_stays_fresh_in_map_data}`,
  `TestRegisterMapDataModulesPopulatedOnYamlDecode::test_decoded_map_mirrors_modules_to_base`.
  **Forward note (architecture reviewer):** the `.data` getter now does an unmemoized deep
  rebuild — O(modules × registers × fields) — on every access, cascading through each nested
  `.data`. RM6's planned recursive whole-tree re-mirror will run *redundantly* with these
  transitive per-getter re-mirrors; RM6 should dump from `__base` after one explicit recursive
  pass and remove the eager `add_module` / `to_yaml_data` / decode mirror calls (and possibly the
  per-getter self-refresh), not stack them. **RM3 forward note:** `RegisterMap.to_yaml_data` has
  no `_BASE_SERIALIZE_ONLY_KEYS` key-dispatch (it blindly iterates `self.__data.values()` calling
  `.to_yaml_data()`), so RM3's modules serialize-flip must introduce that dispatch or special-case
  `modules` out of the generic loop — more restructuring than MN6's dict-entry addition.
  (RM3a since added the per-key `.items()` dispatch; RM3b's modules half was cancelled and
  folded into RM6 — see the RM3a/RM3b migration-status bullets below.)
  Recommended next order: RM3a.
- **Register map slice RM3a** (scalar serialize + read-flip). RM3 was split (user-approved)
  into RM3a (here) and RM3b (`modules` serialize-flip) — flip 2 is MN8 one level deeper
  (reproducing `Module.to_yaml_data` from `ModuleData` snapshots, nested register dance
  included) and does not fit one reviewable red-green cycle alongside the scalar flip; the
  design's "split further in tasks.md" rule applies. RM3a: `core.RegisterMap`
  (`core/_registermap.py`) gains module-level `_BASE_READ_KEYS = {"description":
  "description", "summary": "summary"}` (the MN4 `_module.py` shape). `__getitem__` returns
  `getattr(self.__base, _BASE_READ_KEYS[item])` for those two keys; `to_yaml_data`'s
  parameter loop is restructured from `self.__data.values()` to per-key `self.__data.items()`
  dispatch, encoding `description`/`summary` from `self.__base` via the `parameter()` helper.
  `element`/`modules` keys stay on the legacy `Parameter.to_yaml_data()` path; insertion
  order (`description, element, modules, summary`) preserved, output byte-identical apart
  from §6.
  **§6 (approved — sign-off already granted per the RN4/MN4 precedent, NOT re-prompted this
  slice):** an omitted top-level optional `description`/`summary` previously round-tripped as
  `null` (legacy `Parameter` held `None`); the flip normalizes it to `""`
  (`DEFAULT_EMPTY_TEXT`, the `io_model.RegisterMap` field default) on the next save. This
  slice's only on-disk change (a value-level normalization, key set unchanged — see the "##
  API surface" section for how it differs from Group UD's structural relocation).
  **Hardening decision: stayed PERMISSIVE** — kept RM1's `isinstance(value, str)` guard in
  `__setitem__` and the `acquire_description`/`acquire_summary` decode closures. A non-str
  write/decode stays on the legacy path and is simply not observable through the read-flip
  (Register RN4's posture, NOT Module MN4's `ConfigurationError` raising). This leaves
  `RegisterMap` with the same permissive→hardening gap RN4 has: **task 15.5's scope
  (currently naming only `Register`) should widen to `RegisterMap`** — Field/Module raise on
  a non-str scalar, Register/RegisterMap are permissive. Post-RM5 the decode side hardens for
  free via `model_validate`.
  **No helper factored from `_module.py`** — RM3a is small; the helper-vs-duplication
  question belongs to RM3b.
  `map["modules"]` and the encoded `modules` list stay 100% on the legacy `ModulesParameter`
  path — that flip is RM3b. Full `tests/ci/unit tests/ci/integration` green (1058 passed, 1
  xfailed); `ruff`/`mypy` clean; coverage 97%.
  `tests/ci/integration/test_yaml_io.py::TestRegisterMapByteIdenticalRoundTrip` green. Tests:
  `tests/ci/unit/core/test_registermap_data.py::TestRegisterMapScalarReadFlip`
  (description/summary × `__getitem__`-read / encode);
  `tests/ci/integration/test_yaml_io.py::TestRegisterMapOmittedScalarsNormalizeOnRoundTrip::test_omitted_registermap_description_summary_serialize_empty_string`
  (§6 null→"").
  Recommended next order: RM4, then RM5/RM6.
- **Register map slice RM3b — CANCELLED, folded into RM6** (decided 2026-09-09). RM3b was scoped as
  the `modules` serialize-flip: a dedicated `elif key == "modules":` branch reproducing
  `Module.to_yaml_data` from each `ModuleEncapsulation`/`ModuleData` snapshot. The tdd-orchestrator
  run + architecture-reviewer (3 passes) established the flip is **inert before RM6**:
  `RegisterMap.__mirror_modules_to_base()` rebuilds `__base.modules` from the live module dict on
  every access, and each `encapsulation.module` *is* that live `Module.__base` by reference — so
  "encode from `__base.modules`" is byte-for-byte and provenance-for-provenance identical to the
  existing `[m.to_yaml_data() for m in live]` until RM6 introduces the recursive whole-tree
  re-mirror. Reproducing `Module.to_yaml_data`'s Modes/StructuredName/user-param handling up in
  `_registermap.py` now would only create code RM6 must re-consolidate. The one non-cosmetic scrap
  — inlining `ModulesParameter.to_yaml_data()`'s one-line loop to drop a delegation hop through a
  doomed legacy `Parameter` subclass — is not worth its own slice; RM7 retires that subclass
  wholesale anyway. **RM6 (task §28) now absorbs the modules encode source-move** as part of its
  recursive `model_dump`. Per-module content is *already* io_model-sourced transitively today
  (MN4/MN6/MN8 inside `Module.to_yaml_data`); only the top-level `modules` list assembly stays
  legacy until RM6.
- **Register map slice RM4** (`next_module_global_field_index` counter persistence -- a
  **capability slice**, mirror-before-flip, same posture as RN13 / MN9, NOT a broken-round-trip
  fix): `io_model.RegisterMap.next_module_global_field_index` (pydantic field, alias
  `nextModuleGlobalFieldIndex`, default `0`, exists since MN0b) was never updated from the map's
  real module/global-field structured-name counter, so `map.data.next_module_global_field_index`
  stayed stale at `0` while the counter advanced -- a gap RM6's `model_dump` encode cutover would
  inherit. Fix: new private `RegisterMap.__mirror_next_module_global_field_index_to_base()`
  (write-through `self.__base.next_module_global_field_index =
  self.set_collection.next_module_global_field_index`), in `_registermap.py` only.
  **Freshness-model inversion vs. RN13 / MN9 -- the design wrinkle:** unlike RN13's
  `self.__next_field_index` / MN9's `self.__next_register_index` (plain ints wholly class-owned,
  every write site hookable), RM4's counter lives on the **shared `SetCollection`**
  (`self.set_collection.next_module_global_field_index`) and is mutated from THREE classes --
  `RegisterMap.add_module` + the `from_yaml_data` decode closure (hookable), and `Module`
  (`_module.py`) / `Register` (`_register.py`) when they mint **global-field** structured names
  (write sites `RegisterMap` cannot hook). So the **primary** freshness mechanism is the
  encode-time / `.data`-getter re-run (`__mirror_next_module_global_field_index_to_base()` called
  in the `data` property getter and `to_yaml_data`, next to the existing
  `__mirror_modules_to_base()` calls), reading `self.set_collection.next_module_global_field_index`
  fresh each time -- genuinely load-bearing here, not the pure defensive symmetry it was in
  RN13 / MN9. The `add_module` + decode-closure write-site hooks are kept for cross-slice
  consistency and as scaffolding for RM6's recursive re-mirror, but are labelled defensive-only
  (every RM4 test still passes without them). Bolting an observer onto the counter, or callbacks
  from `Module` / `Register` up into `RegisterMap`, was rejected as over-engineering a shim RM6
  subsumes (architecture-reviewer, 2 passes, no findings). **Legacy serialize path unchanged
  this slice:** `to_yaml_data` still emits `nextModuleGlobalFieldIndex` from
  `self.set_collection.next_module_global_field_index` directly; the serialize-flip to read
  `__base` is deferred to RM6. No `_BASE_READ_KEYS` / `_BASE_SERIALIZE_ONLY_KEYS` entry.
  **tasks.md 26.1 wording divergence:** the task text ("round-trip ... assert no
  module/global-field index collision") describes a scenario that already PASSES via the legacy
  path (same as RN13's 8.1 / MN9's 20.1); the honest RED used instead was a unit assertion that
  `map.data.next_module_global_field_index` equals the real counter after `add_module`, after a
  global field is created via `Register.add_field(is_global=True)` (the load-bearing case -- the
  bump happens at a site `RegisterMap` cannot hook, so only the `.data`-getter re-run keeps it
  fresh), and after a `from_yaml_data` round-trip
  (`test_registermap_data.py::TestNextModuleGlobalFieldIndexMirroredToRegisterMapData`, RN13 /
  MN9 precedent). Full `tests/ci/unit tests/ci/integration` green (1061 passed, 1 xfailed);
  `ruff`/`mypy` clean; coverage 97%; `pre-commit run --all-files` green;
  `TestRegisterMapByteIdenticalRoundTrip` green. The third of RM5's three counter prerequisites
  (with RN13, MN9) -- Group RM counter work now complete. Next order: **Group UD** (§26a–26d,
  `userDefined:` isolation — added 2026-09-10, replaces the `specs/features/012` dependency),
  then RM5.
- **RM5.0 — `MemoryConfiguration._wrap(model)` factory (landed 2026-09-11).** RM5.0 is a
  **prerequisite slice for RM5.1** (`RegisterMap.from_yaml_data` shim using `load()`) —
  a new factory method wrapping an already-validated `io_model.MemoryConfiguration` by identity
  (no re-parsing). The factory addresses a critical staleness bug in the naive approach (bare
  `__base` swap): a direct instance `__base` assignment would leave the cached
  `__maximum_memory_address` stuck at the `cls()` default (`None`) instead of reflecting the
  wrapped model's `address_bits`, because only the `address_bits` property setter (not a direct
  `__base` swap) recomputes it — the exact class of bug MN11 discovered and fixed for `instances`
  (pre-existing decode-time observer firing gap). The `_wrap` factory computes `__maximum_memory_address`
  afresh from the model's `address_bits` field, mirroring the `__init__` and `address_bits` setter
  logic. This staleness was verified via the new `TestWrap` test class
  (`tests/ci/unit/core/memory/test_memory_configuration.py::TestWrap`), which includes explicit
  `maximum_memory_address` assertions that would fail under a naive bare-swap implementation.
  `MemoryConfiguration.from_yaml_data` was also rewritten to delegate to `_wrap`, so both paths
  now share the same bug fix — there is no longer a separate, deferred copy of this staleness bug.
  **Forward note (architecture-reviewer, not to act on now):** `__maximum_memory_address` is now
  computed independently in three places (`__init__`, the `address_bits` property setter, and
  `_wrap`) — a future slice could consolidate this by making it a plain derived property instead
  of a cached field, removing the duplication. Full `tests/ci/unit tests/ci/integration` green
  (1076 passed, 1 xfailed); `ruff`/`mypy` clean. One of RM5's prerequisites (the forward-note
  item 7 in the RM5 description below); RM5.1 depends on this landing first.
- **RM5.1 -- validation shim (landed 2026-09-11).** `RegisterMap.from_yaml_data`
  (`registermap/core/_registermap.py`) now calls `io_model.RegisterMap.load(yaml_data["registermap"])`
  FIRST, before any legacy `acquire_*` closure runs -- `io_model` is the actual validation gate
  (FR-1) from this commit on, not decoration. On success, `validated.model_dump(by_alias=True,
  exclude_none=True, mode="json")` builds a normalized dict that feeds the existing, completely
  unmodified `acquire_*` chain (every `acquire_*` closure body is byte-for-byte untouched --
  only the source dict changed, per the Plan B shim contract). Three refinements beyond the
  plan's literal `model_dump(by_alias=True, exclude_none=True)` incantation turned out to be
  load-bearing, discovered via the full-suite regression run this slice requires, not
  speculative:
  - `exclude_none=True` -- as anticipated in the plan: without it, every legitimately-absent-
    on-disk `Optional[...] = None` field (`FieldData.parent` for a global field, `ConstraintCollection`'s
    three fields when unset) serializes as a present `key: null`, which the legacy
    `string_parameter(..., optional=True)`-style helpers misread as "present" -- crashing
    ordinary valid documents (a global field decode raised `ParseError` before `exclude_none=True`
    was added; confirmed via a dedicated RED test, see below).
  - `mode="json"` -- NOT in the original plan text, added because `BitRangeData`
    (`core/io_model/_bitrange.py`) and `StructuredName` (`core/io_model/_names.py`) both rely
    solely on a bare `to_string_ser_schema()` pydantic-core annotation (no explicit
    `field_serializer`), which only stringifies under json-mode dumping -- plain
    `model_dump(by_alias=True, exclude_none=True)` (pydantic's default "python" mode) left
    `bitmap` entries' `destination`/`source` (and any `destinationId` resolving to a live
    `StructuredName`) as live Python objects, which the legacy `acquire_bit_map` closure
    cannot consume. Scoped to this shim's throwaway decode-side dict only -- verified to not
    affect `FieldData.reset_value`'s `HexInt` on-disk encoding (the real encode path,
    `Field.__encode_core_parameters`, always re-wraps `HexInt` fresh from live state regardless
    of this intermediate dict) and unrelated to RM6's later, differently-scoped encode-side
    `model_dump(by_alias=True, exclude_none=True)` call (no `mode` kwarg there -- it serializes
    live `__base` state directly for on-disk output, not a decode-side normalization). Both
    calls independently need to be correct for their own purpose; neither constrains the other.
  - `flatten_user_defined()` -- a new nested helper, NOT in the original plan text, that walks
    the normalized dict and merges each per-level `userDefined` sub-dict (populated by UD0's
    raw-dict sweep in `io_model.RegisterMap.load()`) back up into its parent dict as flat
    sibling keys, before the `acquire_*` chain runs. Needed because the legacy
    `acquire_user_parameters` closures (`core/elements/{field,register,module}/_*.py`) expect
    user-defined parameters as flat top-level siblings, not nested under a `userDefined` key --
    without it, `TestReloadedRegisterHasNoPhantomUserParameters` and
    `TestUserDefinedParametersRoundTrip` regress. Explicitly marked in-code as **disposable
    scaffolding**: this whole normalize-then-reparse step (`load()` + `model_dump()` +
    `flatten_user_defined()`) is deleted in its entirety by RM5.5, once every level reads the
    validated `io_model` objects directly instead of re-parsing a dict.
  **Memory space: continues to double-validate this slice** (the simpler of RM5.1's two
  documented options) -- `acquire_memory_space`'s existing, untouched call to
  `MemoryConfiguration.from_yaml_data(normalized_data)` re-runs `model_validate` on the
  already-validated `memory_space` sub-dict, rather than switching to RM5.0's `_wrap(validated.memory_space)`
  factory. `_wrap` is deferred to the slice that actually retires `RegisterMap`'s own
  `acquire_memory_space` closure (RM5.5), where identity-sharing the already-validated model
  is what "retiring the closure" means; using it here while leaving the closure itself
  unmodified would have been dead code with no observable benefit this slice.
  **RED tests (both required, written in the specified order):** (a)
  `tests/ci/integration/test_yaml_io.py::TestIoModelValidationGateOrdering::
  test_from_yaml_data_validates_via_io_model_before_acquire_runs` -- a malformed document
  (missing `resetValue`) proven, via a `monkeypatch` on `MemoryConfiguration.from_yaml_data`
  (the first thing the legacy chain calls), to fail at `io_model.RegisterMap.load()` with
  `pydantic.ValidationError` before any `acquire_*` closure runs at all -- confirmed RED first
  (today's code has no `load()` call, so the monkeypatch trips instead). (b)
  `TestIoModelDumpEmitsNullParentForOrdinaryGlobalField::
  test_ordinary_document_with_global_field_decodes_and_resolves` -- an ordinary, otherwise-valid
  document (local field with `parent` set + global field with `parent` omitted entirely +
  a register constraints block with only one of three constraint types set) confirmed RED
  against the shim-without-`exclude_none=True` intermediate state (`ParseError: Parent register
  does not match YAML specification..., yaml(None)`), then GREEN once `exclude_none=True` was
  added.
  **Full suite (this slice's required end-to-end proof point):** `tests/ci/integration` 78
  passed, 1 xfailed (0 failed) -- every existing fixture, `_PRE_006_YAML_FIXTURE` included, now
  decodes through the real `io_model.RegisterMap.load()` gate for the first time in production
  (previously exercised only by RM0's direct `IoModelRegisterMap.load()` test calls). Full
  `tests/ci/unit` 1000 passed; coverage 95.59%; `ruff format --check`/`ruff check`/`mypy` clean.
  **Section 6 sign-off -- resolved in this slice, not deferred to RM5.6.** Every divergence
  below was reproduced empirically (a throwaway script exercising `RegisterMap.from_yaml_data`
  against each malformed/edge-case document, not just reasoned about) before being recorded
  here. **User sign-off GRANTED 2026-09-11** on the Category B item below: all fixtures in this
  repo (and every document this library's own consumers load) are generated by this library's
  own exporter, which always emits `constraints`/`bitFields`/`registers` even when empty, so the
  permissiveness loss for a hand-edited/third-party document omitting those keys outright is
  accepted -- everything else is either unchanged or an already-accepted precedent restated for
  the per-slice record.
  - *Category A -- detection point moves earlier, same before/after status (invalid stays
    invalid), exception type changes:* a `bitFields` entry exceeding its declared size's
    capacity (or negative size/reset value) previously raised `ConfigurationError` from
    `FieldData`'s own bound checks reached via the legacy chain; now caught first by
    `io_model.RegisterMap.load()`'s `FieldData._validate_reset_value_and_size` model validator
    (a pre-existing B3-precedent check, already an approved tightening -- RM5.1 only changes
    *when* it fires, not *whether*), surfacing as `pydantic.ValidationError`. Likewise a
    malformed constraint value (e.g. a non-integer `fixedAddress`) previously reached
    `ConstraintTable.from_yaml_data`, which caught its own inner `pydantic.ValidationError` and
    re-raised as `ParseError`; the outer gate now catches the same malformed value first, so it
    surfaces as a raw `pydantic.ValidationError` and the legacy wrap-to-`ParseError` code path
    is no longer reached via `RegisterMap.from_yaml_data` (still reachable if
    `ConstraintTable.from_yaml_data` is called directly). A completely missing required scalar
    (e.g. `bitFields[].field.resetValue` entirely absent) previously raised `ParseError`
    ("Parameter is not in yaml data, 'resetValue'"); now `pydantic.ValidationError` ("Field
    required") at the gate. Memory-space validation is unaffected either way -- it was already
    pydantic-`model_validate`-only (no `ConfigurationError` wrapping) before this slice, so
    there is no new divergence there, just an earlier catch of the same exception type.
  - *Category B -- new permissiveness loss (a document that previously decoded successfully now
    raises; USER SIGN-OFF REQUESTED):* a register document that omits the `constraints` or
    `bitFields` key ENTIRELY (not an empty `{}`/`[]`, the key missing outright) previously
    decoded successfully with an empty constraint table / field set, because legacy
    `acquire_constraints`/`acquire_bit_fields` pass `optional=True`; `RegisterData.constraints`/
    `bit_fields` have no pydantic default, so this now raises `pydantic.ValidationError` ("Field
    required") at the gate. Symmetrically for a module document omitting `constraints` or
    `registers` entirely (`ModuleData.constraints`/`registers`, also no default; legacy
    `acquire_constraints`/`acquire_registers` also `optional=True`). `bitmap` was already
    required under the legacy chain (`acquire_bit_map` raises `ParseError` via a bare `KeyError`
    catch if absent), so it is Category A, not Category B. **Risk assessment:** B7.6
    (`specs/system/004-io-model-migration/design.md`, Group F) already audited this exact gap
    and accepted it in principle -- "`RegisterData.constraints`/`bit_fields`/`bit_map` are safe
    because legacy always emits `constraints: {}`/`bitFields: []`/`bitmap: []`", i.e. no
    document ever produced by this library's own encoder can trigger Category B; only a
    hand-edited or third-party-authored file omitting the key outright could. RM5.1 is simply
    the first slice where that accepted gap becomes load-bearing for real production loads
    (previously it only mattered for direct `io_model.RegisterMap.load()` calls in tests) --
    restated here per the per-slice sign-off rule, not a new decision.
  - *Verified NOT a divergence:* a module/register document that omits `name` entirely --
    `ModuleData.name`/`RegisterData.name` are `Optional[str] = None`, so `io_model.RegisterMap.load()`
    accepts it, but `exclude_none=True` then drops the omitted `name` key from
    `normalized_data`, and the legacy `acquire_name` (still unmodified, still non-optional)
    raises the exact same `ParseError` ("Parameter is not in yaml data, 'name'") as before --
    the raise point moves from "gate" to `acquire_name`, invisible to any caller. Also
    unaffected: the top-level "no `registermap` key at all" check
    (`ParseError("RegisterMap is not defined in yaml data")`) runs before
    `io_model.RegisterMap.load()` is ever reached (untouched code); a field's `parent` not
    matching its actual containing register (`"Parent register does not match YAML
    specification..."`) and a `bitmap` `destinationId` matching no known field (`"Destination
    element not found..."`) are both cross-tree/cross-element semantic checks `io_model`
    cannot perform at a single sub-model's validation scope, so both still raise the same
    legacy `ParseError`, unchanged.
  Tests: `tests/ci/integration/test_yaml_io.py::TestIoModelValidationGateOrdering`,
  `TestIoModelDumpEmitsNullParentForOrdinaryGlobalField`. Sub-slice of Plan B (tasks.md §27.1);
  next order: RM5.2 (retire `Field.from_yaml_data`/`acquire_*`).
- **RM5.2 -- retire `Field.from_yaml_data`/`acquire_*` (landed 2026-09-11).** New classmethod
  `Field.from_data(cls, model: FieldData, parent_register=None) -> Field`
  (`core/elements/field/_field.py`) builds a `Field` directly from an already-validated
  `io_model.FieldData` -- typed attribute reads (`model.name`, `.reset_value`, `.size`,
  `.description`, `.summary`, `.parent`, `.structured_name`, `.user_defined`) feeding the SAME
  existing private primitives the legacy decode path used
  (`__write_through_to_base`, `_assign_structured_name`, `__mirror_parent_to_base`,
  `__mirror_user_params_to_base`), instead of re-deriving parsing/validation from a raw dict.
  A new private `__apply_parent` method is a straight lift of the deleted `record_parent`
  closure's cross-element validation (structured_name-first, canonical_id-fallback matching,
  identical `ParseError` messages), reading `model.parent` instead of a raw YAML string, then
  still recomputing `__base.parent` fresh from the live `parent_register` (B8's
  recompute-fresh mirror rule -- `model.parent` is only used for the *match check*, never
  written directly onto `__base`). A `FieldData.parent is None` model leaves the field global
  regardless of what `parent_register` the caller passes, matching the legacy rule that
  `record_parent` never ran (and so never assigned `__parent_register`) when the on-disk
  `parent` key was simply absent.

  **`Field.from_yaml_data` reduced to a thin adapter, not deleted** -- `Register`'s
  `BitFieldsParameter.from_yaml_data` (`core/elements/register/_parameters.py`, untouched this
  slice, RM5.3 territory) still calls it with a dict, so the dict-taking entry point must keep
  working. The adapter: unwraps the `field` key (preserving the legacy
  `ParseError("Yaml data does not specify field...")` for a missing top-level key), tolerates an
  explicit `description: null`/`summary: null` (deletes the key before validating -- legacy
  silently treated an explicit `None` as absent for these two attributes only, never for `name`;
  `FieldData.description`/`summary` are plain non-`Optional` `str` fields that would otherwise
  reject `None` outright, a gratuitous behavior change unrelated to this slice's actual goal),
  folds any flat unknown key into a `userDefined` sub-dict via a new private static
  `__fold_user_defined` (the same "known keys = field names ∪ aliases ∪ {`userDefined`}"
  technique as `io_model/_registermap.py::RegisterMap.load`'s local `_build_known_keys` --
  necessary because by the time a dict reaches `Field.from_yaml_data` via `Register`'s
  still-legacy chain, RM5.1's `flatten_user_defined()` has already flattened any `userDefined:`
  back to flat sibling keys, and `FieldData`'s `extra="ignore"` would otherwise silently drop
  them), then `FieldData.model_validate(...)` (any `pydantic.ValidationError` wrapped to
  `ConfigurationError`, matching this same file's existing `__set_base_attribute`/`_commit_base`
  precedent and the B3/B5 "harden to `ConfigurationError` at decode time" pattern), then
  delegates to `from_data`. The old `__decode_field` method and all nine of its nested closures
  (`acquire_description`, `record_parent`, `acquire_name`, `acquire_reset_value`, `record_size`,
  `acquire_summary`, `acquire_structured_name`, `acquire_user_parameters`, `get_parameters`) are
  deleted entirely -- this is the actual "retire `acquire_*`" for `Field`.

  **§6 divergence audit (architecture-reviewer catch, resolved in this slice per the per-slice
  rule).** One divergence found, Category A (RM5.1 precedent: same before/after status -- invalid
  input still rejected either way -- only the exception *type* changes): a dict reaching
  `Field.from_yaml_data` with a missing required scalar (`name`, `resetValue`, `size`) or a
  malformed `structuredName`/`parent` shape now raises `ConfigurationError` (wrapped
  `pydantic.ValidationError` from `FieldData.model_validate`) where the legacy chain raised
  `ParseError` (`Parameter.from_yaml_data`/`string_parameter`/`integer_parameter`). No existing
  test pinned the old exception type for this case (only the cross-element parent-mismatch/
  missing-parent-register `ParseError`s were pinned, and those are unchanged -- `io_model` cannot
  perform cross-element checks, so `__apply_parent` still raises the legacy `ParseError` for
  those, verified by the preserved `TestLoadSaveLocalField` unit tests). This divergence is only
  observable for a caller that invokes `Field.from_yaml_data`/`BitFieldsParameter.from_yaml_data`
  directly, bypassing the top-level `RegisterMap.from_yaml_data` gate -- any document reaching
  `Field.from_yaml_data` via the real production path (`RegisterMap.from_yaml_data`) already hits
  this exact class of error earlier, at `io_model.RegisterMap.load()`'s own gate, as a raw
  (unwrapped) `pydantic.ValidationError` -- a divergence already catalogued and signed off in
  RM5.1's own Category A bullet. No fresh user sign-off requested (Category A, precedent-based,
  recorded here per the per-slice rule); flagged to the user in this slice's report for
  visibility regardless.

  **Required proof of equivalence:** `tests/ci/integration/test_yaml_io.py::
  TestFieldFromDataMatchesShimDecodedField` (2 methods) proves `Field.from_data`'s output is
  object-graph-equivalent (`to_yaml_data()`, `core_parameters`, `user_parameters`,
  `structured_name`, `["global"]`, live-collaborator `.parent` identity) to decoding the same
  document through the full, already-`io_model`-validated `RegisterMap.from_yaml_data` chain --
  Case A a structured-name parent (freshly built map, local + global field, global field carries
  a user-defined param), Case B the canonical_id-fallback parent shape (reusing
  `_RM5_1_ORDINARY_DOCUMENT_WITH_GLOBAL_FIELD_FIXTURE`). `tests/ci/unit/core/elements/field/
  test_field_data.py::TestFieldFromData` (9 methods) pins `from_data`'s own behavior directly
  (global/local/structured/bare-parent matching, missing/mismatched parent `ParseError`s,
  reset_value/size wiring survives a later mutation, description/summary/user_defined copied).

  Full `tests/ci/unit tests/ci/integration` green (1089 passed, 1 xfailed); `ruff format`/
  `ruff check`/`mypy` clean. Sub-slice of Plan B (tasks.md §27.2); next order: RM5.3 (retire
  `Register.from_yaml_data`/`acquire_*`).
- **RM5.3 -- retire `Register.from_yaml_data`/`acquire_*` (landed 2026-09-11).** Same shape one
  level up from RM5.2: new classmethod
  `Register.from_data(cls, model: RegisterData, memory_space, set_collection, parent=None) -> Register`
  (`core/elements/register/_register.py`) builds a `Register` directly from an already-validated
  `io_model.RegisterData` -- constraints via a new `ConstraintTable.from_data(model, memory_space)`
  (`core/constraints/_constraint_table.py`, reusing the existing private `__apply_collection`
  helper -- no new parsing/validation logic, the model is already valid) wrapped by a matching new
  `ConstraintsParameter.from_data` (`core/elements/base/_parameter.py`, mirroring
  `ConstraintsParameter.from_yaml_data`'s existing shape); scalars (`description`, `mode`, `name`,
  `public`, `summary`) mirrored via the EXISTING `Register.__setitem__` (RN1/RN2/RN3's
  mirror-to-base logic already there, reused rather than duplicated -- the Register-level
  equivalent of Field's `__write_through_to_base` reuse in RM5.2); `structured_name` and
  `next_field_index` CONSUMED directly from the model, never recomputed/backfilled (both are
  already backfilled upstream by `io_model.RegisterMap.load()` for any document reaching this
  point via the real production path -- the old `acquire_structured_name`'s parent-module backfill
  fallback and the `backfill_field_structured_names` closure are both gone, on purpose); fields
  built via RM5.2's `Field.from_data` per `model.bit_fields` entry, added to `set_collection.field_set`
  and mirrored via the existing `__mirror_bit_fields_to_base`; bit map applied via a new private
  `__apply_bit_map(bit_map_entries)`, a straight port of the deleted `acquire_bit_map` closure's
  structured_name-first/canonical_id-fallback destination matching, just reading typed `BitMapData`
  attributes instead of a raw dict (no `KeyError`/`ParseError("Mapping not specified...")` wrapping
  needed any more -- `BitMapData` is already fully validated, nothing left to `KeyError` on); user
  params copied from `model.user_defined` directly (UD2's sweep already filtered it). Field
  `size_change_notifier` observer wiring is deliberately NOT added here, matching the legacy
  `acquire_fields` closure's own (pre-existing, unchanged) omission -- only the live `add_field`
  public method wires that observer, and this slice preserves that gap rather than "fixing" it.

  **`Register.from_yaml_data` reduced to a thin adapter** (dict -> preserve two decode-time
  strictness rules -> fold unknown keys into `userDefined`, including recursively into each
  `bitFields[].field` entry -> `RegisterData.model_validate` -> `from_data`), same shape as
  `Field.from_yaml_data`. Two decode-time rules are explicitly preserved rather than left to
  pydantic's own (more lenient) validation, to avoid two brand-new permissiveness gaps that only
  `Register`'s own decode ever enforced (`FieldData`'s equivalents didn't need this, since its
  `name`/`resetValue`/`size` are plain required fields already):
  - A register document missing the `name` key ENTIRELY still raises
    `ParseError("Parameter is not in yaml data, 'name'")`, even though `RegisterData.name` is
    `Optional[str] = None` (matching the live `Register`'s own in-memory default) -- without this
    explicit check, retiring `acquire_name` would have silently turned an always-rejected input
    into an accepted one. A key present with an explicit `null` value is untouched by this check
    (unchanged: still accepted, matching legacy `Parameter.from_yaml_data`'s "key presence, not
    value" gate).
  - An explicit `null` for `description`/`summary`/`mode`/`public` (key present, value `None`) is
    deleted from the dict before `model_validate`, falling back to each field's pydantic default,
    matching legacy's `Parameter.from_yaml_data`/`ModeParameter`/`PublicParameter` tolerance for
    the exact same case -- the same technique RM5.2 established for `Field.description`/`summary`,
    just applied to two more fields here.

  Nested field-level `userDefined` folding needed a cross-class call: `Field.__fold_user_defined`
  (private, RM5.2) is renamed to `Field._fold_user_defined` (single leading underscore -- this
  project's established convention for "restricted but intentionally callable from a different
  class," per `Field._assign_structured_name`'s own docstring precedent citing
  `BitMap._remove_reciprocal_map`) and called as `Field._fold_user_defined(field_data)` per
  `bitFields[].field` entry, instead of reaching into the old double-underscore name via manual
  mangling (an intermediate draft of this slice did exactly that,
  `Field._Field__fold_user_defined(...)`, and was corrected before landing). `Register` also grew
  its OWN top-level `__fold_user_defined` static method (same algorithm, `RegisterData`'s own
  fields/aliases) -- **architecture-reviewer flagged this as near-verbatim duplication** of the
  same fold algorithm now living in two places, and recommended lifting it to a shared,
  model-class-parameterized module-level helper before RM5.4 needs the same thing a third time for
  `ModuleData`. Not blocking for this slice (both copies are correct and fully covered by tests);
  deferred to RM5.4 as a refactor-first step rather than expanding this commit's scope.

  A new `RegisterInstance.parent` delegating property (`core/elements/register/_instance.py`,
  forwarding to the wrapped `Register`'s own `.parent`) was added, matching that file's existing
  delegation style (`data`, `bit_map`, `canonical_id`, `structured_name`, `size_bits`, ...) --
  needed so the equivalence tests below can obtain a real parent `Module` from a shim-decoded
  `RegisterInstance` to pass into `Register.from_data`.

  **`BitFieldsParameter.from_yaml_data` (and therefore `Field.from_yaml_data`, its dict-taking
  adapter) has NO remaining production caller after this slice** -- `Register.from_data` calls
  `Field.from_data` directly per `model.bit_fields` entry instead. Both are kept alive (not
  deleted) because they still have direct test callers
  (`tests/ci/unit/core/elements/register/test_register_parameter_types.py`,
  `tests/ci/unit/core/elements/field/test_field_data.py`,
  `tests/ci/unit/core/elements/field/test_yaml_io.py`, `tests/ci/integration/test_yaml_io.py`) --
  full removal deferred to a later obsolete-marker/cleanup pass (MN10/RN14/B11, per RM5.2's own
  note), not this slice.

  **Section 6 sign-off -- resolved in this slice, per the per-slice rule.** One restated Category B
  (already granted under RM5.1, now also reachable one level lower): a register document that
  omits `constraints`/`bitFields`/`bitmap` ENTIRELY (key missing outright, not an empty
  `{}`/`[]`) raises (`pydantic.ValidationError` wrapped to `ConfigurationError`) when reaching
  `Register.from_yaml_data` directly, not just via the top-level `RegisterMap.from_yaml_data` gate
  -- this is the exact same gap RM5.1's design.md bullet already audited and got explicit user
  sign-off for ("all fixtures in this repo... always emit `constraints`/`bitFields`/`registers`
  even when empty"), simply now load-bearing for a second entry point. No fresh sign-off
  requested, per precedent. One pre-existing unit test
  (`TestRegisterUserDefinedMirror::test_from_yaml_data_mirrors_onto_data`) had been incidentally
  relying on the now-closed gap for a minimal fixture unrelated to what it actually tests (user-
  param mirroring) -- its fixture dict was completed with `constraints: {}`/`bitFields: []` rather
  than special-casing the decode to stay permissive. The `name`-missing preservation above was
  specifically added to PREVENT a new, un-signed-off Category B (a register omitting `name`
  entirely would otherwise have silently started decoding successfully with `name=None`) --
  resolved by preserving the old behaviour exactly, not by requesting sign-off for a gratuitous
  permissiveness change unrelated to this slice's goal.

  **Required proof of equivalence:** `tests/ci/integration/test_yaml_io.py::
  TestRegisterFromDataMatchesShimDecodedRegister` (2 methods) proves `Register.from_data`'s output
  is object-graph-equivalent (`to_yaml_data()`, `structured_name`, constraints, per-field
  `to_yaml_data()`, `next_field_index`, live-parent identity, bit-map destination set) to decoding
  the same document through the full, already-`io_model`-validated `RegisterMap.from_yaml_data`
  chain -- Case A a freshly-built map (structured-name parent, a `fixedAddress` constraint, one
  local + one global field, a field-level user param), Case B the canonical_id-fallback parent
  shape (`_RM5_1_ORDINARY_DOCUMENT_WITH_GLOBAL_FIELD_FIXTURE`, RM5.1's own fixture, reused). One
  known, pre-existing, unrelated gap was hit and worked around while writing these tests, not
  fixed: `Module.to_yaml_data()` already excludes `user_defined` (register- AND field-level) from
  its own encoding of each register (`exclude={"register": {"user_defined": True, "bit_fields":
  {"__all__": {"field": {"user_defined": True}}}}}`, predating this slice), so a register-level
  user-defined parameter never survives a REAL `Module`/`RegisterMap` round trip today regardless
  of `Register.from_data`'s own correctness -- confirmed independently against the current,
  unmodified `Module.to_yaml_data()` before concluding this, out of scope for RM5.3 (`Module`'s own
  retirement is RM5.4/5.5), and NOT something this slice's equivalence test asserts on. Register-
  level user-defined-parameter handling is instead pinned directly and independently by
  `tests/ci/unit/core/elements/register/test_register_data.py::TestRegisterFromData::
  test_user_defined_parameters_mirrored`. That same unit test file's `TestRegisterFromData` (8
  methods total) pins `from_data`'s own direct behavior (scalar wiring, structured_name/
  next_field_index consumed-not-recomputed, constraints present/absent, fields wired via
  `Field.from_data`, bit map matched via typed `BitMapData`, user-defined mirroring), and a new
  `TestRegisterYamlDataPreservesLegacyStrictnessAndNullTolerance` (5 methods) locks in the two
  decode-time-strictness preservations described above.

  Full `tests/ci/unit tests/ci/integration` green (1104 passed, 1 xfailed, 96.82% coverage);
  `ruff format`/`ruff check`/`mypy` clean. Sub-slice of Plan B (tasks.md §27.3); next order: RM5.4
  (retire `Module.from_yaml_data`/`acquire_*`).
- **RM5.4 -- retire `Module.from_yaml_data`/`acquire_*` (landed 2026-09-12).** Same shape one
  level up from RM5.3: new classmethod
  `Module.from_data(cls, model: ModuleData, memory_space, set_collection) -> Module`
  (`core/elements/module/_module.py`) builds a `Module` directly from an already-validated
  `io_model.ModuleData` -- constraints via `ConstraintsParameter.from_data`/`ConstraintTable.from_data`
  (the same helpers RM5.3 added, reused verbatim, no new constraint-parsing logic); scalars
  (`description`, `summary`, `name`) mirrored via the EXISTING `Module.__setitem__` (MN1/MN2/MN4's
  mirror-to-base logic already there); `name` is the one scalar handled specially --
  `Module.__setitem__` raises `ConfigurationError` for a non-`str` value on `description`/
  `summary`/`name` (MN4 hardening), and `ModuleData.name` is `Optional[str] = None` for a bare/
  nameless module, so `from_data` only calls `module["name"] = model.name` when `model.name is not
  None`, leaving the constructor's own already-correct `None` default in place otherwise (a bare
  `module["name"] = None` would incorrectly raise); `structured_name` and `next_register_index`
  CONSUMED directly from the model, never recomputed/backfilled -- both are already backfilled
  upstream by `io_model.RegisterMap.load()` for any document reaching this point via the real
  production path; the OLD `acquire_structured_name`'s own fallback backfill (using
  `set_collection.next_module_global_field_index` when the on-disk `structuredName` key was
  missing) is gone, on purpose -- same precedent RM5.3 established for `Register`'s analogous
  parent-module backfill fallback. Registers built via a NEW `RegisterInstance.from_data(model:
  RegisterData, memory_space, set_collection, parent=None) -> RegisterInstance`
  (`core/elements/register/_instance.py`), mirroring `RegisterInstance.from_yaml_data`'s existing
  shape one-for-one but calling `Register.from_data` instead of `Register.from_yaml_data` -- one
  per entry in `model.registers` (a list of `RegisterEncapsulation`, each `.register: RegisterData`),
  inserted directly into the `RegistersParameter` `ElementList` already created by `Module.__init__`
  (no wholesale replacement of that parameter object needed, unlike the legacy `acquire_registers`
  closure's own replace-then-repopulate pattern -- inserting into the constructor's already-fresh
  `ElementList` is behaviorally identical since nothing has mutated it yet, and matches
  `Register.from_data`'s own simpler "insert into the constructor's already-fresh `BitFieldsParameter`"
  precedent one level down). User params copied from `model.user_defined` directly (UD3's sweep
  already filtered it).

  **The MN11 invariant -- preserved, not "simplified away."** `instances` is deliberately NOT
  applied via `module["instances"] = model.instances`: `Module.__setitem__` mutates the
  already-constructed, already-observed `Parameter` object's `.value`, which unconditionally calls
  `notify_observers()` -- and that `Parameter` already has this module's own size-change observer
  wired to it from `__init__`. Firing that before this module has been chained to a
  `previous_element` (chaining happens later, only once the caller inserts the built module into an
  `ElementList` -- `Module.from_data` never does this itself) reaches `review_size_change()` with
  `self.__element[0].start_address` still `None`, which crashes for a module carrying a
  `fixedSizeMemoryUnits` constraint (see the MN11 bullet above for the original empirically-confirmed
  crash). `Module.from_data` reproduces MN11's exact three-part fix instead: replace
  `self.__core_data["instances"]` with a fresh, observer-less `Parameter(_, model.instances)`, THEN
  re-attach `self.__size_observer` to it, THEN mirror `model.instances` onto `self.__base.instances`
  directly (bypassing the notifying setter entirely). `__decode_module` (the only other place this
  three-part pattern used to live) is deleted in this slice, so `Module.from_data` is now the SOLE
  site of this pattern -- confirmed via a full-codebase grep, not assumed.

  **`Module.from_yaml_data` reduced to a thin adapter** (dict -> two decode-time strictness checks
  -> fold unknown keys into `userDefined` (module level, then recursively for each `registers[]`
  entry and each of ITS `bitFields[]` entries) -> `ModuleData.model_validate` -> `from_data`), same
  shape as `Field.from_yaml_data`/`Register.from_yaml_data`. Two decode-time rules preserved
  explicitly, same technique RM5.2/RM5.3 established:
  - A module document missing the `name` key ENTIRELY still raises
    `ParseError("Parameter is not in yaml data, 'name'")`, even though `ModuleData.name` is
    `Optional[str] = None` -- without this explicit check, retiring `acquire_name` would have
    silently turned an always-rejected input into an accepted one. A key present with an explicit
    `null` value is untouched by this check (unchanged: still accepted).
  - An explicit `null` for `description`/`summary`/`instances` (key present, value `None`) is
    deleted from the dict before `model_validate`, falling back to each field's pydantic default,
    matching legacy's tolerance for the exact same case -- `instances` is a THIRD such field beyond
    the `description`/`summary` pair RM5.2/RM5.3 already handled, since legacy's
    `integer_parameter(..., optional=True)` silently ignored (never raised on, never recorded) an
    explicit `instances: null` rather than treating it as an error, leaving the constructor default
    (`1`) in place -- the same end state as deleting the key and letting `ModuleData.instances: int
    = 1`'s own default apply.
  - A NEW third check beyond RM5.2/RM5.3's two: legacy `acquire_str_scalar` also explicitly
    type-checked `description`/`summary`/`name`, raising `ConfigurationError("Module {0} must be a
    string, not {1}")` for a non-`str` value (MN4 hardening, predates this slice) -- preserved
    verbatim ahead of `model_validate`, since a bare `pydantic.ValidationError` (which is what
    `ModuleData.model_validate` would raise instead, wrapped to `ConfigurationError(str(e))` by the
    adapter's own catch-all) does not contain the substring `"must be a string"` that a pre-existing
    test (`test_module_data.py`'s non-str-scalar regression test) asserts on -- without this check,
    the exception TYPE would stay `ConfigurationError` (still Category A, not a new divergence) but
    the MESSAGE would silently change, breaking that test's `match=` assertion. Recorded here as a
    Category A precedent-extension (RM5.1/RM5.2/RM5.3 already established "same exception type,
    different message, preserved explicitly where a test pins the message" as unremarkable), not a
    fresh sign-off item.

  **Fold-helper unification (prerequisite refactor, same commit).** RM5.3 flagged
  `Register`'s own top-level `__fold_user_defined` as near-verbatim duplication of
  `Field._fold_user_defined`'s algorithm, recommending a shared, model-class-parameterized helper
  before a third near-copy was needed for `ModuleData` here. That extraction landed as this
  slice's first step: `fold_user_defined(model_class: Type[pydantic.BaseModel], data: dict) -> dict`
  (`core/elements/base/_fold_user_defined.py`, re-exported from `core/elements/base/__init__.py`)
  generalizes the identical algorithm both classes had duplicated. `Field._fold_user_defined` is
  now a one-line delegate (`return fold_user_defined(FieldData, field_data)`), kept under its
  existing name/signature since `Register.from_yaml_data` still calls it cross-class for its own
  nested field folding; `Register.__fold_user_defined` (the private duplicate) is deleted entirely,
  its one call site now calling `fold_user_defined(RegisterData, register_data)` directly. New unit
  test `tests/ci/unit/core/elements/base/test_fold_user_defined.py` (6 methods) pins the shared
  helper's behavior directly against both `FieldData` and `RegisterData`. Pure refactor, no
  behavior change -- confirmed via the full suite staying green before `Module.from_data` touched
  anything.

  Nested fold traversal (module -> each register -> each register's bit fields) calls the shared
  `fold_user_defined(model_class, data)` helper directly for both `RegisterData` and `FieldData`,
  rather than delegating to
  `Register`'s or `Field`'s own fold entry points -- **architecture-reviewer flagged this as a
  missed generalization**: `Register.from_yaml_data` already encapsulates "fold a register block
  plus its nested field blocks" behind `Field._fold_user_defined` per field, and `Module.from_yaml_data`
  reaching two levels down to call `fold_user_defined(FieldData, ...)` directly (importing `FieldData`
  itself) breaks the one-level-of-knowledge layering RM5.2/RM5.3 established, and is a fourth
  near-copy of the same fold-traversal shape the just-landed helper extraction was meant to prevent.
  Suggested follow-up (not blocking, not done this slice): give `Register` its own
  `_fold_user_defined(register_data)` classmethod (symmetric with `Field._fold_user_defined`) that
  internally delegates to `Field._fold_user_defined` per `bitFields` entry, so `Module.from_yaml_data`
  can call `Register._fold_user_defined(register_block)` per entry and drop its own `FieldData`/
  `RegisterData` imports entirely. Tracked here for a later cleanup pass (RM5.5 or a dedicated
  follow-up), same disposition RM5.3's own near-verbatim-duplication finding got before this slice
  resolved it.

  **Section 6 sign-off -- resolved in this slice, per the per-slice rule.** No fresh sign-off
  required: the one Category B item (a module document omitting `constraints`/`registers` entirely)
  is the same gap RM5.1 already audited and got explicit user sign-off for, now also reachable via
  direct `Module.from_yaml_data` calls -- restated per precedent, not a new decision. The
  `name`-missing preservation and the `must be a string` message preservation above were specifically
  added to PREVENT new, un-signed-off divergences, not to request sign-off for a gratuitous
  permissiveness change.

  **Required proof of equivalence:** `tests/ci/integration/test_yaml_io.py::
  TestModuleFromDataMatchesShimDecodedModule` (4 methods) proves `Module.from_data`'s output is
  object-graph-equivalent (`to_yaml_data()` modulo live `_address`/`_spanMemoryUnits` keys that an
  unchained module cannot meaningfully populate, `structured_name`, constraints, per-register
  `to_yaml_data()`, `next_register_index`) to decoding the same document through the full,
  already-`io_model`-validated `RegisterMap.from_yaml_data` chain -- a basic case (one register, a
  `fixedAddress` constraint, a module-level user-defined parameter), **the MN11 case** (a
  multi-instance module, `instances=4`, reusing `TestMultiInstanceModuleRoundTrip`'s own
  wide-field fixture shape -- asserts `Module.from_data` does not raise and `instances` itself
  round-trips; realized multi-instance addressing is intentionally NOT asserted here since that
  requires chaining to a `previous_element`, which a standalone `from_data` call never does --
  `TestMultiInstanceModuleRoundTrip` itself, unmodified, remains the end-to-end proof for realized
  addressing and is confirmed still green), an empty case (no registers, no constraints), and a
  multiple-registers case. `tests/ci/unit/core/elements/module/test_module_data.py::TestModuleFromData`
  (11 methods) pins `from_data`'s own direct behavior (scalar wiring, `name=None` non-crash,
  structured_name/next_register_index consumed-not-recomputed, constraints present/absent, registers
  wired via `RegisterInstance.from_data`, multi-register ordering, user-defined mirroring, and the
  MN11 regression case directly: `instances=2` plus a `fixedSize` constraint must not raise).
  `tests/ci/unit/core/elements/register/test_register_instance.py::TestRegisterInstanceFromData`
  (2 methods) pins the new `RegisterInstance.from_data` wrapper directly.

  Full `tests/ci/unit tests/ci/integration` green (1127 passed, 1 xfailed, 96.44% coverage);
  `ruff format`/`ruff check`/`mypy` clean. Sub-slice of Plan B (tasks.md §27.4); next order: RM5.5
  (retire `RegisterMap`'s own remaining `acquire_*` + delete the RM5.1 shim's reparse step).
- **RM5.5 -- retire `RegisterMap.from_yaml_data`'s remaining `acquire_*` + delete the RM5.1
  shim's normalize-then-reparse step (landed 2026-09-12).** New classmethod
  `RegisterMap.from_data(cls, model: RegisterMapData) -> RegisterMap`
  (`registermap/core/_registermap.py`) builds a `RegisterMap` directly from an already-validated
  `io_model.RegisterMap` -- mirrors `Module.from_data`/`Register.from_data`/`Field.from_data`'s
  established shape one level up: memory space via RM5.0's `_wrap(model.memory_space)`
  (identity-sharing the already-validated model, graduating the RM5.1-deferred double-validation
  -- RM5.1's own bullet explicitly deferred this exact swap to "the slice that actually retires
  `RegisterMap`'s own `acquire_memory_space` closure", i.e. here), `description`/`summary` via the
  existing `this_map["description"] = model.description` mirror-to-base setter (RM3a's
  `__setitem__`, unchanged), `modules` built one `Module.from_data(module_encapsulation.module,
  memory_space, set_collection)` call per `model.modules` entry, inserted into a fresh
  `ModulesParameter(this_map)` (byte-for-byte the same "replace-then-repopulate" idiom the deleted
  `acquire_modules`/`ModulesParameter.from_yaml_data` closure already used -- not a behavior
  change, just relocated), `next_module_global_field_index` consumed directly off
  `model.next_module_global_field_index` (RM4's counter, already backfilled upstream by
  `io_model.RegisterMap.load()`), then `review_address_change()`/`review_size_change()` to
  propagate the freshly-chained module list, same as before.

  **`RegisterMap.from_yaml_data` reduced to a thin adapter**, same shape as
  `Field`/`Register`/`Module`'s own `from_yaml_data` (`registermap` key presence check,
  preserving the exact `ParseError("RegisterMap is not defined in yaml data")` message and the
  exact `optional=True` + key-missing fallthrough to a bare `cls()` -> `RegisterMapData.load(...)`
  -> `from_data(validated)`). **The RM5.1 shim is deleted in its entirety, not kept**: the
  `validated.model_dump(by_alias=True, exclude_none=True, mode="json")` call, the nested
  `flatten_user_defined()` walk, and all five `acquire_memory_space`/`acquire_description`/
  `acquire_modules`/`acquire_next_module_global_field_index`/`acquire_summary` closures are gone
  -- confirmed via a repo-wide grep that `flatten_user_defined` no longer appears anywhere except
  as historical commentary in the new equivalence test's docstring. The now-unused
  `from ..export.io.yaml.parameters.parse import integer_parameter` import (used only by the
  deleted `acquire_next_module_global_field_index` closure) is removed too. This is the slice
  where "the per-element `from_yaml_data` chain is retired" (design's stated RM5 goal) actually
  completes: every level (`Field`, `Register`, `Module`, `RegisterMap`) now reads its own
  already-validated `io_model` model directly, and no production decode path re-serializes a
  validated model back to a dict just to re-parse it.

  **Section 6 sign-off -- resolved in this slice, per the per-slice rule. No new divergence
  found.** This slice is purely a mechanical relocation of already-validated-model reads (memory
  space, `description`/`summary`, the module-count counter) that were previously round-tripped
  through `model_dump(exclude_none=True, mode="json")` and back -- none of `RegisterMapData`'s
  top-level fields are `Optional` (unlike the leaf-level `Optional` fields RM5.1-RM5.4 had to
  reason about), so nothing that survived the old shim's `exclude_none=True` dance could possibly
  produce a different accepted/rejected outcome now that the round trip is gone. The one pre-
  existing gap already catalogued (a document missing the top-level `modules` key entirely, or
  any `Optional`-typed leaf field) was already gated at RM5.1's `io_model.RegisterMap.load()` call
  -- unaffected by this slice, since validation *timing* is untouched here; only what happens
  *after* validation changes. `change-reviewer`/`architecture-reviewer`/`cleanliness-reviewer` each
  confirmed no new divergence and no scope creep beyond `RegisterMap.from_data`/`from_yaml_data`
  and the one new test class.

  **Known pre-existing wart, faithfully preserved (architecture-reviewer catch, non-blocking):**
  `RegisterMap.from_data` calls `cls()` first (running full `__init__`, including a throwaway
  default `MemoryConfiguration()` and `ModulesParameter`) and then overwrites
  `this_map.__memory_space`/`this_map.__data["modules"]` -- discarding the default-constructed
  objects (including an orphaned `size_observer` inside the discarded `ModulesParameter`) without
  unregistering their observers. This is byte-for-byte the same pattern the deleted
  `acquire_memory_space`/`acquire_modules` closures already had (both also ran after `this_map =
  cls()`), so it is not a regression this slice introduces -- just an existing wart faithfully
  relocated, not "simplified away." Left as a follow-up cleanup candidate, not blocking.

  **Stale docstring, not a regression (implementer catch, non-blocking):**
  `tests/ci/integration/test_yaml_io.py::TestIoModelValidationGateOrdering::
  test_from_yaml_data_validates_via_io_model_before_acquire_runs`'s docstring still describes
  `acquire_memory_space`'s call to `MemoryConfiguration.from_yaml_data` as "the first `acquire_*`
  closure `from_yaml_data` invokes" -- no longer literally true now that memory space is built via
  `MemoryConfiguration._wrap`, which the test's `monkeypatch` on `MemoryConfiguration.from_yaml_data`
  now simply never reaches. The test still passes unmodified: nothing calls the monkeypatched
  method, and `io_model.RegisterMap.load()` still raises `pydantic.ValidationError` for the same
  malformed document either way, so the assertion (`pytest.raises(pydantic.ValidationError)`)
  still holds for the right reason. Left as-is per instruction; a future doc-consistency pass may
  want to refresh the docstring's mechanism description.

  **Required proof of equivalence:** `tests/ci/integration/test_yaml_io.py::
  TestRegisterMapFromDataMatchesShimDecodedRegisterMap` (2 methods) proves `RegisterMap.from_data`'s
  output is object-graph-equivalent (`to_yaml_data()`, `next_module_global_field_index`, and the
  `memory.data is data.memory_space` identity-sharing invariant `TestRegisterMapDataMemorySpaceSharedAfterYamlDecode`
  already pins one level up) to decoding the same document through the full, still-shimmed (at
  RED-authorship time) `RegisterMap.from_yaml_data` chain -- a basic case (one module, one
  register, a `fixedAddress` constraint, a module-level user-defined parameter) and an empty-map
  edge case (no modules, no constraints). Deliberately minimal per this slice's own scope note:
  the full `tests/ci/integration` fixture suite (`_PRE_006_YAML_FIXTURE`, `TestMultiInstanceModuleRoundTrip`,
  every other whole-map round-trip test) already does most of the behavioral-equivalence proof
  work at this level, since every one of them now exercises `RegisterMap.from_data` for real
  (via the thin `from_yaml_data` adapter) on every load.

  Full `tests/ci/unit tests/ci/integration` green (1129 passed, 1 xfailed); coverage 95.08%
  (floor 90%); `ruff format`/`ruff check`/`mypy` clean. Sub-slice of Plan B (tasks.md §27.5); next
  order: RM5.6/task 27.6, the final §6 consolidation audit -- re-walks every RM5.1-RM5.5 divergence
  bullet to confirm each has a recorded sign-off and catches anything missed; doc-only unless a
  genuinely new divergence turns up, in which case that divergence gets its own sign-off before
  27.6 commits. This is the last RM5 sub-slice to touch `_registermap.py`'s decode path itself --
  RM6 (encode via `model_dump`, tasks.md §28) is the next code-touching slice, absorbing the
  cancelled RM3b.
- **Bugfix (found during RM5.6 audit) — `ModuleData`/`RegisterData` name-presence validation
  restored at model level (landed 2026-09-12).** RM5.5 (commit a0f52b9) moved the real
  production YAML validation path to `RegisterMapData.load()`'s single `model_validate` call,
  which bypassed the dict-level pre-checks in the previously-reachable `Module.from_yaml_data` /
  `Register.from_yaml_data` paths (registermap/core/elements/module/_module.py:864-865;
  registermap/core/elements/register/_register.py:975-976). With those checks unreachable, a
  nested module/register document omitting the `name` key entirely silently decoded as
  `name=None` (via the `name: Optional[str] = None` field default) instead of raising,
  regressing from pre-RM5.1 legacy behavior. Root cause: the presence check lived only at each
  class's separate direct-call dict entry-point, not in a pydantic model-level validator, so it
  could never fire when `model_validate` processed the nested tree in one pass. Fix:
  `@pydantic.model_validator(mode="before")` classmethod `_validate_name_present` added to both
  `ModuleData` (core/io_model/_module.py:56) and `RegisterData` (core/io_model/_register.py:67),
  checking `"name" in data` before pydantic's `Optional[str]` resolution can substitute `None`
  for a missing key — a `mode="after"` validator cannot distinguish "key omitted" from "key
  present with explicit null". The pre-existing dict-level checks in `Module.from_yaml_data` /
  `Register.from_yaml_data` were deliberately kept (not removed as redundant), because the
  passing unit test
  `tests/ci/unit/core/elements/register/test_register_data.py::TestRegisterYamlDataPreservesLegacyStrictnessAndNullTolerance::test_missing_name_key_raises_parse_error`
  calls `Register.from_yaml_data` directly with a missing-`name` dict and asserts the legacy
  `ParseError` type specifically (not pydantic `ValidationError`); that path is otherwise
  unreachable from production post-RM5.5 but still exercised by tests. This is a strictness
  improvement (rejects something that became wrongly permissive), restoring already-established
  pre-RM5.1 legacy behavior — not a new divergence. New integration tests
  `tests/ci/integration/test_yaml_io.py::TestIoModelMissingNameRaisesThroughRealLoadPath`
  (`test_missing_module_name_raises`, `test_missing_register_name_raises`) exercise the real
  `RegisterMap.from_yaml_data` path.

  Full `tests/ci/unit`/`tests/ci/integration` green (1041 passed, 90 passed + 1 xfailed); coverage
  95.01% (floor 90%); `ruff format`/`ruff check`/`mypy` clean.
- **RM5.6 -- final §6 consolidation audit (tasks.md §27.6, landed 2026-09-12).** Re-walked every
  RM5.1-RM5.5 `design.md` bullet's own "Section 6 sign-off" paragraph to confirm each recorded
  divergence has a disposition on file, per the per-slice rule (spec-reviewer catch, 2026-09-11):
  - RM5.1 -- Category A (detection point moves earlier, same before/after accept/reject status,
    exception type changes from `ParseError`/`ConfigurationError` to raw `pydantic.ValidationError`):
    recorded, no sign-off required (precedent-setting). Category B (a module/register document
    omitting `constraints`/`bitFields`/`registers` ENTIRELY, key missing outright, now rejected
    where it previously decoded with an empty collection): **user sign-off GRANTED 2026-09-11**,
    on the basis that this library's own exporter always emits those keys even when empty, so
    only a hand-edited/third-party document can hit the gap.
  - RM5.2 -- Category A restated one level down (`Field.from_yaml_data` reached directly, bypassing
    the top-level gate): no fresh sign-off, same disposition as RM5.1's own Category A.
  - RM5.3 -- Category B restated one level down (`Register.from_yaml_data` reached directly): no
    fresh sign-off, covered by RM5.1's grant.
  - RM5.4 -- Category B restated one level down (`Module.from_yaml_data` reached directly): no
    fresh sign-off, covered by RM5.1's grant. Category A precedent-extension (a non-`str`
    `description`/`summary`/`name` value's `ConfigurationError` message, not just its type,
    preserved verbatim ahead of `model_validate` so an existing test's `match=` assertion keeps
    passing): no fresh sign-off, same disposition as RM5.1's own Category A.
  - RM5.5 -- no new divergence found; confirmed by `change-reviewer`/`architecture-reviewer`/
    `cleanliness-reviewer` at the time.

  All five slices' sign-offs are accounted for; none was missing or deferred. This audit did
  surface one genuinely new item not caught by any prior slice's own review -- documented and
  fixed immediately above as this section's own "Bugfix (found during RM5.6 audit)" bullet (the
  `ModuleData`/`RegisterData` missing-`name` regression introduced by RM5.5's decode-path change).
  That fix is a strictness *restoration* (rejects something RM5.5 had accidentally made
  permissive again, back to the pre-RM5.1 legacy behavior already accounted for under RM5.1's own
  "Verified NOT a divergence" `name`-omission analysis), not a new permissiveness change, so it
  needed a regression test and a fix rather than a fresh §6 sign-off request.

  No code changes beyond the bugfix bullet's own diff; this slice itself is doc-only (the
  consolidation walk you are reading now) plus `tasks.md` §27.6 checked off. Full
  `tests/ci/unit tests/ci/integration` green (1131 passed, 1 xfailed); coverage 96.49% (floor
  90%); `ruff format`/`ruff check`/`mypy` clean. **Group RM5 (tasks.md §27, sub-slices
  RM5.0-RM5.6) complete.** Next order: RM6 (encode via `model_dump`, tasks.md §28), absorbing the
  cancelled RM3b.
- **RM6 -- encode via `model_dump` (tasks.md §28, landed 2026-09-12).** Replaced
  `RegisterMap.to_yaml_data()` and `Module.to_yaml_data()`'s hand-rolled per-element
  `__encode_*` parameter-loop chains (`Module.__encode_core_parameters`/
  `__encode_user_parameters`, deleted) with a whole-tree
  `self.data.model_dump(by_alias=True, exclude_none=True)` on the pydantic `io_model`
  backing store. `Register`/`Field`'s own standalone `to_yaml_data()`/
  `__encode_core_parameters` are untouched except one targeted fix (below) --
  retiring them is RN14/B11, separate slices gated on RM5, not RM6.
  - **Field serializers added, not mode-switching.** `BitMapData`
    (`destination_id`/`destination`/`source`), `RegisterData` (`structured_name`,
    `mode`), `ModuleData` (`structured_name`) each got a plain
    `@pydantic.field_serializer` forcing string output unconditionally (regardless
    of dump mode) -- extending the same pattern `FieldData.reset_value`'s
    `_serialize_reset_value` (HexInt) and `_serialize_parent`/
    `_serialize_structured_name` already used. This means a SINGLE outer
    python-mode `model_dump(by_alias=True, exclude_none=True)` renders the whole
    tree correctly: `HexInt` survives because nothing forces json mode, and
    `StructuredName`/`BitRangeData`/`Modes` are unconditionally stringified by
    their own field's serializer -- no RN11/RN12-style two-mode-split
    post-processing needed anywhere in the new code.
  - **`userDefined` empty-omission needed an explicit post-model_dump strip, not
    `exclude_none`.** Verified empirically: pydantic's `exclude_none=True` only
    omits a field whose *actual validated attribute value* is `None` -- it does not
    consult what a custom `field_serializer` returns. `user_defined` defaults to
    `dict` (`{}`), never `None`, so a `field_serializer` returning `None` when empty
    (the first approach tried) does NOT get excluded by `exclude_none=True`; the key
    stays present with a literal `null`. Fix: no serializer on `user_defined` at all
    (a plain dict serializes fine natively); instead, every `to_yaml_data()` call
    site does an explicit `if x.get("userDefined") == {}: del x["userDefined"]`
    after `model_dump()`, at module/register/field level. This closes
    `tests/ci/integration/test_yaml_io.py::TestRegisterAndFieldUserParamsSurviveWholeMapRoundTrip`
    (`xfail(strict=True)` since UD0/UD2; xfail marker removed, now a normal passing
    assertion) and lands UD0's sanctioned `userDefined:` on-disk relocation for real
    -- restating UD0's sign-off here per task 28.4's instruction, no fresh ask
    needed for that part.
  - **Computed keys: Option A, recompute-and-inject (user sign-off, task 28.4,
    2026-09-12).** Legacy emits four freshly-computed, `_`-prefixed informational
    keys on every save that no code reads back (Module: `_address`/
    `_spanMemoryUnits`; Register, nested under a module: `_address`/
    `_size_memory_units`); post-UD0 the models are `extra="ignore"` so a plain
    `model_dump()` never carries them. User explicitly chose to keep them
    byte-identical rather than drop-with-sign-off: both `to_yaml_data()` methods
    inject all four from live properties (`self.base_address`/
    `self.span_memory_units`/`live_register.start_address`/
    `live_register.size_memory_units`) after `model_dump()`. No §6 sign-off needed
    for this part -- output stays byte-identical.
  - **`name` needs the same unconditional-emit treatment as legacy's
    `_BASE_READ_KEYS` group.** Legacy's `name`/`description`/`summary`
    (`Module`/`Register` `_BASE_READ_KEYS`) are unconditionally emitted via
    `parameter(key, value)` even when the value is `None` (unlike `structuredName`/
    `parent`, which are genuinely omitted when unset via an explicit
    `if x is not None` guard) -- `description`/`summary` are never actually `None`
    at the attribute level (default `""`), but `name` (`Optional[str] = None`)
    genuinely can be, for a module/register that was never given one.
    `exclude_none=True` would otherwise drop `"name"` entirely in that case, and
    `from_yaml_data`'s `_validate_name_present` `mode="before"` validator (added
    RM5.4/RM5.6) raises `ParseError` if the key is *absent* (not merely `null`) --
    so both `to_yaml_data()` methods restore `dumped["name"]`/`register_dict["name"]`
    from the live object if `model_dump` dropped it, matching legacy's
    presence-not-value guarantee. Verified necessary (not defensive dead code) via
    `tests/ci/unit/core/elements/module/test_module.py::TestModule::test_review_address_change_empty_module_from_yaml`,
    a bare-module round trip that fails without this restoration.
  - **Shared per-register post-processing.** The per-register injection/
    restoration/strip block (above) is genuine duplication risk between
    `Module.to_yaml_data()` and `RegisterMap.to_yaml_data()` (not the usual
    acceptable per-class duplication this codebase tolerates, since it's the exact
    same logic, not two similar-but-distinct things) -- factored into one shared
    module-level function, `_encode_register_entry(register_entry, live_register)`
    in `core/elements/module/_module.py`, imported by `core/_registermap.py`. Also
    closed: `Module.to_yaml_data()` was redundantly re-running
    `__mirror_registers_to_base`/`__mirror_next_register_index_to_base`/
    `__mirror_user_params_to_base` explicitly immediately before reading
    `self.data`, which already re-runs the first two internally (B7.5 pattern) and
    the third is unconditionally fresh anyway (`Module.__setitem__` mirrors user
    params immediately on every write) -- removed, now consistent with
    `RegisterMap.to_yaml_data()`'s existing single-`self.data`-read style. This is
    the consolidation this design.md's own earlier RM3a/RM3b bullets anticipated
    ("RM6 should dump from `__base` after one explicit recursive pass ... not stack
    them").
  - **Absorbs the cancelled RM3b.** The top-level `modules` list is no longer
    assembled via `[m.to_yaml_data() for m in live]` (`ModulesParameter.to_yaml_data()`'s
    old call site) -- `RegisterMap.to_yaml_data()` now dumps
    `self.data.model_dump(...)` directly, covering `modules` (and everything nested
    under it) as part of the single whole-tree call, exactly as RM3b's cancellation
    anticipated.
  - **§6 alias audit (task 28.3): clean, no gaps found.** Every `io_model` field
    legacy serialized under a camelCase key already carried the matching
    `pydantic.Field(alias=...)` -- `FieldData`, `RegisterData`,
    `MemoryConfiguration`, `ConstraintCollection`, `BitMapData`, `ModuleData`,
    `io_model.RegisterMap` all audited, no fix needed.
  - **RM6 consolidation checklist: partially deferred.** Folding
    `io_model/_registermap.py`'s `load()` two parallel 3-level walks (the
    pre-`model_validate` `userDefined`-sweep and the post-validate
    `structured_name` backfill) into one traversal, and dropping the sweep's
    `bitFields`/`bit_fields` dual-key accommodation, were both explicitly out of
    scope for this slice's GREEN gate (decode-side readability cleanups, not
    required for byte-identical encode output) and were not attempted -- left for a
    future slice/cleanup pass.
  - Full `tests/ci/unit`+`tests/ci/integration` green (1133 passed),
    `ruff format`/`ruff check`/`mypy` clean, coverage 94.85% (floor 90%). Export
    harness (`make -C tests/ci/export/{c,cpp} all`) fails identically with or
    without this change (confirmed via `git stash`) -- pre-existing local
    toolchain/platform issues (a stricter clang rejecting `volatile` anonymous
    bitfields, and Catch's `int $3` x86 debugger-trap inline asm being unavailable
    on this machine's architecture), not a regression; the exporter reads resolved
    Python properties, not YAML, and is unaffected by this slice as expected.
  - `docs/user-defined-parameters.rst` updated with one sentence noting the
    on-disk `userDefined:` nesting (task 28.5).
  - Next order: RM7 (retire the legacy layer, tasks.md §29) -- the shared
    `_encode_register_entry` helper and the now-single-call-site `Module`/
    `RegisterMap` `to_yaml_data()` methods are the end state RM7 inherits;
    `Register`/`Field`'s own `to_yaml_data()`/`__encode_core_parameters` remain
    live (still exercised standalone) until RN14/B11 retire them.
  - **Bugfix (found during RM7 batch 1, landed 2026-09-12) -- `memory_space`'s
    `addressBits`/`pageSizeMemoryUnits` silently stopped serializing when
    unset.** `exclude_none=True` on the whole-tree `model_dump` call applies
    recursively, so it also stripped `MemoryConfiguration`'s two `Optional`
    fields (`address_bits`/`page_size_memory_units`, both default `None`)
    whenever unset -- missed by this slice's own §6 alias audit (task 28.3
    checked *aliases*, not null-preservation) and not caught by `tests/ci/unit`/
    `tests/ci/integration` (no fixture asserted on the explicit-null shape),
    only surfacing via `tests/ci/export/yaml`'s `expected-export.yml` diff,
    which RM6's own verification pass never ran (it only ran the C/C++ export
    harness, which is toolchain-gated and doesn't touch YAML shape). Legacy's
    deleted `MemoryConfiguration.to_yaml_data()` (`model_dump(by_alias=True)`,
    no `exclude_none`) always emitted both keys explicitly as `null` --
    confirmed as the intended shape by `expected-export.yml`, which RM7 batch 1
    would otherwise have silently gone out of sync with. Fix:
    `RegisterMap.to_yaml_data()` unconditionally re-injects
    `dumped["memory_space"]["addressBits"]`/`["pageSizeMemoryUnits"]` from
    `base.memory_space.address_bits`/`.page_size_memory_units` immediately
    after `model_dump()`, same pattern as the computed-key/`name` restoration
    above. This is a byte-identical restoration, not a new §6 divergence --
    unlike `description`/`summary` (RN4/MN4/RM3a precedent: omitted key
    normalizes to `""`), memory_space's optional fields keep their
    pre-existing null-preserving shape; no fresh sign-off needed. New
    regression tests
    `tests/ci/integration/test_yaml_io.py::TestMemorySpaceOptionalFieldsAlwaysSerializeExplicitly`
    (2 methods, RED confirmed before the fix: `KeyError: 'addressBits'`)
    pin both the unset-stays-null case and the set-value-still-serializes
    case. `tests/ci/export/yaml`'s `test-export.yml`/`expected-export.yml`
    diff independently re-verified matching byte-for-byte after the fix. Full
    `tests/ci/unit`+`tests/ci/integration` green (1127 passed); `ruff format`/
    `ruff check`/`mypy` clean.
- **Group UD / Slice UD0 — `userDefined` model field + `io_model.RegisterMap.load()` upgrade
  sweep (landed 2026-09-10, staged).** `ModuleData` / `RegisterData` / `FieldData`
  (`core/io_model/_module.py` / `_register.py` / `_field.py`) each gain a declared
  `user_defined: dict[str, typing.Any] = pydantic.Field(default_factory=dict, alias="userDefined")`
  and switch `model_config` `extra="allow"` → `extra="ignore"`. `io_model.RegisterMap.load()`
  gains a raw-dict tree walk BEFORE `model_validate` (on a `copy.deepcopy` of the input, so the
  existing `test_original_input_dict_is_not_mutated` guard still holds), mirroring the existing
  validated-model walk (map → modules → registers → bit_fields, unwrapping the
  `module`/`register`/`field` encapsulation key at each level): per element block it folds every
  key that is neither a known key of that block's model nor `_`-prefixed into
  `block["userDefined"]`. Does not descend into `instances` / `constraints` / `bitmap`.
  - **Known-key technique — divergence from the planned formula (architecture + change
    reviewers).** tasks.md §26a.4 / the UD0 forward bullet specified the per-level known set as
    `{(f.alias or n) for n, f in Model.model_fields.items()} | {"userDefined"}` (alias-only
    where an alias exists). Implemented instead as the **superset**
    `set(Model.model_fields) | {f.alias for f in Model.model_fields.values() if f.alias} | {"userDefined"}`
    (field names ∪ aliases ∪ `"userDefined"`), derived at runtime from `Model.model_fields` —
    this set + the one `startswith("_")` check replace every scattered legacy `_`-prefix filter.
    Rationale: RM0 routed `load()` through `model_validate` with `populate_by_name=True`, so a
    snake_case field-name key (`bit_fields`, `reset_value`, `structured_name`) is valid input;
    the alias-only formula omits those and would misfile them under `userDefined`, then fail
    validation on the now-missing required field (and break the snake_case `TestRegisterMapLoad`
    fixtures RM0 sanctioned). The superset sweeps strictly fewer keys and never misfiles a real
    key. Narrow residual cost: a user param whose name collides with a pydantic field name is
    validated/coerced as that declared field (as it already was under `extra="allow"` +
    `populate_by_name`), not preserved verbatim. tasks.md §26a.4 updated to the superset.
  - **§6 sign-off (task 26a.3) — GRANTED by the user 2026-09-10, recorded verbatim.** On a
    module/register/field block, any key not in that element's declared schema and not
    `_`-prefixed relocates from a bare top-level key to an entry under a `userDefined:` mapping
    in the same block; key names / values / types unchanged (indent-only); Python API
    (`element['x']`, `.user_parameters`) unchanged; old files still load via the `load()` sweep
    (nothing dropped); on-disk shape does not change until RM6 (UD0–UD3 byte-identical on disk);
    narrow forward-compat regression accepted (an older post-UD0 build round-tripping a
    newer-schema file misfiles the new declared key under `userDefined:`).
  - **Sole-entry-point audit (task 26a.2) — PASSED.** `ModuleData` / `RegisterData` / `FieldData`
    are only ever constructed via direct keyword-arg constructors (`_module.py:188`,
    `_register.py:202`, `_field.py:117` and `:221`). The only `model_validate` calls in `core/`
    are `RegisterMap.model_validate` (inside `load()` — the swept path), `MemoryConfigurationBase`,
    and `ConstraintCollection`; none of the three sub-models. `io_model.RegisterMap.load()` is
    therefore the sole raw-dict → `model_validate` entry point for these models. A code comment
    at the sweep records that any future raw-dict validate site for these models must route
    through the sweep or replicate it, or `extra="ignore"` silently drops user params.
  - **Byte-identical held.** Legacy `acquire_user_*` / `__encode_user_parameters` paths
    untouched; no `_BASE_*` entry; `_PHANTOM_USER_PARAM_ON_DISK_KEYS` frozensets untouched
    (`_field.py` still has none — its latent phantom-capture bug stays for RM5's model_extra-free
    decode to close, per the UD1–UD3 bullet). Only legacy-side change: the MN8 (`_module.py`) and
    RN11 (`_register.py`) io_model serialize-flip `model_dump` calls now `exclude` the new
    `user_defined` field (`_module.py`: nested `exclude={"register": {"bit_map": True,
    "user_defined": True, "bit_fields": {"__all__": {"field": {"user_defined": True}}}}}`;
    `_register.py`: `exclude={"field": {"user_defined"}}`) — load-bearing, not defensive:
    `default_factory=dict` + `exclude_none` means `model_dump` would otherwise emit
    `userDefined: {}` on every register/field and fail
    `test_module_registers_round_trip_byte_identical`. RM6 deletes both branches.
  - **`extra="ignore"` side effect (asserted, no encode impact).** `ModuleData.model_dump()` /
    `RegisterData.model_dump()` no longer carry `_address` / `_spanMemoryUnits` /
    `_size_memory_units` in `model_extra` — `TestModuleDataLegacyOmitGuard` /
    `TestRegisterDataLegacyOmitGuard` updated to assert absence. Zero encode effect: the legacy
    encoder emits those from live properties, never from `model_extra`. This pre-resolves the RM6
    task 28.4 stale-vs-omitted ambiguity for the computed `_` keys — post-UD0 `model_dump` never
    carries them, so RM6 must recompute-and-inject (or drop with §6 sign-off).
  - **Pre-existing whole-map limitation (NOT a UD0 regression) — CLOSED ONLY AT RM6, NOT by
    UD1+UD2.** `Module.__encode_core_parameters`'s MN8 `registers` branch rebuilds the
    module-level register list purely from the io_model (`RegisterData`), which pre-UD1/UD2
    carries no user params — so a user parameter set on a register or field via
    `element['x'] = …` is already dropped from a whole-map `to_yaml_data()` at HEAD (only
    module-level params survive that path; isolated `Field.to_yaml_data()` still round-trips
    them). UD0 is byte-identical to that lossy baseline. UD1/UD2 mirror the params onto the
    models (`field.data.user_defined` / `register.data.user_defined` are correctly populated
    after UD1/UD2), but that alone does NOT flip this — the MN8 `registers` branch (`_module.py`)
    and the RN11 serialize-flip branch (`_register.py`) both call `model_dump(...,
    exclude={"user_defined": True, ...})` on the pydantic snapshot, and that exclude is
    load-bearing (not defensive): `default_factory=dict` + `exclude_none` would otherwise emit
    `userDefined: {}` on every register/field regardless of content, breaking byte-identical
    YAML for the common no-user-params case. So the mirrored data exists but nothing reads it at
    whole-map encode time until RM6 replaces this whole per-element `__encode_*`/`model_dump`-
    with-excludes chain with a single recursive `model_dump` (task 28.2) — **that is the actual
    fix**, verified empirically post-UD2 (2026-09-11): `register.data.user_defined` correctly
    shows `{"registerMeta": "rv"}` but the whole-map round trip still raises `KeyError:
    'Register parameter not in core or user data, registerMeta'` on reload. Also: `Field._commit_base`
    (and the `Register`/`Module` `*Data` rebuild equivalents) reconstruct `__base` without
    carrying `user_defined` — UD1 added `user_defined=` there for `Field`; `Register`/`Module`
    have no equivalent rebuild site to fix (confirmed for `Register` in UD2 — `RegisterData` is
    constructed exactly once, in `__init__`, never rebuilt). **Tracked by
    `tests/ci/integration/test_yaml_io.py::TestRegisterAndFieldUserParamsSurviveWholeMapRoundTrip`
    — `xfail(strict=True)` added in UD0; stays `xfail` through UD1 and UD2 (both correctly landed,
    neither claims to close this); promote it to a normal assertion only at RM6, once the MN8/RN11
    excludes are removed and the whole-tree `model_dump` actually emits the flattened/relocated
    user params** (independently reproduced 2026-09-10 pre-UD1/UD2: module param survives,
    register + field params `KeyError` on reload; re-confirmed 2026-09-11 post-UD1+UD2: identical
    `KeyError` — the mirrors alone change nothing about this specific symptom, as expected).
  - **Tests.** RED (task 26a.1, confirmed failing on `AttributeError: 'RegisterData' object has
    no attribute 'user_defined'` / `KeyError: 'userDefined'`):
    `tests/ci/unit/core/io_model/test_registermap.py::TestRegisterMapLoadUserDefinedSweep` —
    `test_unknown_key_swept_into_user_defined_on_every_element_level`,
    `test_swept_key_dumps_under_user_defined_alias_not_top_level`,
    `test_underscore_prefixed_key_is_not_swept`,
    `test_typo_of_a_real_key_round_trips_under_user_defined`. The 3 `Test*DataUserDefinedParameters`
    (`test_{module,register,field}.py`) rewritten for the declared-field shape (task 26a.5); no
    `tests/ci/**/*.yml` fixture carries a user param;
    `tests/ci/unit/core/elements/field/test_yaml_io.py`'s Field-level legacy user-param
    round-trip is unchanged and green. §8 guard (task 26a.6):
    `tests/ci/integration/test_yaml_io.py::TestUserDefinedParametersRoundTrip`. Full
    `pytest tests/ci/unit tests/ci/integration`: 1067 passed, 1 xfailed; ruff/mypy clean; unit
    coverage 95.6% (floor 90).
  - **RM6 checklist additions (architecture-reviewer).** When RM6 consolidates: (i) fold the
    `load()` raw-dict sweep walk into the single validated-model traversal (two parallel 3-deep
    walks today); (ii) drop the `bitFields`/`bit_fields` dual-key accommodation in the sweep — it
    exists only for snake_case test fixtures, not the on-disk shape RM0 pinned.
- **Group UD / Slice UD1 — `Field` user-param encode mirror (landed 2026-09-10, staged).**
  Capability slice, exact RN13/MN9/RM4 shape. New private `Field.__mirror_user_params_to_base()`
  (`core/elements/field/_field.py`) — clear-and-rebuild
  `self.__base.user_defined = {k: p.value for k, p in self.__user_data.items()}` (dict comprehension
  preserves the `__user_data` OrderedDict's insertion order). Called from three sites, matching the
  `__mirror_parent_to_base` (B8) precedent directly above it: the `__setitem__` user-param branch, the
  `acquire_user_parameters` decode closure (throwaway scaffolding — RM5's decode inversion deletes that
  closure and populates `__user_data` from `model.user_defined`), and an encode-time re-run in
  `__encode_core_parameters` next to the existing `__mirror_parent_to_base()` call. `Field._commit_base`
  — which rebuilds `self.__base = FieldData(...)` from scratch on every `reset_value`/`size` write — now
  carries `user_defined=base.user_defined`; without it a later `f["size"] = N` wiped the mirror (flagged
  in the UD0 status-log bullet). `Field.__init__`'s `FieldData(...)` left as-is (constructs empty, no user
  params yet). Legacy `Field.__encode_user_parameters` / `to_yaml_data` UNCHANGED — still emit from
  `__user_data` at top level; RM6's `model_dump` is what makes `userDefined` the on-disk form.
  Byte-identical YAML confirmed (HEAD-vs-working diff on an API-built map with field user params + a global
  field; `TestRegisterMapByteIdenticalRoundTrip` and MN8 `TestModuleRegistersSerializedRepresentation`
  green). RED (task 26b.1): unit assertions that `field.data.user_defined` stays `{}` after
  `field["myKey"] = "v"` and after `Field.from_yaml_data(<field dict with a user param>)` — both failed
  `assert {} == {'myKey': 'v'}`; landed as `test_field_data.py::TestFieldUserDefinedMirror` (3 methods,
  consolidated next to B8's `TestFieldParentSerializeFlip` per cleanliness-reviewer; the third method
  `test_user_defined_survives_commit_base_rebuild_on_size_write` pins the `_commit_base` carry — fails
  `assert {} == {'meta': 1}` without it, per change + architecture reviewers). Full
  `pytest tests/ci/unit tests/ci/integration`: 1070 passed, 2 xfailed; ruff/mypy clean; unit coverage
  95.6% (floor 90); `pre-commit run --all-files` green. **Correction (made during UD2, 2026-09-11):**
  this bullet originally claimed "UD2 flips it (register half)" for the
  `TestRegisterAndFieldUserParamsSurviveWholeMapRoundTrip` xfail — that was wrong, written before
  either slice was checked against the actual whole-map encode path. See the corrected UD0 status
  bullet above and the UD2 bullet below: the xfail is closed only at RM6, not by UD1+UD2.
- **Group UD / Slice UD2 — `Register` user-param encode mirror (landed 2026-09-11, staged).**
  Capability slice, exact UD1/RN13/MN9/RM4 shape, one level up. New private
  `Register.__mirror_user_params_to_base()` (`core/elements/register/_register.py`) —
  clear-and-rebuild `self.__base.user_defined = {k: p.value for k, p in self.__user_data.items()}`
  (dict comprehension preserves the `__user_data` OrderedDict's insertion order). Called from
  three sites, matching UD1: the `__setitem__` user-param branch, the
  `acquire_user_defined_parameters` decode closure (throwaway scaffolding — RM5's decode inversion
  deletes it), and an encode-time re-run in `__encode_core_parameters` next to the existing
  `__mirror_bit_fields_to_base()` / `__mirror_bit_map_to_base()` / `__mirror_next_field_index_to_base()`
  re-runs. **Difference from UD1: no `_commit_base`-style carry needed.** Unlike `Field`,
  `RegisterData` (`self.__base`) is constructed exactly once, in `Register.__init__`, and never
  rebuilt from scratch elsewhere in `_register.py` — grep-confirmed only one `RegisterData(` call
  site — so there is no UD1-style "rebuild wipes the mirror" gotcha to guard against; the RED tests
  correspondingly have 2 methods, not 3 (no "survives rebuild" case). `_PHANTOM_USER_PARAM_ON_DISK_KEYS`
  untouched (legacy-decode-only, RM5 obviates it). Legacy `Register.__encode_user_parameters` /
  `to_yaml_data` UNCHANGED — still emit from `__user_data` at top level.
  Byte-identical YAML confirmed (HEAD-vs-working diff on an API-built map with a register user
  param; `TestRegisterMapByteIdenticalRoundTrip` and MN8 `TestModuleRegistersSerializedRepresentation`
  green). RED (task 26c.1): unit assertions that `register.data.user_defined` stays `{}` after
  `register["myKey"] = "v"` and after `Register.from_yaml_data(<register dict with a user param>)`
  — both failed `assert {} == {'myKey': 'v'}`; landed as
  `test_register_data.py::TestRegisterUserDefinedMirror` (2 methods, appended to the existing
  `RegisterData`-focused test module). Full `pytest tests/ci/unit tests/ci/integration`: 1072
  passed, 2 xfailed; ruff/mypy clean; unit coverage 95.6% (floor 90); `pre-commit run --all-files`
  green.
  **Finding (verified empirically, not assumed from docs): the whole-map xfail
  `TestRegisterAndFieldUserParamsSurviveWholeMapRoundTrip` does NOT flip after UD1+UD2 — it was
  never going to.** The task brief for this slice inherited the UD1 bullet's incorrect "UD2 flips
  it" claim; running the test with `--runxfail` shows it still genuinely fails with `KeyError:
  'Register parameter not in core or user data, registerMeta (m1.r1)'`, not merely stays
  xfail-marked. Root cause confirmed by direct inspection and a standalone repro script: the
  whole-map encode path (`Module.__encode_core_parameters`'s MN8 `registers` branch, `_module.py`)
  builds its register list via `register_encapsulation.model_dump(..., exclude={"register":
  {"user_defined": True, "bit_fields": {"__all__": {"field": {"user_defined": True}}}}})` — it
  unconditionally excludes `user_defined` from both the register and every nested field at the
  pydantic-dump level, regardless of whether the mirror is populated. That exclude is load-bearing,
  not defensive (see the UD0 status bullet above): removing it naively would emit `userDefined: {}`
  on every register/field and break byte-identical YAML for the ordinary no-user-params case. Fixing
  this for real requires RM6's planned rework (task 28.2: replace the whole per-element
  `__encode_*`/`model_dump`-with-excludes chain with a single recursive `model_dump` of the whole
  tree) — it is not a capability-slice-sized change, and doing it here would have meant redesigning
  the MN8/RN11 encode branches mid-slice. Corrected in this same commit: the UD0 bullet's
  "Tracked by ..." sentence and the UD1 bullet's "UD2 flips it" claim (both above), and a new note
  on tasks.md task 28.2 (RM6) pointing at the exact `exclude=` clauses that must be replaced. The
  whole-map xfail test itself is left completely untouched — still `xfail(strict=True)`, no
  docstring change — since it is not actually closed. See the corrected UD0 bullet above for the
  full mechanism and the empirical evidence (`register.data.user_defined` correctly shows
  `{"registerMeta": "rv"}`; the whole-map round trip still drops it).
- **Group UD / Slice UD3 — `Module` user-param encode mirror (landed 2026-09-11, staged) —
  Group UD complete.** Capability slice, exact UD1/UD2/RN13/MN9/RM4 shape, one level up from
  `Register`. New private `Module.__mirror_user_params_to_base()`
  (`core/elements/module/_module.py`) — clear-and-rebuild
  `self.__base.user_defined = {k: p.value for k, p in self.__user_data.items()}` (dict
  comprehension preserves the `__user_data` dict's insertion order). Called from three sites,
  matching UD2: the `__setitem__` user-param branch, the `acquire_user_defined_parameters`
  decode closure inside `__decode_module` (throwaway scaffolding — RM5's decode inversion
  deletes it), and an encode-time re-run in `__encode_core_parameters` next to the existing
  `__mirror_registers_to_base()` / `__mirror_next_register_index_to_base()` re-runs. **No
  `_commit_base`-style carry needed, same asymmetry as UD2 (unlike UD1/`Field`)** —
  `ModuleData` (`self.__base`) is constructed exactly once, in `Module.__init__`, and never
  rebuilt from scratch elsewhere in `_module.py` — grep-confirmed only one `ModuleData(` call
  site (architecture-reviewer independently re-confirmed this) — so there is no UD1-style
  "rebuild wipes the mirror" gotcha to guard against; the RED tests correspondingly have 2
  methods, not 3 (no "survives rebuild" case). `_PHANTOM_USER_PARAM_ON_DISK_KEYS` untouched
  (legacy-decode-only, RM5 obviates it). Legacy `Module.__encode_user_parameters` /
  `to_yaml_data` UNCHANGED — still emit from `__user_data` at top level.
  Byte-identical YAML confirmed via `git worktree add` against HEAD (not `git stash` — avoided
  per project guidance that stash has previously desynced the index on a staged slice) running
  an identical map-construction script (module + register + field user params, a constraint,
  nested fields) in both the HEAD worktree and the working tree and diffing the two
  `to_yaml_data()`/`yaml.dump()` outputs byte-for-byte: empty diff.
  `TestRegisterMapByteIdenticalRoundTrip` and MN8 `TestModuleRegistersSerializedRepresentation`
  both green. RED (task 26d.1): unit assertions that `module.data.user_defined` stays `{}`
  after `module["myKey"] = "v"` and after `Module.from_yaml_data(<module dict with a user
  param>)` — both failed `assert {} == {'myKey': 'v'}`; landed as
  `test_module_data.py::TestModuleUserDefinedMirror` (2 methods, appended to the existing
  `ModuleData`-focused test module). Full `pytest tests/ci/unit tests/ci/integration`: 1074
  passed, 2 xfailed; ruff/mypy clean; unit coverage 97.1% (floor 90); `pre-commit run
  --all-files` green.
  **Confirmed, not re-litigated: the whole-map xfail
  `TestRegisterAndFieldUserParamsSurviveWholeMapRoundTrip` does NOT flip here either, and was
  never expected to** — UD3 only mirrors `Module`'s own top-level user params (which already
  survived the whole-map round trip before Group UD started; `Module`'s own
  `__encode_user_parameters`/`to_yaml_data` was always unaffected by the MN8/RN11
  `exclude={"user_defined": True, ...}` clauses, since those clauses only strip user params
  nested *inside* the `registers`/`bit_fields` snapshot, not `Module`'s own top-level ones).
  The xfail is about `Register`/`Field` user params specifically, and is closed only at RM6
  (task 28.2 — see the UD2 bullet above for the exact mechanism and the flagged `exclude=`
  clauses). The xfail test itself is left completely untouched.
  **Group UD is now complete: UD0, UD1, UD2, UD3 all landed, staged as four separate commits**
  (`11b1666`, `9bb8c9e`, `55d36d7`, and this slice). `userDefined:` isolation plus the
  `Field`/`Register`/`Module` encode mirrors are all in place; RM5's decode inversion (task 27)
  is unblocked to proceed next.
- **`io_model` schema exists** for `RegisterMap`, `MemoryConfiguration`, `ModuleEncapsulation`,
  `Register`, `Field`, `BitMap` — but not every corresponding `core/elements/` class has
  been switched to wrap it yet. Check `core/elements/{module,register,field}/*.py` for
  whether a given class still owns its data directly in a `Parameter` dict (not yet migrated)
  or holds a private `io_model`-derived `__base` (migrated) before assuming either state.

## Constraint interactions

N/A for the migration mechanism itself — a slice only mirrors the *serialized* constraint
representation (`ConstraintTable.to_yaml_data()` → `ConstraintCollection`) onto a pydantic
snapshot. The live `ConstraintTable` / `AlignmentMemoryUnits` / `FixedAddress` /
`FixedSizeMemoryUnits` objects and their `ConstraintObserver` self-validation against the memory
space (constitution §3) are untouched, and `module["constraints"]` / `register["constraints"]`
keep returning the live table (live-collaborator rule). The write-through direction reuses the
generic `constraints_change_notifier` + `ConstraintsChangeObserver` that RN5 added to
`core/observer/_constraints.py` — MN5 wires the same into `Module`; no new observer type.

## Remaining migration slices

The forward plan to finish the migration. Same discipline as the slices already shipped: one
class-and-concern per slice, one commit, each slice keeps every existing test green and adds
tests directly against the `io_model` model plus a `tests/ci/integration/` round-trip check
for any serialization-shape risk. `tasks.md` in this directory breaks these into red-green
steps.

Four patterns govern every slice below and are not re-litigated per slice:

- **Capability-slice before read-flip.** A slice that teaches the `io_model` model to *hold* a
  value (write-through mirror, model field, serializer) lands and is verified before any later
  slice *reads* that value on the serialize path. RN6/RN7 (mirror) → RN8/RN11 (flip) is the
  template.
- **Live-collaborator keys keep `__getitem__` legacy.** A key whose value is a live object other
  code calls methods on (a `ConstraintTable`, a `BitMap`, the live `Field`/`RegisterInstance`
  dict) moves only its *serialized/introspected* representation to the pydantic snapshot; the
  `__getitem__`/property access stays on the legacy object. Established by RN8, reaffirmed RN11.
- **Mirror recomputes fresh, never trusts a stale write-through.** RN10/RN11 both had to
  recompute a derived value (`parent`, `bit_map` destination) at mirror time rather than copy
  whatever the model happened to hold. Any new mirror does the same.
- **Mirror freshness at serialize time is the mirror's responsibility, not the caller's**
  (added after architecture review of this plan). A mirror that runs only at mutation sites
  (`add_field`, decode) goes stale when a child mutates later — e.g. `f["size"] = 8` after
  `add_field`, because `Field._commit_base` *reassigns* `self.__base` and the parent captured
  the old object. RN11's `fields` serialize-flip already reads a snapshot that can be stale this
  way. **The fix — the only one this plan adopts — is: a serialize-flipped collection key
  re-runs its mirror at encode time** (in `core_parameters` / `__encode_*` today; see RM6 for
  the `model_dump` era). The observer-driven alternative is rejected, not deferred: `Field`
  exposes only `size_change_notifier` + address notifiers, so an observer-driven `bit_fields`
  mirror would miss `description`/`name`/`reset_value`/`parent` edits, and closing that would
  mean first adding a generic "field-data-changed" notifier on the RN5
  `constraints_change_notifier` precedent — more work, more surface, for no gain over the
  encode-time re-run. Slice **B7.5** lands the encode-time re-run for the one collection key
  already flipped (`bit_fields`, RN11) + a regression test for its stale-snapshot case, before
  Group M builds deeper collection mirrors; each later flip (RN12, MN7, MN8, RM2) adds its own
  key's encode-time re-run as part of that slice.

### Group F — finish `Field` (`core/elements/field/_field.py`)

- **B7.5 — mirror-freshness fix (prerequisite for the collection slices).** Add a failing
  regression test: build a register, `add_field("f", size=4)`, then `f["size"] = 8`, and assert
  `register.to_yaml_data()` reflects size 8 (today it can serialize the stale mirror). Fix by
  re-running `Register.__mirror_bit_fields_to_base` (and, once they exist, the `Module` /
  `RegisterMap` collection mirrors) at encode time, or by observer-driving the mirror off the
  child's `size_change_notifier`. This establishes the fourth governing pattern above in code.
- **B7.6 — sub-model required-field audit for the legacy-omit case (prerequisite for RM0/RM5).**
  `FieldData.parent` (`io_model/_field.py:72`) is a required field with no `= None` default, so
  `model_validate` of a genuine legacy global-field dict (which omits `parent`) raises
  `ValidationError` — verified by execution during architecture review; also corrects the stale
  B7 status note above. Give `FieldData.parent` a `None` default. Then audit every other
  sub-model required field against what the legacy encoder actually omits: `RegisterData.constraints`
  / `bit_fields` / `bit_map` are safe (legacy always emits `constraints: {}` / `bitFields: []` /
  `bitmap: []`), but re-confirm for `MemoryConfiguration`, `ConstraintCollection`, `BitMapData`,
  `ModuleData` (after MN0), and `io_model.RegisterMap`. Any field the legacy encoder can omit
  needs a default or `Optional`. Feeds RM5 prereq 5.
- **B8 — `parent` serialize-flip.** `Field.__encode_core_parameters` currently computes the
  `parent` YAML value fresh from the live `self.__parent_register` and ignores `FieldData.parent`.
  Move the serialized representation to read `FieldData.parent` (kept accurate by a
  recompute-fresh mirror at every `__parent_register` reassignment — `record_parent`,
  `convert_to_local`, `convert_to_global` — mirroring RN11's `__mirror_bit_fields_to_base`
  fix, and re-run at encode time per B7.5). `Field.parent` the property still returns the live
  register object (live-collaborator rule). `_coerce_parent`/`_serialize_parent` already accept
  structured-name-or-canonical-id and emit a plain string, and legacy omits `parent` entirely
  for globals — verify byte-identical YAML including the global-field omission. After the
  serialized representation moves to read `FieldData.parent`, B8 adds a `model_validator` (or
  encode-time assertion) enforcing `parent is None` iff the `structured_name` is
  module-global-field-shaped, so a local field whose parent mirror never fired can't serialize
  as global — `field_parent` (`_field.py`) already checks the parent's *shape* when non-`None`
  but not the inverse.
- **B9 — `global` stays derived, documented.** `GlobalParameter` is a read-only derived view
  (`Field` is global iff it has no parent register); `FieldData` has no `global` field and
  should not get one — a global field is identified by `parent is None` + a
  `module_global_field` structured name. Slice B9 only adds the explicit "intentionally not
  migrated, same as `Register.is_global` (RN3)" note to this design and a test pinning that
  `field["global"]` tracks parent linkage. No model change.
- **B10 — user-defined parameters — SUPERSEDED 2026-09-10 by Group UD (UD0–UD3).** B10
  originally deferred all user-param wiring to `specs/features/012`. That is reversed: `004`
  now owns it via the `userDefined:` sub-member (see Group UD above). `012`'s `extra="allow"`
  minimal slice is undone by UD0. RM5's prerequisite is now "UD0–UD3 landed", not "012
  complete". B10 stays checked as the historical marker of the deferral it recorded.
- **B11 — mark `Field.from_yaml_data`/`to_yaml_data` obsolete.** Gated: only once
  `RegisterData`/`ModuleData`/`io_model.RegisterMap` decode fully drives field construction
  (RM5). Until then the legacy field decode is still the real path. This slice is a comment +
  test-coverage-of-equivalence change only, no behaviour change.

`Field`'s own `BitMap` object is not serialized at field level (the register owns the
`bitmap` YAML key), so there is no Field-`bit_map` slice.

### Group R — finish `Register` (`core/elements/register/_register.py`)

- **RN12 — `bit_map` serialize-flip.** RN10 made `__mirror_bit_map_to_base` capability-complete
  (canonical-id fallback, no skipped entries). Flip `__encode_core_parameters` /
  `core_parameters` for the `bitmap`/`bit_map` key to read `RegisterData.bit_map`, adding it to
  `_BASE_SERIALIZE_ONLY_KEYS` (not `_BASE_READ_KEYS` — `Register.bit_map` the property keeps
  returning the live `BitMap` for `map_bits`, live-collaborator rule). Re-run the mirror at
  encode time per B7.5. Byte-identical YAML check against `TestStructuredNameCutoverTokens` and
  the full integration suite, same as RN8/RN11. *(As implemented, `bit_map` was NOT added to
  `_BASE_SERIALIZE_ONLY_KEYS` — it is not a `__core_data` key so the entry would be dead; see the
  RN12 status-log bullet.)*
- **RN13 — `next_field_index` counter persistence.** `RegisterData.next_field_index` (alias
  `nextFieldIndex`, exists) is not kept in sync with the register's real next-field counter.
  Mirror it — read the counter value from wherever `Register` tracks its next-field index at
  mirror time — so it survives a save/load round-trip. One of the three counters RM5 depends on
  (with MN9, RM4). *(As implemented: a capability slice only — legacy `nextFieldIndex` serialize path is unchanged, serialize-flip deferred to RM6; tasks.md 8.1's "index does not collide" round-trip already passed via the legacy path, so the RED was a `register.data.next_field_index` staleness unit assertion instead. See the RN13 status-log bullet.)*
- **RN14 — mark `Register.from_yaml_data`/`to_yaml_data` obsolete.** Gated on RM5, same as B11.

### Group M — migrate `Module` (`core/elements/module/_module.py`), slices MN0…

Mirrors the `Register` RN1→RN11 arc. `io_model.ModuleData`/`ModuleEncapsulation` already exist.
**Learn from the `Register` rework — MN0 makes all three of these model corrections up front, so
there is no RN1→RN9-style placeholder-then-fix detour and no `ValidationError` on a legacy map
that omits an optional key:**
- `ModuleData.name` → `Optional[str] = None` (legacy `Module.name` starts `None`,
  `_module.py:95`).
- `ModuleData.structured_name` → `OptionalStructuredName = None` (legacy
  `Module.__structured_name` starts `None`, filled later by the owning `RegisterMap` via
  `_assign_structured_name`, `_module.py:166` — exactly `Register`'s RN1 correction).
- `ModuleData.instances` → keep required only if legacy always sets it; legacy defaults it
  (`_module.py:92`), so give `ModuleData.instances` the same default (legacy default is `1`).
- The top-level model keeps the bare name `RegisterMap` (not `RegisterMapData`) — it is
  referenced as `io_model.RegisterMap` throughout this design, by `load()`, and by RM1/RM5.
  The `*Data`-suffix convention is deliberately not extended to it; the `io_model.` qualifier
  disambiguates it from `core.RegisterMap` / `core._registermap.RegisterMap`.

- **MN0 — `io_model` model prep (no wrapper change). Splits into two commits** — a pure-move
  step (renames + re-exports, no red-green, matching the one-rename-per-commit `io_model`
  precedent) and a model-semantics step (aliases + default corrections, test-first):
  - *Move step:* rename `io_model/module.py` → `io_model/_module.py` and
    `io_model/registermap.py` → `io_model/_registermap.py`; re-export `ModuleData`/
    `ModuleEncapsulation`/`RegisterMap` from `io_model/__init__.py`, matching the `f8ea96b`
    register rename and the rest of `io_model/`.
  - *Model-semantics step:* add the camelCase legacy-key `pydantic.Field(alias=...)` +
    `populate_by_name=True` treatment
    to `ModuleData` (`structuredName`, `nextRegisterIndex`) and to `io_model.RegisterMap`
    (`nextModuleGlobalFieldIndex`), matching the `ConstraintCollection` / `RegisterData`
    precedent (CLAUDE.md, "aliasing technique … to preserve an existing on-disk format").
    Without this, `model_validate` of a real saved document silently drops those keys, and
    `RegisterMap.load`'s backfill (RM0) can't see them.
  - Apply the three `ModuleData` default/optional corrections listed above.
  - Tests: `io_model` unit tests that `ModuleData` / `io_model.RegisterMap` validate a
    camelCase dict and round-trip it `by_alias=True` unchanged.
- **MN1 — construct private `ModuleData` `__base`, expose read-only `module.data`.** Mirror
  `description`/`summary` write-through (str-guarded, no strict hardening — Field B1 / Register
  RN1 precedent). Sync caller-assigned `structured_name` via `_assign_structured_name`
  (works because MN0 made it optional). `constraints`/`registers`/`instances` are inert
  snapshots this slice.
- **MN2 — `name` write-through** (`module["name"] = …` and the YAML `acquire_name` decode),
  str-guarded onto `__base.name`; reads stay legacy. Same shape as Register RN2.
- **MN3 — `instances` write-through.** Legacy `Parameter("instances", …)` → `ModuleData.instances`.
  Mirror only when the stored value is an `int` (Field B3's permissive `__write_through_to_base`
  precedent, not RN3's `mode` which raises) — `instances` has no enum vocabulary to validate
  against, so a non-int legacy value stays on the legacy path and round-trips untouched, it is
  NOT hardened to `ConfigurationError`. MN4's read-flip for `instances` is likewise skipped for a
  non-int (falls back to legacy storage), same as Field B6's scalar read guard.
  ***Superseded (MN11 and its follow-up bugfixes):** `Module.__setitem__` now raises `ConfigurationError` for a `bool`, non-`int`, or `< 1` `instances` before any write; `Module.__getitem__` reads `__base.instances` unconditionally (no legacy fallback); the `ModuleData` validator also rejects `bool`/non-`int` with `ConfigurationError` at YAML load, so load and set agree. `__read_instances` no longer exists, and decode is now `Module.from_data` (`__decode_module`/`acquire_instances` are gone). See the MN11 bullet.*
- **MN4 — scalar read-flip** (`description`/`summary`/`name`/`instances`) at `__getitem__`,
  `canonical_id`, YAML encode — key-by-key `_BASE_READ_KEYS`-style, RN4 shape. Module has no
  `core_parameters` property, so that RN4 site has no MN4 counterpart. `instances` read is
  guarded (non-`int`/`bool` → legacy). **DONE (see retrospective bullet above) — with a
  hardening the user signed off that diverges from RN4:** rather than let a non-str
  `description`/`summary`/`name` silently normalize to the base default (RN4's behaviour for a
  junk `mode`), MN4 raises `ConfigurationError` at both `__setitem__` and YAML decode (Field B3
  precedent). **§6 (approved):** an omitted optional `description`/`summary` previously
  serialized `null`; the flip normalizes it to `""` (`DEFAULT_EMPTY_TEXT`).
  *Superseded for `instances` only: the guarded read is now unconditional (see MN3 note and MN11 bullet).*
- **Follow-up (task 15.5, out of the original plan) — align `Register` non-str scalar handling
  with `Module`/`Field`.** `Field` (B3) and now `Module` (MN4) raise `ConfigurationError` on a
  non-str `description`/`summary`/`name` at `__setitem__` and decode; `Register` (RN4) instead
  silently normalizes such a value to the `RegisterData` default via its unconditional read-flip.
  The user asked for the raising behaviour to be the consistent one. Not bundled into MN4 (keeps
  the one-slice-per-commit Module migration clean); scheduled as its own change.
- **MN5 — constraints write-through** via the generic `constraints_change_notifier` +
  `ConstraintsChangeObserver` RN5 already built (RN5's own advisory says to wire it into
  `Module`). No new observer type. **DONE (see retrospective bullet above).**
- **MN6 — constraints serialize-flip** (live-collaborator rule: `module["constraints"]` stays
  the live `ConstraintTable`; only the encoded representation reads `ModuleData.constraints`) —
  `_BASE_SERIALIZE_ONLY_KEYS`-style, same as RN8.
- **MN7 — registers-collection write-through.** Mirror the live `RegistersParameter` →
  `ModuleData.registers` (`RegisterCollection`), rebuilding from each `RegisterInstance.data`
  (available since RN8 part B), recompute-fresh AND re-run at encode time per B7.5.
- **MN8 — registers-collection serialize-flip** (live-collaborator: `module["registers"]` stays
  the live dict `export/base/` iterates; only the encoded list reads `ModuleData.registers`).
- **MN9 — `next_register_index` counter persistence**, wired to
  `_next_register_structured_name` — read the counter value at mirror time, same as RN13. One
  of RM5's three counter prerequisites.
- **MN10 — mark `Module.from_yaml_data`/`to_yaml_data` obsolete** (gated on RM5).
- **MN11 — `Module.instances` decode fix (bugfix, prerequisite for RM5). Landed 2026-09-11.**
  Found during RM5 scoping, pre-existing (predates this migration). `Module.__decode_module` had
  no `instances` handler at all — a saved `instances > 1` silently reset to the default (1) on
  reload (`_module.py:170-182`'s own in-code comment recorded this as "deferred — needs its own
  fix" because a naive handler was thought to trip the `len(self.__element) ==
  instances` assertion in `__recalculate_instance_start_addresses`).
  *Naming note: `Module.__decode_module` and `acquire_instances` were retired by RM5.4; decode is now `Module.from_data`, which preserves the same three invariants. `__read_instances` (referenced below) no longer exists: `__getitem__` reads `__base.instances` directly.*

  **The feared assertion crash was not real — but the naive fix was still wrong, a different way.**
  The pre-fix hypothesis (`self.__core_data["instances"].value = value`, routing decode through
  the same path live `__setitem__` already uses) does NOT trip the
  `__recalculate_instance_start_addresses` assertion. It is nonetheless a genuine regression, not
  just a risk: `Parameter.value`'s setter unconditionally calls `notify_observers()` — even when
  the decoded value equals the module's already-initialized default (`instances == 1`, true for
  the overwhelming majority of real maps) — and `instances`'s `Parameter` already has
  `self.__size_observer` wired straight to `review_size_change()`. Firing that at decode time,
  before the module has been chained to its `previous_element` (chaining happens only after
  `__decode_module` returns, via `ElementList.__setitem__`), reaches
  `__calculate_single_module_span()` with `self.__element[0].start_address` still `None`. For any
  module carrying a `fixedSizeMemoryUnits` constraint, that reaches
  `FixedSizeMemoryUnits.calculate(None)`, which asserts `isinstance(value, int)` and crashes —
  empirically confirmed (via a disposable `git worktree`, not stash) to break the existing,
  previously-green
  `TestModuleConstraintsSerializedRepresentation::test_module_constraints_round_trip_byte_identical`
  integration test (a module with a `fixedSizeMemoryUnits` constraint and zero registers). This
  is exactly the invariant `ConstraintTable.__apply_collection`
  (`registermap/core/constraints/_constraint_table.py`) already protects with its own documented
  "loading shouldn't re-trigger ... notifications" bypass of `__setitem__` — the naive `instances`
  fix violated the same principle from a different angle. Separately, a genuinely multi-instance
  module (`instances > 1`) hit a *second*, different crash than predicted: not the
  `__recalculate_instance_start_addresses` assertion, but `RegisterMap.review_size_change()`
  reading `this_module.end_address` as `TypeError: '>' not supported between instances of
  'NoneType' and 'int'` — because multi-instance address realization
  (`__recalculate_instance_start_addresses`, setting `start_address` for instances `1..N-1`) was
  never wired into any observer chain at all; it was otherwise ONLY ever triggered lazily by an
  external read of the `span_memory_units` property (e.g. at encode time via
  `__encode_core_parameters`), and nothing in the decode/module-chaining path reads it before
  `RegisterMap`'s own size review runs.

  **Shipped fix (three parts, all in `registermap/core/elements/module/_module.py`):**
  1. `acquire_instances` (new closure in `__decode_module`, called after `acquire_registers` —
     registers must exist before instance-count-driven realization runs) replaces
     `self.__core_data["instances"]` with a **fresh, observer-less `Parameter`** — mirroring
     `acquire_registers`'s own existing wholesale-replace pattern
     (`self.__core_data["registers"] = RegistersParameter.from_yaml_data(...)`) instead of
     mutating `.value` on the already-observed object. A freshly-constructed `Parameter`'s own
     constructor calls `notify_observers()` too, but its `.observers` list is still empty at that
     point, so it is a safe no-op. `self.__size_observer` is re-attached immediately after, so
     future live mutations (`module["instances"] = N` post-load) keep working correctly.
  2. The same closure mirrors the decoded value onto `self.__base.instances` (the pydantic
     `ModuleData`) — required because `__read_instances()` (MN4) prefers `self.__base.instances`
     for any mirrored int value; without this the legacy value would be correct but reads back as
     the stale `ModuleData` default (1).
  3. `review_size_change()` now always realizes instances `1..N-1`'s addresses (via the private
     `__realize_instance_addresses`, which runs whenever instance 0 has a start address -- not
     only when `len(self.__element) > 1` and not only when the single-instance span changed).
     Realization runs *before* size observers are notified, since observers (`RegisterMap`, a
     following module) read the last instance's `end_address`. Notification fires when the span
     changes or the placed footprint end (last instance end) moves, compared against the
     previously recorded end; first placement (`None` -> placed) is left to the owning
     container's re-review. `review_address_change()` always re-reviews size and notifies
     address only if instance 0's start moved. Shrinking `instances` drops surplus instances;
     `instances < 1` raises `ConfigurationError`. This closes the "only ever lazy via
     `span_memory_units`" gap above without new observer wiring and without notification-storm
     risk (`AddressableMemoryElement.start_address`'s setter has no notifier of its own). The
     original MN11 form of this block was a guarded `len > 1` force-call; it was later widened
     to the above by follow-up bugfixes (see `specs/system/001-domain-model-and-propagation/`).

  Regression coverage: the pre-existing `xfail(strict=True)`-pinned
  `tests/ci/integration/test_yaml_io.py::TestMultiInstanceModuleRoundTrip` had its marker removed
  (now a real, passing assertion of the fixed behavior across a double round-trip, scalar count
  AND realized multi-instance address/span layout), and
  `tests/ci/unit/core/elements/module/test_module_data.py::TestModuleDataPopulatedOnYamlDecode::test_decoded_module_mirrors_instances_to_module_data`
  (renamed/flipped from `test_decoded_module_does_not_yet_mirror_instances`) pins the corrected
  decode behavior at the unit level. Full `pytest tests/ci/unit tests/ci/integration` green
  (including the `fixedSizeMemoryUnits` regression test above); `ruff`/`mypy` clean. Landed as its
  own bugfix slice (AGENTS.md "bug noticed during unrelated work") before RM5 touches `Module`
  decode, so RM5 doesn't have to special-case a bug it would otherwise fix for free when building
  `Module` from a validated `ModuleData` — **but RM5.4 (§27.4) must actively preserve these three
  invariants when it rewrites `Module` construction, not assume `instances` is now a trivial
  attribute read.** See `tasks.md` §26e for the checked-off task list.

  *Superseded wording (post-MN11 bugfixes): in step 2 above, `__read_instances()` no longer exists and `__getitem__` reads `__base.instances` unconditionally; `Module.__setitem__` rejects a `bool`, non-`int` or `< 1` `instances` with `ConfigurationError` before any write; the `ModuleData` validator rejects `bool`/non-`int` at YAML load so load and set agree; shrinking `instances` is supported; and page-register impact applies to instances `[1:]`. `__decode_module`/`acquire_instances` were replaced by `Module.from_data`, and `__calculate_total_span` no longer exists.*

### Group UD — isolate user-defined parameters under `userDefined:` (slices UD0–UD3)

*Sequenced after RM4, before RM5 — see "### Ordering and why". Documented here, ahead of the
Group RM bullets, only because it was added after RM0–RM4 shipped.*

Added 2026-09-10 (user decision). **Replaces the `specs/features/012` external dependency** —
`004` now owns user-defined-parameter handling end to end. `012`'s minimal slice
(`extra="allow"` on the three sub-models, commit `7e616a7`) is undone by UD0; `012`'s Goal 2
(the wrapping this blocked) is Group UD.

**Why break on-disk compat here — the rationale.** Today a module/register/field's user params
are arbitrary top-level keys in that element's YAML block, identified on decode by exclusion
("not a declared key, not `_`-prefixed") and held via pydantic `extra="allow"`. That design
forces four recurring costs the rest of this migration keeps paying:
- the phantom-capture bug class (`_PHANTOM_USER_PARAM_ON_DISK_KEYS` in `_register.py` /
  `_module.py`; `_field.py` still has the latent version — every post-006 field phantom-
  captures `structuredName`/`parent`);
- `extra="allow"` also slurps the computed `_address`/`_spanMemoryUnits`/`_size_memory_units`
  keys into `__pydantic_extra__`, which is RM6 task 28.4's stale-vs-omitted headache;
- `model_dump` interleaves extras with declared fields — ordering / `exclude_none` coupling;
- the `FieldData(**{"global": True})` injection footgun (design bullet at "Field slice B7").

Nesting user params under one **declared** field — `user_defined: dict[str, Any] =
Field(default_factory=dict, alias="userDefined")` on `ModuleData`/`RegisterData`/`FieldData`,
with `model_config` switched to `extra="ignore"` — collapses all four into one ordinary
pydantic field: decode is `data.user_defined` (no filter), encode is a nested dict like any
field, computed `_` keys can never leak in, injection is impossible. The `docs/
user-defined-parameters.rst` Python API (`m1['x'] = True`) is unchanged — this is purely a
serialization-shape change.

**The compat cost, stated honestly (§6):**
- *Backward-compatible on load.* An old file with top-level user keys still loads — the
  `io_model.RegisterMap.load()` upgrade sweep re-homes them into `userDefined:` in memory
  before validation. Nothing is dropped. Same category as the null→`""` normalizations
  already sanctioned.
- *On-disk shape changes only at RM6.* Pre-RM6 the legacy encoder is still in use, so UD0–UD3
  are byte-identical on disk; the `userDefined:` indent first appears when RM6's `model_dump`
  becomes the encoder.
- *Forward-compat regression, narrow.* Today (`extra="allow"`) an unrecognized top-level key
  is preserved *in place*, so a future build that adds it as a real declared field still
  finds it after an older build round-trips the file. Post-UD0 the sweep misfiles such a key
  under `userDefined:`, and an older build re-saves it there — the newer build then won't see
  it as its declared field. This only bites when an *older* build round-trips a file written
  for a *newer* schema; registermap's §6 is a backward-compat guarantee (new reads old), not
  a forward one, and `004` is the schema-stabilising migration, so this is an accepted cost,
  not a blocker. Called out in `requirements.md` NFRs.

The user has explicitly chosen to spend the compat break here.

Placed after RM4 / before RM5. **Only UD0 strictly gates RM5** (its `load()` sweep populates
`model.user_defined`, which RM5's inverted decode reads). UD1–UD3 are the *encode* mirror and
gate **RM6**. The conservative plan runs all four before RM5 anyway — they are cheap
capability slices and keeping the group together is simpler than interleaving — but the
dependency is as stated. Otherwise leaf-model work, same character as Groups F/R/M.

- **UD0 — `userDefined` model field + `load()` upgrade sweep.** Add the `user_defined` field
  (alias `userDefined`, `default_factory=dict`) to the three sub-models; swap each
  `model_config` `extra="allow"` → `extra="ignore"`. `io_model.RegisterMap.load()` gains a
  raw-dict tree walk BEFORE `model_validate` (mirroring its existing validated-model walk):
  per element block, fold every key that is neither a declared field/alias of that block's
  model nor `_`-prefixed into `block["userDefined"]`. Known-key set per level is derived from
  `Model.model_fields` (`{(f.alias or n) for n, f in ...} | {"userDefined"}`) — one
  `startswith("_")` check replaces every scattered legacy `_`-prefix filter. The known-key set
  was implemented as the superset (field names ∪ aliases ∪ `"userDefined"`), not the alias-only
  `(f.alias or n)` formula — see the "## Migration status" UD0 bullet for the rationale.
  **`extra="ignore"` has a sharp edge:** it silently drops non-declared keys at *any*
  `model_validate` of a raw element block that does NOT go through `load()`'s sweep. UD0 must
  confirm `io_model.RegisterMap.load()` is the sole raw-dict → `model_validate` entry point
  for `ModuleData`/`RegisterData`/`FieldData` today (wrapper `__base` construction uses direct
  constructors, not `model_validate` of raw YAML — verify, don't assume), and add a design
  note that any future raw-dict validate site must route through the sweep or replicate it.
  **§6 sign-off required before GREEN** (enumerate: which keys move, indent-only, old files
  still load, on-disk shape unchanged until RM6, the forward-compat regression above). No
  `_BASE_*` entry; legacy `acquire_user_*` / `__encode_user_parameters` untouched — pre-RM6
  the on-disk shape does not change, so byte-identical still holds this slice. Rewrites the 3
  `Test*DataUserDefinedParameters`, adds a `tests/ci/integration/` round-trip (module +
  register + field user param survives load→save), and updates any fixture carrying a user
  param.
- **UD1 / UD2 / UD3 — `Field` / `Register` / `Module` user-param encode mirror.** Capability
  slices, exact RN13/MN9/RM4 shape; gate RM6, not RM5. New `__mirror_user_params_to_base()`
  per class: clear-and-rebuild `self.__base.user_defined = {k: p.value for k, p in
  self.__user_data.items()}` (insertion order preserved). Call sites: the `__setitem__`
  user-param branch, the `acquire_user_*` decode closure, and an encode-time re-run in
  `__encode_core_parameters` (next to the existing collection-mirror re-runs). Legacy
  `__encode_user_parameters` still emits from `__user_data` at top level — unchanged this
  slice; RM6's `model_dump` is what makes `userDefined` the on-disk form. RED per slice:
  `element.data.user_defined` staleness unit assertion after `element["k"] = v` and after
  decode (RN13/MN9/RM4 precedent — the round-trip already passes via the legacy path). Each
  slice's `acquire_user_*` call site is deleted again by RM5's decode inversion (same
  throwaway-scaffolding note as the RN13/MN9/RM4 write-site hooks).
  `_PHANTOM_USER_PARAM_ON_DISK_KEYS` left alone (legacy-decode-only; RM5 obviates it — but
  flag for the RM5 reviewer that `Field`'s latent phantom-capture bug, which `_field.py`
  never fixed, is closed for free by the `model_extra`-free decode path).

### Group RM — migrate the top-level `RegisterMap` (`core/_registermap.py`), slices RM0…

- **RM0 — reconcile `io_model.RegisterMap.load()` with the real on-disk format (prerequisite
  for RM5).** `load()` today hand-walks the raw dict with **snake_case** keys
  (`structured_name`, `next_register_index`, `bit_fields`, `next_module_global_field_index`),
  but the legacy encoder emits **camelCase** (`structuredName`, `nextRegisterIndex`, `bitFields`,
  `nextModuleGlobalFieldIndex`). Against a genuine saved map the structured-name backfill loop
  never runs (`register_dict.get("bit_fields", [])` → `[]`) and the counter resets to 0 —
  silently defeating the FR-8 / §6 legacy-upgrade path `load()` exists for. `load()` is called
  from zero production code today and is unit-tested only against snake_case fixtures.
  Fix: run backfill against alias-normalized keys (e.g. an initial `model_validate` pass — now
  possible after MN0's aliases — then backfill on / re-dump from the validated model, or look up
  both the alias and the field name in the hand-walk). Tests: an integration round-trip of a
  real `_PRE_006_YAML_FIXTURE` (`tests/ci/integration/test_yaml_io.py`) and a post-006 fixture
  through `load()`, asserting structured names are backfilled and counters are consistent —
  not just new-map dumps.
- **RM1 — construct private `io_model.RegisterMap` `__base`, expose `.data`.** Mirror
  `description`/`summary`. Wire `memory_space`: `core/memory/_configuration.py`'s
  `MemoryConfiguration` is already migrated and holds its own `io_model.MemoryConfiguration` as
  `__base` — `RegisterMap.__base.memory_space` shares *that* instance, not a second
  `io_model.MemoryConfiguration` copy (a second copy would be a fresh source-of-truth split, the
  opposite of the migration's point). If pydantic's model-field assignment makes sharing the
  live instance awkward, RM1 records the exact mechanism chosen (e.g. `model_construct`, or a
  property that reads through to the wrapped class).
- **RM2 — modules-collection write-through.** Mirror the live `ModulesParameter` →
  `RegisterMap.modules` from each `Module.data` (needs MN1+), recompute-fresh AND re-run at
  encode time per B7.5.
- **RM3 — scalar + modules serialize-flip.** `description`/`summary` via `_BASE_READ_KEYS`-style
  treatment; `modules` via `_BASE_SERIALIZE_ONLY_KEYS`-style (live-collaborator — `["modules"]`
  stays the live dict). **§6:** `RegisterMap`'s own optional `description`/`summary`
  (`io_model/_registermap.py`, default `DEFAULT_EMPTY_TEXT`) hit the same omitted-key null→""
  normalization as RN4/MN4 — flag and get sign-off.
  **Split (user-approved) into RM3a (scalar read-flip — DONE, see migration-status bullet)
  and RM3b (`modules` serialize-flip). RM3b CANCELLED 2026-09-09 — folded into RM6, since the
  modules encode source-move is inert before RM6's recursive re-mirror; see the migration-status
  RM3b bullet and tasks.md §25b/§28.**
- **RM4 — `next_module_global_field_index` counter persistence** — read at mirror time, same as
  RN13/MN9. The third of RM5's counter prerequisites.
- **RM5 — decode inversion (highest-risk slice; review hardest).** Replace
  `RegisterMap.from_yaml_data`'s hand-rolled `acquire_*` closures with a call to
  `io_model.RegisterMap.load(yaml_data)` and build the wrapper object graph from the validated
  model. This makes `io_model` the single validation source of truth (FR-1) and retires the
  per-element `from_yaml_data` chain. **Prerequisites (all must be done and verified first —
  `tasks.md` §27's task `27.-1` is the explicit verify-and-STOP gate before any RM5 sub-slice
  starts):**
  1. RM0 — `load()` actually round-trips the real camelCase format, proven against legacy
     fixtures.
  2. Every sub-model round-trips byte-identically: B8 (`Field.parent`), RN12 (`Register.bit_map`),
     MN4 + MN8 (`Module` scalars + registers).
  3. All three counters persist: RN13, MN9, RM4.
  4. **Group UD landed.** Strictly, RM5 needs only **UD0** (`userDefined:` field + `load()`
     sweep — the decode inversion reads `model.user_defined` directly instead of dropping
     every module/register/field user param); UD1–UD3 (the encode mirror) gate RM6. The plan
     lands all of Group UD before RM5 regardless. (Was "`specs/features/012` complete"; `004`
     now owns this.) The RM5 sub-slice that builds each element also retires its
     `acquire_user_*` closure and populates `__user_data` from `model.user_defined`.
  5. Required-field / default corrections landed for every legacy-omit case: B7.6
     (`FieldData.parent` default + sub-model audit) and MN0's `ModuleData` corrections
     (`instances`, `structured_name`) — a legacy map omitting any of these must validate, not
     raise.
  6. The legacy decoders' error types/messages are reproduced, or each divergence is explicitly
     accepted per §6 with user sign-off — the B3/B5/B6/RN4 approved-tightening precedent.
     (Now: resolved per-sub-slice as each one is found, RM5.1 through RM5.5 — RM5.6 is a final
     consolidation audit, not the first or only resolution point. See below.)
  7. **`MemoryConfiguration._wrap(model)` factory — now its own slice, RM5.0** (was a bare
     forward-note; promoted to a task because scoping confirmed it doesn't exist yet). RM1's
     `acquire_memory_space` swap + manual `__base.memory_space` re-sync must collapse into this
     factory so the shared-instance invariant survives decode inversion.
  8. **MN11 — `Module.instances` decode fix**, landed first (see the Group M MN11 bullet
     above). Not originally a listed prerequisite; found during RM5 scoping 2026-09-11 — a
     pre-existing decode bug RM5 would otherwise have to either perpetuate or collide with.

  **Staging decision (2026-09-11, user-approved): Plan B, not Plan A.** Two strategies were
  scoped:
  - *Plan A (direct)* — new model-driven constructors per class (`Field`/`Register`/`Module`/
    `RegisterMap`), each replacing `acquire_*` with direct typed-attribute reads off the
    validated sub-model, retiring the closures in one motion per level. Matches the design's
    original phrasing literally, but is one large, high-risk change per level with no
    intermediate proof point.
  - *Plan B (shim, then retire)* — **chosen.** First land a validation-only shim: `io_model.
    RegisterMap.load()` validates + backfills the *whole* raw document, and its
    `model_dump(by_alias=True, exclude_none=True)` — not the original raw dict — feeds the
    existing, completely unmodified `acquire_*` chain. **`exclude_none=True` is load-bearing**
    (spec-reviewer catch, 2026-09-11): several sub-models declare legitimately-absent-on-disk
    fields `Optional[...] = None` (`FieldData.parent` for a global field, `ConstraintCollection`'s
    three fields when unset), and the legacy `acquire_*` helpers gate "is this optional key
    present" on key-presence, not on the value being `None` — without `exclude_none`, every
    global field's `model_dump` emits `parent: null`, which the legacy `string_parameter(...,
    optional=True)` sees as present and hands to `record_parent`, which raises `ParseError`
    because a global field has no parent register. Every global-field decode would crash on
    ordinary valid documents, not just malformed ones. `exclude_none=True` matches RM6's own
    `model_dump` call (below) — same incantation, same reason. This proves FR-1 (`io_model` is
    the actual validation gate) and surfaces every round-trip/backfill/§6-divergence issue
    against real fixtures cheaply, with zero object-construction-logic risk. *Then*, bottom-up
    (Field → Register → Module → RegisterMap — the plan's established ordering, applied one
    level higher), retire `acquire_*` per level by swapping its dict-sourced construction for
    direct reads off the already-validated model — now close to mechanical, since the shim
    already proved the data's shape is right.
    **Relationship to the "capability before flip" pattern:** similar in spirit to RN6→RN8 /
    UD0→UD1-3 (prove a capability before relying on it), but not identical — those build a
    *permanent* write-through mirror and then flip reads onto it; RM5.1's shim is *disposable*
    (RM5.5 deletes its reparse step once every level reads the model directly). Prove-then-discard,
    not build-then-flip. Don't over-read the parallel.

  **Sub-slices (`tasks.md` §27, one commit each):** RM5.0 (`_wrap` factory) → RM5.1 (shim:
  `load()` + `model_dump()` feeds unmodified `acquire_*`) → RM5.2 (retire `Field`) → RM5.3
  (retire `Register`) → RM5.4 (retire `Module`) → RM5.5 (retire `RegisterMap`'s own `acquire_*`
  + delete the RM5.1 shim's reparse step — this is where "the per-element chain is retired"
  actually completes) → RM5.6 (final §6 audit).
  **§6 sign-off is per-slice, not deferred to RM5.6 (spec-reviewer catch, 2026-09-11).** Every
  prior slice in this migration got its §6 sign-off in the same slice that introduced the
  divergence (B3/B5/B6/RN4/RM3a precedent) — RM5 does not get an exception just because it's
  split into more sub-slices. RM5.1 onward, each sub-slice merges to `main`'s real load path
  (RM5.1 replaces the validation gate for every load from that commit on; RM5.2 replaces every
  field's construction from the next commit on; and so on) — an unreviewed decode-error
  divergence in any of them is live for real users between commits, not staged behind a flag.
  So: **any sub-slice (RM5.1–RM5.5) that introduces an observable divergence (an error
  type/message, or anything touching on-disk shape) gets its own §6 sign-off in that same
  slice's commit**, exactly like every other slice in this plan. RM5.6 is a **final consolidation
  audit** — re-walk every sub-slice's `design.md` bullet, confirm each divergence found already
  has a recorded sign-off, and catch anything missed — not the first or only point resolution
  happens.
- **RM6 — encode via `model_dump`.** Replace `RegisterMap.to_yaml_data` and the per-element
  `__encode_*` chain with `__base.model_dump(by_alias=True, exclude_none=True)` once RM5 has
  landed and every serializer is byte-identical-verified.
  - **Absorbs the cancelled RM3b modules serialize-flip.** The top-level `modules` list is the
    last collection still assembled the legacy way (`[m.to_yaml_data() for m in live]`); RM3b
    was cancelled 2026-09-09 because moving that assembly to `__base.modules` is inert before
    this slice's recursive re-mirror. RM6's `model_dump` of `__base` covers it directly.
  - **Mirror freshness moves too.** B7.5's "re-run the mirror at encode time" hooks live in
    `core_parameters` / `__encode_*`, which this slice deletes. RM6 must add an explicit
    *recursive* re-mirror of the whole tree (map → modules → registers → fields) as the first
    step of the encode call, immediately before `model_dump()` — otherwise every collection
    snapshot can be stale exactly when `model_dump` becomes the only serialization path.
  - **§6 — aliases:** `model_dump(by_alias=True)` emits a field's alias, so every `io_model`
    field legacy serialized under a camelCase key MUST carry that alias (MN0 covers `ModuleData`
    / `io_model.RegisterMap`; re-audit `FieldData` / `RegisterData` / `MemoryConfiguration` /
    `ConstraintCollection` / `BitMapData` here). A field missing an alias is a silent on-disk
    key rename.
  - **§6 — known divergence to resolve:** legacy `Module.to_yaml_data` / `Register.to_yaml_data`
    emit freshly-computed informational keys (`_address`, `_spanMemoryUnits`,
    `_size_memory_units`) on every save. Post-UD0 the sub-models are `extra="ignore"`, so
    `model_dump()` never carries these keys at all (not declared, never enter
    `__pydantic_extra__`) — the stale-vs-omitted ambiguity is gone. RM6 must recompute-and-
    inject them at encode time to match legacy, or drop them and get §6 sign-off — an explicit
    choice, not a generic "audit byte-identical".
  - **§6 — `userDefined` relocation lands here.** UD0's sanctioned move of user params to a
    `userDefined:` sub-member is byte-identical on disk until this slice; `model_dump` is what
    finally emits the new shape. Restate UD0's §6 sign-off in this slice's bullet.
  - **RM6 checklist additions.** When consolidating: (i) fold the `load()` raw-dict sweep walk
    into the single validated-model traversal (two parallel 3-deep walks today); (ii) drop the
    `bitFields`/`bit_fields` dual-key accommodation in the sweep — it exists only for snake_case
    test fixtures, not the on-disk shape RM0 pinned.
- **RM7 — retire the legacy layer, and set the end state for the dual `__getitem__` split. (Landed 2026-09-12.)**
  Five batches, each a reviewable removal of dead code (no behavior changes, no on-disk YAML shape changes):
  1. **Batch 1:** Deleted `MemoryConfiguration.from_yaml_data` / `to_yaml_data` (`core/memory/_configuration.py`), dropped its `yaml.Export` / `yaml.Import` bases.
  2. **Batch 2:** Deleted `from_yaml_data` / `to_yaml_data` overrides on all eight `Parameter` subclasses (`ModulesParameter`, `RegistersParameter`, `BitFieldsParameter`, `ConstraintsParameter`, `ModeParameter`, `PublicParameter`, `GlobalParameter`), plus base `Parameter.from_yaml_data`; dropped `yaml.Export` / `yaml.Import` from `Parameter`'s own bases and `yaml.Import` from `BitRange`'s bases; deleted `BitRange.from_yaml_data`. (`Parameter.to_yaml_data` itself was kept at this point, deleted later in batch 4.)
  3. **Batch 3:** Deleted `BitMap.to_yaml_data` (`core/bits/_bitmap.py`), dropped its `yaml.Export` base.
  4. **Batch 4 (largest — deletion of 6 element-class methods + cleanup):** Deleted `Field.from_yaml_data` / `to_yaml_data`, `Register.from_yaml_data` / `to_yaml_data`, `RegisterInstance.from_yaml_data` / `to_yaml_data`, `Module.from_yaml_data` / `to_yaml_data`, and the now-orphaned base `Parameter.to_yaml_data`; dropped `yaml.Export` / `yaml.Import` from `Field` / `Register` / `RegisterInstance`'s bases (Module never had them); also cleaned up dead residue this deletion left behind (`Field._fold_user_defined`, `Field.__key_name`, `Register.__yaml_name`, `Module.__yaml_name`, several stale in-code comments). Also marked tasks.md's B11 (task 6.1), RN14 (task 9.1), MN10 (task 21.1) as superseded-by-RM7-batch-4 (already noted in tasks.md).
  5. **Batch 5:** Deleted `ConstraintTable.from_yaml_data` (`core/constraints/_constraint_table.py`), dropped `yaml.Import` from its bases (kept `yaml.Export`, since `.to_yaml_data()` is still called live from `Module`'s/`Register`'s constraints-mirror code at encode time).
  
  **End state:** `RegisterMap.from_yaml_data` / `to_yaml_data` (`core/_registermap.py`) remain the sole documented load/save entry points and the sole class using BOTH `yaml.Export` and `yaml.Import`. `ConstraintTable` and `BitRange` each use only `yaml.Export` (their `to_yaml_data` remains, called directly by name from mirror code). Every other class that used to have its own `from_yaml_data` / `to_yaml_data` (`Field`, `Register`, `RegisterInstance`, `Module`, `MemoryConfiguration`, `BitMap`, `Parameter`) now has neither. Their live-collaborator classes (`ElementList` / `Parameter` subclasses like `BitFieldsParameter` / `RegistersParameter` / `ModulesParameter`, `BitMap`, `ConstraintTable`) remain constructed and used via `__getitem__` / `.value` for the Observer wiring and for `export/`'s reads, but serialization is now a single whole-tree `model_dump()` from `RegisterMap.to_yaml_data`, not a per-element method chain. See the "## Wrapping pattern" section's new "### End state" subsection for the architectural summary. Full `pytest tests/ci/unit tests/ci/integration` green: **1007 passed**, ruff/mypy clean, **96.89% coverage**. YAML export byte-identical throughout all 5 batches — no on-disk shape change (every deletion this pass made was already-unreachable code, not a behavior change; RM6 was the user-approved structural §6 change for the `userDefined:` relocation). **Group RM complete. Migration complete.**

### Ordering and why

Bottom-up: `Field` → `Register` → `Module` → `RegisterMap`. Each leaf slice is verified against
the still-legacy top-level encode/decode before the level above it moves, so a shape regression
is caught one class at a time. B7.5 (mirror freshness) comes before Group M because MN7/RM2
stack collection mirrors two more levels deep. `RegisterMap` decode/encode inversion (RM5/RM6)
is deliberately last — it can only be safe once RM0 proves `load()` works, every sub-model
round-trips exactly, and Group UD (`userDefined:` isolation + encode mirrors) has landed.
Group UD sits after RM4 / before RM5 for the same bottom-up reason: it is leaf-model work
(`FieldData`/`RegisterData`/`ModuleData`) that RM5's decode inversion depends on, and RM0–RM4
had already shipped when it was added. **MN11 sits after Group UD / before RM5** for the same
reason again: it is a `Module`-level decode fix RM5 depends on (building `Module` from a
validated `ModuleData` would otherwise collide with the pre-existing `instances` bug), found
only once RM5 scoping actually started, after Group UD had already shipped.

**Alternative rejected — top-down (invert `RegisterMap` decode first).** Would force every
sub-model to be simultaneously round-trip-perfect to avoid breaking the whole load path in one
change, i.e. the "big bang" the original design already rejected (Goal 2, "Alternatives
considered"). Bottom-up keeps each slice independently reviewable and shippable.

**Alternative rejected — one "finish `Module` + `RegisterMap`" slice.** Same reasoning as the
original design's rejection of a wholesale rewrite: too large to review, and it would bundle the
low-risk scalar mirrors with the high-risk decode inversion.

**Alternative rejected — keep `extra="allow"`, wire `__pydantic_extra__` through (the original
`specs/features/012` Goal 2 plan).** Preserves the on-disk shape (no §6 break), but keeps every
cost that motivated Group UD: the phantom-capture bug class, `extra="allow"` slurping the
computed `_address`/`_spanMemoryUnits`/`_size_memory_units` keys into `__pydantic_extra__`
(RM6's task 28.4 headache), `model_dump` interleaving extras with declared fields, and the
`FieldData(**{"global": True})` injection footgun. It also leaves the decode filter ("not a
declared key, not `_`-prefixed") live in the steady-state per-element path forever. The
`userDefined:` sub-member trades a narrow, sanctioned §6 relocation for deleting all of that.
User chose the trade 2026-09-10.

## API surface

Unchanged per-class public API before/after migration (Goal 2 / FR-5). No CLI change.

**YAML on-disk changes, two kinds:**
- *Value-level normalizations* (key stays, value canonicalizes): an omitted optional
  `description`/`summary` that legacy round-tripped as `null` now re-saves as `""`. Sanctioned
  per slice under the B3/B5/B6/RN4 precedent — see the B6, RN4, MN4, and RM3a status-log
  bullets. Not a schema change; the key set is unchanged.
- *Schema/shape relocation* (keys move): **Group UD (slices UD0–UD3)** moves
  module/register/field user-defined parameters from bare top-level keys in each element's
  block to entries under a `userDefined:` sub-mapping. This is the **only** structural on-disk
  change in `004`, gated by UD0's blocking §6 sign-off (see `requirements.md` Non-goal 2
  carve-out and the Group UD design bullets).

The Python element access API for user params (`element['my-param']`) is unchanged.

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