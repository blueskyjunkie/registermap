# Tasks: `io_model` Pydantic Migration — remaining slices

Implements: `design.md` in this directory ("## Remaining migration slices").

One slice = one red-green cycle = one commit, same as the shipped B1–B7 / RN1–RN11 slices.
Every slice ends by appending a bullet to `design.md`'s "## Migration status" log and checking
its box here. Order is fixed by the design's bottom-up rationale: **Group F → Group R →
Group M → Group RM**, with the two prerequisite slices (B7.5, B7.6) first and the two
top-level inversions (RM5, RM6) last. **Group UD** (`userDefined:` isolation, added 2026-09-10)
sits between RM4 and RM5 — leaf-model work that gates the decode/encode inversions; see its
section header for the placement rationale.

Standing rules for every slice below (not repeated per task):
- **Test-first.** Write the failing test, confirm it fails for the right reason, then the
  minimal code to pass it. Bugfix slices (B7.5, RM0) must have a regression test that fails
  before and passes after, in the same commit (AGENTS.md "Development workflow").
- **No regression.** `pytest tests/ci/unit tests/ci/integration` green before the slice is
  done.
- **Byte-identical YAML** unless the slice's design bullet explicitly flags a §6 shape change;
  those need user sign-off before the slice lands (B3/B5/B6/RN4 precedent).
- **Match file style** — snake_case, full annotations, mirror the nearest shipped slice's
  structure.
- Export harness (`make -C tests/ci/export/{c,cpp} all`) is only run for a slice that could
  change generated C/C++ — per design "Export impact", none of these should, so running it is
  a final-gate check (task 90), not per-slice.

---

## Group F — finish `Field`

### 1. Slice B7.5 — mirror-freshness fix (prerequisite)

- [x] 1.1 RED: add a failing regression test in
      `tests/ci/unit/core/elements/register/test_register_data.py` (or a sibling): build a
      register, `add_field("f", size=4)`, then `f["size"] = 8`, assert
      `register.to_yaml_data()` (and `register.data.bit_fields[…]`) reflect size 8. Confirm it
      fails today (stale mirror from RN11).
- [x] 1.2 GREEN: make the one already-flipped collection key (`bit_fields`, RN11) re-run its
      mirror at encode time — `Register.core_parameters` / `__encode_core_parameters` call
      `__mirror_bit_fields_to_base` before reading `self.__base`. Do NOT also add
      `__mirror_bit_map_to_base` here — `bit_map` isn't serialize-flipped until RN12 (task 7),
      which adds its own encode-time re-run. Do NOT take the observer-driven route (design
      B7.5: rejected — `Field` has no field-data-changed notifier).
- [x] 1.3 Add a `tests/ci/integration/` round-trip: load a map, mutate a field's `size` after
      load, save, assert the saved YAML changed.
- [x] 1.4 Full unit + integration suite green.
- [x] 1.5 `design.md` migration-status bullet ("**Field slice B7.5** …"); commit.

### 1b. Slice B7.5-followup — decode must not phantom-capture serialize-only keys

Surfaced by B7.5 review (architecture-reviewer, High). Not in the original plan; **do before task 3 (B8)**.

- [x] 1b.1 RED: `tests/ci/integration/test_yaml_io.py` already has the pinned `strict=True` xfail
      `TestFieldSizeMutationAfterReloadRoundTrip::test_resave_after_reload_reflects_field_size_mutation`
      — a genuine `load → mutate field size → save` that still serializes the stale size after B7.5.
      Promote it to a normal (non-xfail) test as the RED marker, or add a sibling that asserts the
      current broken behaviour explicitly.
- [x] 1b.2 GREEN: `Register.__decode_register`'s `acquire_user_defined_parameters` must exclude the
      serialize-only on-disk keys (`bitFields`, `bitmap`, `structuredName`, `nextFieldIndex`, plus the
      `_BASE_SERIALIZE_ONLY_KEYS` / `_BASE_READ_KEYS` names) from user-param capture — they are not
      user parameters. Currently they pass the "not in `__core_data` and not `_`-prefixed" filter and
      get re-emitted stale by `__encode_user_parameters`, overwriting the freshly-mirrored core values.
      (the `_BASE_SERIALIZE_ONLY_KEYS`/`_BASE_READ_KEYS` names are already `__core_data` keys, so the
      existing "not in `__core_data`" check covers them; only the 4 genuinely-leaking on-disk keys
      needed adding)
- [x] 1b.3 Audit `Module` (`core/elements/module/_module.py`) and the top-level `RegisterMap`
      (`core/_registermap.py`) `acquire_user_defined_parameters` for the same over-capture — fix now
      or record why deferred to MN7/MN8/RM2. (done: audited — Module has the identical bug, deferred
      to MN9/MN7-MN8 with rationale in design.md; RegisterMap has no acquire_user_defined_parameters,
      nothing to fix)
- [x] 1b.4 Full unit + integration suite green (the promoted test now passes, not xfails).
- [x] 1b.5 `design.md` migration-status bullet; commit. (Bugfix slice — regression test in the same
      commit, AGENTS.md "Development workflow".)

### 2. Slice B7.6 — sub-model required-field audit (prerequisite)

- [x] 2.1 RED: unit test in `tests/ci/unit/core/io_model/test_field.py` —
      `FieldData(name="g", reset_value=0, size=4)` (no `parent`) and
      `FieldData.model_validate({...global field dict without "parent"...})` must both succeed.
      Confirm they raise `ValidationError` today.
- [x] 2.2 GREEN: give `FieldData.parent` a `= None` default in `core/io_model/_field.py`
      (keep the `PlainValidator(_coerce_parent)`).
- [x] 2.3 Audit the other sub-models against what the legacy encoder can omit: write a unit
      test per model (`MemoryConfiguration`, `ConstraintCollection`, `BitMapData`,
      `RegisterData`) that `model_validate`s a minimal legacy-shaped dict. `RegisterData`'s
      `constraints`/`bit_fields`/`bit_map` are expected to already pass (legacy always emits
      `{}`/`[]`); add a default/`Optional` for any field that doesn't. (Outcome: only
      `FieldData.parent` needed a change; `MemoryConfiguration` / `ConstraintCollection` /
      `BitMapData` / `RegisterData` already accepted their minimal legacy dict and just got
      regression-guard tests.)
- [x] 2.4 Fix the stale B7 status-log note in `design.md` (the "parent already defaults to
      None" claim — it doesn't) — already corrected in the design refresh; confirm it reads
      right after this slice.
- [x] 2.5 Full suite green; `design.md` bullet ("**Field slice B7.6** …"); commit.

### 3. Slice B8 — `Field.parent` serialize-flip

- [x] 3.1 RED: unit test — after `add_field` / `convert_to_local` / `convert_to_global` /
      YAML decode, `field.data.parent` matches what `__encode_core_parameters` would emit
      (structured_name if the parent register has one, else canonical_id; absent for globals).
      Confirm the current code (which computes `parent` fresh from the live register and
      ignores `data.parent`) fails at least the "reflected in `data.parent`" assertion.
- [x] 3.2 GREEN: add `Field.__mirror_parent_to_base` (recompute-fresh: structured_name or
      canonical_id or None-for-global), call it from `record_parent`, `convert_to_local`,
      `convert_to_global`, and re-run it at encode time (B7.5 pattern). `__encode_core_parameters`
      reads the `parent` value from `self.__base.parent` via `_serialize_parent`.
- [x] 3.3 `Field.parent` the property is unchanged — still returns the live `__parent_register`
      (live-collaborator rule); add a test pinning that.
- [x] 3.4 `tests/ci/integration/` round-trip: a map with a local field on a structured-named
      register, a local field on a bare register, and a global field — all three `parent`
      encodings byte-identical before/after.
- [x] 3.5 Full suite green; `design.md` bullet; commit. (consistency check: encode-time
      `ConfigurationError` keyed off the live `__parent_register`; handles `structured_name is
      None` by not consulting the model.)

### 4. Slice B9 — `global` stays derived (doc + test only)

- [x] 4.1 Test in `tests/ci/unit/core/elements/field/` pinning that `field["global"]` tracks
      `__parent_register` linkage through `convert_to_local` / `convert_to_global`, and that
      `FieldData` has no `global` field.
- [x] 4.2 `design.md` bullet stating `global` is intentionally not migrated (same as
      `Register.is_global`, RN3); commit. No production change.

### 5. Slice B10 — user params: cross-link only

- [x] 5.1 No code. Add a `design.md` migration-status bullet: `Field` user-defined parameters
      stay on the legacy `Parameter` dict; `specs/features/012-io-model-user-defined-parameters/`
      owns wiring them onto `FieldData` extras; this is an RM5 prerequisite. Commit (doc-only).
      (Done: "**Field slice B10**" bullet added — also covers the identical `Register`/`Module`
      deferral. Group F complete.)
      - **Superseded 2026-09-10 by Group UD** (§26a–26d): the `extra="allow"` deferral-to-012
        approach is replaced by a declared `userDefined:` sub-member owned by `004`. B10's
        cross-link to `specs/features/012` is historical.

### 6. Slice B11 — mark `Field` legacy (de)serialization obsolete

**Execute only after task 27 (RM5).** Listed here to keep it with its group.

- [ ] 6.1 **Gated on RM5.** When RM5 has landed: add obsolete-marker comments to
      `Field.from_yaml_data` / `to_yaml_data` (`_configuration.py:311,321` style), plus a test
      asserting `io_model`-driven decode/encode of a field is equivalent to the legacy path.
      Commit.

---

## Group R — finish `Register`

### 7. Slice RN12 — `Register.bit_map` serialize-flip

- [x] 7.1 RED: unit test — `register.core_parameters["bitmap"]` / `to_yaml_data()`'s `bitmap`
      key reads from `RegisterData.bit_map`, and stays correct after a post-`map_bits` mutation
      (B7.5 encode-time re-run). Confirm it currently reads the legacy `BitMap`.
- [x] 7.2 GREEN: add `"bit_map"` → `"bit_map"` to `_BASE_SERIALIZE_ONLY_KEYS`; route the
      `bitmap` key's encoded representation through `RegisterData.bit_map`; re-run
      `__mirror_bit_map_to_base` at encode time. `Register.bit_map` the property is unchanged
      (live `BitMap` for `map_bits`). *(bit_map NOT added to `_BASE_SERIALIZE_ONLY_KEYS` —
      dead-entry, per review; dedicated explicit branches instead — see design.md RN12 bullet)*
- [x] 7.3 Byte-identical check against `tests/ci/integration/` incl.
      `TestStructuredNameCutoverTokens` (`m0.r0` / `destinationId` literals).
- [x] 7.4 Full suite green; `design.md` bullet; commit.

### 8. Slice RN13 — `next_field_index` counter persistence

- [x] 8.1 RED: `tests/ci/integration/` round-trip — create a register, add fields, save, load,
      add another field; assert its structured-name index does not collide with a
      previously-assigned one (i.e. the counter survived the round-trip). Confirm it fails
      today. *(Wording imprecise — that round-trip already PASSES via the legacy
      `nextFieldIndex` path. Honest RED used instead: a unit assertion in
      `tests/ci/unit/core/elements/register/test_register_data.py::TestNextFieldIndexMirroredToRegisterData`
      that `register.data.next_field_index` tracks the real counter after `add_field` and after a
      `from_yaml_data` decode. Same as RN12's 7.2 divergence; see the RN13 design bullet.)*
- [x] 8.2 GREEN: mirror the register's real next-field counter onto
      `RegisterData.next_field_index` at mirror time; encode it under `nextFieldIndex`.
- [x] 8.3 Full suite green; `design.md` bullet; commit.

### 9. Slice RN14 — mark `Register` legacy (de)serialization obsolete

**Execute only after task 27 (RM5).** Listed here to keep it with its group.

- [ ] 9.1 **Gated on RM5.** Same shape as B11: obsolete-marker comments + equivalence test.
      Commit.

---

## Group M — migrate `Module` (`core/elements/module/_module.py`)

Test locations for every RED sub-task in this group (mirroring package layout):
- `io_model` model tests → `tests/ci/unit/core/io_model/test_module.py`,
  `tests/ci/unit/core/io_model/test_registermap.py`
- `Module` wrapper tests → `tests/ci/unit/core/elements/module/` (extend `test_module.py`,
  `test_module_parameters.py`, `test_structured_name.py`, `test_yaml_io.py` as fits the slice)
- round-trip / whole-map → `tests/ci/integration/` (`test_yaml_io.py`, `test_register_map*.py`)

### 10. Slice MN0a — `io_model` module/registermap file rename (pure move)

- [x] 10.1 `git mv registermap/core/io_model/module.py registermap/core/io_model/_module.py`
      and `.../registermap.py` → `.../_registermap.py`.
- [x] 10.2 Re-export `ModuleData`, `ModuleEncapsulation`, `RegisterMap` (keep the bare name —
      design MN0 note) from `core/io_model/__init__.py`; fix all imports.
- [x] 10.3 `pytest tests/ci/unit tests/ci/integration` green (no behaviour change);
      `ruff`/`mypy` clean; `design.md` bullet; commit.

### 11. Slice MN0b — `ModuleData` / `io_model.RegisterMap` model-semantics

- [x] 11.1 RED: unit tests in `tests/ci/unit/core/io_model/` — (a) `ModuleData.model_validate`
      of a camelCase dict (`structuredName`, `nextRegisterIndex`) round-trips `by_alias=True`
      unchanged; (b) `ModuleData(name=None)` / omitted `structured_name` / omitted `instances`
      all succeed; (c) same alias check for `io_model.RegisterMap` (`nextModuleGlobalFieldIndex`);
      (d) audit `ModuleData.constraints` / `ModuleData.registers` (both required, no default,
      `module.py`) against what the legacy `Module` encoder emits — expected: always emitted,
      mirroring `Register` — so a B7.6-style regression-guard test, not necessarily a model
      change. Confirm they fail today.
- [x] 11.2 GREEN: add `pydantic.Field(alias=...)` + `populate_by_name=True` to `ModuleData`
      (`structuredName`, `nextRegisterIndex`) and `io_model.RegisterMap`
      (`nextModuleGlobalFieldIndex`); `ModuleData.name: Optional[str] = None`;
      `ModuleData.structured_name: OptionalStructuredName = None`;
      `ModuleData.instances: int = 1`. Add a default for `ModuleData.constraints` /
      `ModuleData.registers` only if the encoder can genuinely omit them (expected: it can't —
      keep required, regression-guard test only).
- [x] 11.3 Full suite green; `design.md` bullet; commit.

### 12. Slice MN1 — construct `ModuleData` `__base`, expose `module.data`

- [x] 12.1 RED: unit test — `Module(...).data` is a `ModuleData`; `module["description"] = "x"`
      is reflected in `module.data.description`; `_assign_structured_name` fills
      `module.data.structured_name`. Confirm no `.data` today.
- [x] 12.2 GREEN: build a private `__base: ModuleData` in `Module.__init__`; add the read-only
      `data` property; str-guarded write-through for `description`/`summary` (Field B1 / RN1
      shape); sync `structured_name` in `_assign_structured_name`.
      `constraints`/`registers`/`instances` remain inert snapshots.
- [x] 12.3 Full suite green; `design.md` bullet; commit.

### 13. Slice MN2 — `Module` `name` write-through

- [x] 13.1 RED: `module["name"] = "m"` and the YAML `acquire_name` decode both reflected on
      `module.data.name` (str-guarded); reads still legacy. Confirm fails.
- [x] 13.2 GREEN: mirror `name` onto `__base` in `__setitem__` and `acquire_name` (RN2 shape).
- [x] 13.3 Full suite green; `design.md` bullet; commit.

### 14. Slice MN3 — `Module` `instances` write-through

- [x] 14.1 RED: `module["instances"] = 4` reflected on `module.data.instances`; a non-int
      legacy value is left un-mirrored and round-trips untouched (NOT hardened — design MN3).
      Confirm fails.
- [x] 14.2 GREEN: int-guarded mirror in `__setitem__` / decode. (decode mirror deferred — no
      `instances` decode handler exists, and adding one surfaces a multi-instance-module
      load-realization crash needing its own fix; `TestMultiInstanceModuleRoundTrip` xfail-pins it.)
- [x] 14.3 Full suite green (1016 passed, 1 xfailed); `design.md` bullet; commit.

### 15. Slice MN4 — `Module` scalar read-flip

- [x] 15.1 RED: `module["description"]` / `["summary"]` / `["name"]` / `["instances"]`,
      `canonical_id`, and YAML encode all read from `__base` (Module has no `core_parameters`
      property). §6 test: a decoded module that omits `description`/`summary` now serializes `""`
      not `null`. Plus non-str hardening tests (see 15.2).
- [x] 15.2 **§6 sign-off** obtained on the `null` → `""` normalization (RN4 precedent). User also
      directed that a non-str `description`/`summary`/`name` should raise a type error (not
      silently normalize) — MN4 raises `ConfigurationError` at `__setitem__` + decode (Field B3
      shape). Register left inconsistent → task 15.5.
- [x] 15.3 GREEN: `_BASE_READ_KEYS`-style flip for description/summary/name; `__read_instances`
      guarded flip for `instances` (non-int/bool falls back to legacy, per MN3). Shared
      `acquire_str_scalar` decode helper replaces the three per-key acquire funcs.
- [x] 15.4 `tests/ci/integration/test_yaml_io.py::TestModuleOmittedScalarsNormalizeOnRoundTrip`
      round-trip for the omitted-key case; full suite green (1028 passed, 1 xfailed);
      `design.md` bullet; commit.
- [ ] 15.5 **Follow-up (user-requested alignment):** make `Register` raise `ConfigurationError`
      on a non-str `description`/`summary`/`name` at `__setitem__` and YAML decode, matching
      `Module` (MN4) and `Field` (B3). RN4's unconditional read-flip currently normalizes such a
      value to the `RegisterData` default silently. Own commit, own red-green-review.

### 16. Slice MN5 — `Module` constraints write-through

- [x] 16.1 RED: mutating `module["constraints"]` (add/remove/load) is reflected on
      `module.data.constraints`. Confirm fails.
- [x] 16.2 GREEN: attach a `ConstraintsChangeObserver` (RN5's `core/observer/_constraints.py`,
      no new type) to the module's constraint table's `constraints_change_notifier`;
      `review_constraints_change` re-mirrors `table.to_yaml_data()["constraints"]` →
      `ConstraintCollection.model_validate` (pydantic `ValidationError` → `ConfigurationError`);
      `acquire_constraints` mirrors the initial load.
- [x] 16.3 Full suite green; `design.md` bullet; commit.

### 17. Slice MN6 — `Module` constraints serialize-flip

- [x] 17.1 RED: `module` core_parameters / YAML encode reads `constraints` from `__base`;
      `module["constraints"]` still returns the live `ConstraintTable`. Confirm the encode path
      is still legacy.
- [x] 17.2 GREEN: `_BASE_SERIALIZE_ONLY_KEYS`-style flip (RN8 shape).
- [x] 17.3 Byte-identical `tests/ci/integration/` check; full suite green; `design.md` bullet;
      commit.

### 18. Slice MN7 — `Module` registers-collection write-through

- [x] 18.1 RED: after `add_register` and after the YAML `acquire_registers` load path,
      `module.data.registers` rebuilds from each `RegisterInstance.data`; stays fresh after a
      later mutation to a contained register (B7.5). Confirm fails.
- [x] 18.2 GREEN: `Module.__mirror_registers_to_base`, called at both sites and re-run at
      encode time; recompute-fresh from `RegisterInstance.data` wrapped in
      `RegisterEncapsulation`.
- [x] 18.3 Full suite green; `design.md` bullet; commit.

### 19. Slice MN8 — `Module` registers-collection serialize-flip

- [x] 19.1 RED: `module` core_parameters / YAML encode reads the `registers` list from
      `__base`; `module["registers"]` still returns the live dict `export/base/` iterates.
- [x] 19.2 GREEN: `_BASE_SERIALIZE_ONLY_KEYS`-style flip with a dedicated encode branch for the
      on-disk `registers` key shape (RN11's `bitFields` branch is the precedent for a
      list-of-encapsulations key).
- [x] 19.3 Byte-identical `tests/ci/integration/` check incl. a multi-register multi-module
      map; full suite green; `design.md` bullet; commit.

### 20. Slice MN9 — `Module` `next_register_index` counter persistence

Also close the `acquire_user_defined_parameters` phantom-capture of `structuredName`/
`nextRegisterIndex` here — `Module` has the identical bug fixed for `Register` in slice
B7.5-followup (1b); deferred to this slice because MN9 + MN7-MN8 rework Module's exact
decode/encode path and add the encode-time re-mirror + round-trip tests that cover it. See the
B7.5-followup bullet in `design.md`.

Two properties of the `Module` bug that shape the RED test here:

- The `nextRegisterIndex` stale-overwrite only MANIFESTS on a *second* load→`add_register`→save
  cycle — the first save→load→`add_register`→save round-trips a still-correct counter. So MN9's
  RED test for this must be a *double* round-trip (load → `add_register` → save → reload → assert
  `nextRegisterIndex` not regressed / no structured-name collision), not a single cycle; a
  single-cycle assertion would likely pass even with the bug present.
- The `structuredName` phantom-capture has NO trigger in any current flow — a module's
  `structured_name` is immutable post-assignment, so no round-trip test will catch it until/unless
  a future slice adds structured-name mutability (rename support etc.). That mutability is the
  precondition that turns it into a live bug; fixing it now is defensive only.

- [x] 20.1 RED: round-trip — save/load a module, `add_register`, assert no structured-name
      index collision. Confirm fails. *(Honest RED: a **double** round-trip integration test
      `test_yaml_io.py::TestModuleNextRegisterIndexSurvivesDoubleRoundTrip` — RED on the
      structured-name collision via the phantom-capture — plus a
      `module.data.next_register_index` staleness unit assertion
      `test_module_data.py::TestNextRegisterIndexMirroredToModuleData` for the counter mirror,
      RN13 precedent; a single round-trip already passes via the legacy path. See the MN9
      status-log bullet.)*
- [x] 20.2 GREEN: mirror the counter onto `ModuleData.next_register_index` (alias
      `nextRegisterIndex`) at mirror time, wired to `_next_register_structured_name`. Also
      closed the `acquire_user_defined_parameters` phantom-capture of
      `structuredName`/`nextRegisterIndex` via a module-level `_PHANTOM_USER_PARAM_ON_DISK_KEYS`
      frozenset (B7.5-followup(1b) pattern). Legacy `nextRegisterIndex` serialize path unchanged
      (capability slice — serialize-flip deferred to RM6).
- [x] 20.3 Full suite green (1042 passed, 1 xfailed); `design.md` bullet; commit.

### 21. Slice MN10 — mark `Module` legacy (de)serialization obsolete

**Execute only after task 27 (RM5).** Listed here to keep it with its group.

- [ ] 21.1 **Gated on RM5.** Obsolete-marker comments + equivalence test. Commit.

---

## Group RM — migrate the top-level `RegisterMap` (`core/_registermap.py`)

Test locations for every RED sub-task in this group (mirroring package layout):
- `io_model` model tests → `tests/ci/unit/core/io_model/test_registermap.py`
- `RegisterMap` wrapper tests → `tests/ci/unit/core/test_registermap.py` (new file, sibling of
  the existing `tests/ci/unit/core/test_modules_parameter.py`)
- round-trip / whole-map / legacy-fixture → `tests/ci/integration/test_yaml_io.py`,
  `tests/ci/integration/test_register_map*.py`

### 22. Slice RM0 — reconcile `io_model.RegisterMap.load()` with the on-disk format

- [x] 22.1 RED: `tests/ci/integration/` — round-trip a real `_PRE_006_YAML_FIXTURE`
      (`tests/ci/integration/test_yaml_io.py`) and a post-006 fixture through
      `io_model.RegisterMap.load(yaml.safe_load(...))`; assert missing `structuredName`s are
      backfilled and `nextModuleGlobalFieldIndex` / `nextRegisterIndex` / `nextFieldIndex` are
      consistent afterward. Confirm the backfill loop is currently a no-op (camelCase keys not
      seen). *(Two-test class `TestIoModelRegisterMapLoadCamelCaseOnDisk` in `test_yaml_io.py`: test 1 = the RED regression on `_PRE_006_YAML_FIXTURE` (field `structured_name` backfill no-op + counter undercount); test 2 = a post-006 characterization guard that passes before and after — pydantic prefers the camelCase alias, so a genuine post-006 doc already loaded correctly. See the RM0 status-log bullet.)*
- [x] 22.2 GREEN: rework `RegisterMap.load` in `core/io_model/_registermap.py` to run against
      alias-normalized keys — do an initial `model_validate` pass (possible after MN0b's
      aliases), backfill structured names on the validated model (or re-dump and walk), then
      re-validate. Keep the docstring's counter-consistency guarantee. *(model_validate-first: validate once (both camelCase aliases and snake_case field names accepted), walk the validated model, backfill `structured_name`, seed+persist the three counters. No closing re-validate — see the "22.2 wording divergence" note in the RM0 status-log bullet.)*
- [x] 22.3 Full suite green; `design.md` bullet; commit. (Bugfix slice — regression test in
      the same commit.) *(Full `tests/ci/unit tests/ci/integration` green: 1044 passed, 1 xfailed; `ruff`/`mypy` clean; coverage 97%.)*

### 23. Slice RM1 — construct `io_model.RegisterMap` `__base`, expose `.data`

- [x] 23.1 RED: `RegisterMap().data` is an `io_model.RegisterMap`; `["description"]`
      write-through reflected; `data.memory_space` **is the same instance** as the wrapped
      `core` `MemoryConfiguration`'s own `__base` (not a copy). Confirm no `.data` today.
- [x] 23.2 GREEN: build `__base` in `RegisterMap.__init__`; `data` property; str-guarded
      `description`/`summary` write-through; wire `memory_space` to share the migrated
      `MemoryConfiguration`'s inner model (design RM1 — record the exact mechanism used:
      `model_construct`, a read-through property, etc.).
- [x] 23.3 Full suite green; `design.md` bullet; commit.
      - Mechanism recorded (design RM1 bullet): plain construction +
        plain re-assignment — `io_model.RegisterMap(memory_space=...,
        modules=[])` and later `__base.memory_space = ...` both keep object
        identity (no `validate_assignment`, `revalidate_instances=never`); no
        `model_construct` / read-through property needed. Decode path re-wires
        `__base.memory_space` after `acquire_memory_space` swaps the wrapper.

### 24. Slice RM2 — modules-collection write-through

- [x] 24.1 RED: after `add_module` and the YAML load path, `map.data.modules` rebuilds from
      each `Module.data`; stays fresh after a later mutation inside a module (B7.5). Confirm
      fails.
- [x] 24.2 GREEN: `RegisterMap.__mirror_modules_to_base`, called at both sites and re-run at
      encode time.
- [x] 24.3 Full suite green; `design.md` bullet; commit.

### 25. Slice RM3a — scalar serialize + read-flip

RM3 was split (user-approved) into RM3a (scalar read-flip, this section) and RM3b (modules
serialize-flip, section 25b) — flip 2 is MN8 one level deeper and does not fit one reviewable
slice alongside flip 1. Design's standing rule permits the split. **RM3b was later cancelled
(2026-09-09) and folded into RM6 — see §25b.** RM3a stands as the whole of RM3 that landed as
its own slice.

- [x] 25a.1 RED: `description`/`summary` read from `__base` (`_BASE_READ_KEYS`-style,
      `_registermap.py`); YAML encode of `description`/`summary` reads from `__base`.
      §6 test: fixture omitting `description`/`summary` re-saves as `""` not `null`.
      Confirm fails.
      - RED confirmed: `TestRegisterMapScalarReadFlip` (4, `assert 'x' == 'changed'`),
        `TestRegisterMapOmittedScalarsNormalizeOnRoundTrip` (`assert None == ''`).
- [x] 25a.2 §6 sign-off: ALREADY GRANTED (RN4/MN4 precedent) — record only.
- [x] 25a.3 GREEN: `_BASE_READ_KEYS` + `__getitem__` read-flip; restructure
      `to_yaml_data`'s loop to per-key `.items()` dispatch with a `_BASE_READ_KEYS`
      encode branch. Hardening decision (permissive vs. raise) recorded in design bullet;
      default permissive, defer raise to task 15.5.
      - Stayed PERMISSIVE (kept RM1's isinstance guard). No helper factored.
- [x] 25a.4 `TestRegisterMapByteIdenticalRoundTrip` stays green; full suite green;
      `design.md` RM3a bullet; commit.
      - 1058 passed / 1 xfailed; ruff/mypy clean; coverage 97%.

### 25b. Slice RM3b — modules serialize-flip — CANCELLED, folded into RM6 (2026-09-09)

RM3b is not a slice. A tdd-orchestrator run reached GREEN, but the architecture-reviewer
(3 passes) established the modules serialize-flip is **inert before RM6**:
`RegisterMap.__mirror_modules_to_base()` rebuilds `__base.modules` from the live module
dict on every access, and each `encapsulation.module` *is* that live `Module.__base` by
reference — so "encode from `__base.modules`" is byte-for-byte and provenance-for-provenance
identical to today's `[m.to_yaml_data() for m in live]` until RM6 adds the recursive
whole-tree re-mirror. Reproducing `Module.to_yaml_data`'s Modes/StructuredName/user-param
handling up in `_registermap.py` now = code RM6 must re-consolidate. The only non-cosmetic
scrap (inlining `ModulesParameter.to_yaml_data()`'s one-line loop to drop a delegation hop)
is not worth a slice — RM7 retires that `Parameter` subclass wholesale.

- [x] 25b — CANCELLED. Staged prod + test changes reverted. `design.md` RM3b migration-status
      bullet rewritten to "CANCELLED, folded into RM6"; §28 (RM6) updated to absorb the modules
      encode source-move. Per-module content is **already** io_model-sourced transitively today
      (MN4/MN6/MN8 inside `Module.to_yaml_data`); only the top-level `modules` list assembly
      stays legacy until RM6.
      Next order: RM4 (§26).

### 26. Slice RM4 — `next_module_global_field_index` counter persistence

- [x] 26.1 RED: round-trip — save/load a map with global fields, add a module or global field,
      assert no module/global-field index collision. Confirm fails.
      - Wording divergence (RN13 8.1 / MN9 20.1 precedent): the round-trip "no collision"
        scenario already passes via the legacy `nextModuleGlobalFieldIndex` path. Honest RED was
        a `map.data.next_module_global_field_index` staleness unit assertion
        (`test_registermap_data.py::TestNextModuleGlobalFieldIndexMirroredToRegisterMapData`,
        3 methods: add_module, global field via `Register.add_field(is_global=True)`, decode
        round-trip) -- all RED with `assert 0 == N`. See design.md RM4 bullet.
- [x] 26.2 GREEN: mirror the counter onto `io_model.RegisterMap.next_module_global_field_index`
      (alias `nextModuleGlobalFieldIndex`) at mirror time.
      - New `RegisterMap.__mirror_next_module_global_field_index_to_base()`; primary freshness is
        the re-run in the `data` getter + `to_yaml_data` (counter lives on the shared
        `SetCollection`, bumped from `Module`/`Register` too -- sites `RegisterMap` can't hook);
        `add_module` + decode-closure hooks are defensive-only. Legacy serialize path unchanged,
        no `_BASE_*_KEYS` entry (serialize-flip rides RM6).
- [x] 26.3 Full suite green; `design.md` bullet; commit -> leave staged.
      - 1061 passed / 1 xfailed; ruff/mypy clean; coverage 97%; `pre-commit run --all-files` green.

---

## Group UD — isolate user-defined parameters under a `userDefined:` sub-member

Added 2026-09-10 (user decision), spec-reviewed. **Supersedes the `specs/features/012`
external dependency** — `004` now owns user-param handling end to end (see `requirements.md`
Non-goal 2 carve-out). Rationale in the design's Group UD bullets; in short: nesting user
params under one declared `userDefined: dict` field (instead of arbitrary top-level element
keys held via `extra="allow"`) collapses the decode filter, the `_`-prefix guard, the
phantom-capture bug class, and RM6's stale-`model_extra` problem into one ordinary pydantic
field. Cost: a sanctioned §6 on-disk relocation, which lands with RM6, plus a narrow
forward-compat regression (older build round-tripping a newer-schema file misfiles the new
declared key under `userDefined:`) — accepted, §6 is a backward-compat guarantee.

**Placement / gating.** Sits after RM4, before RM5. Strictly, **only UD0 gates RM5** (its
`load()` sweep populates `model.user_defined`, which RM5's inverted decode reads); UD1–UD3 are
the encode mirror and gate **RM6**. The plan runs all four before RM5 anyway — cheap
capability slices, simpler to keep the group together. Otherwise leaf-model work
(`FieldData`/`RegisterData`/`ModuleData` + `io_model.RegisterMap.load()`), same character as
Groups F/R/M.

### 26a. Slice UD0 — `userDefined` model field + `load()` upgrade sweep

- [x] 26a.1 RED: unit tests against `io_model` —
      (a) `io_model.RegisterMap.load(<raw dict with a top-level `myMeta: 1` key on a module /
          register / field block>)` yields a model whose corresponding `ModuleData` /
          `RegisterData` / `FieldData` has `.user_defined == {"myMeta": 1}`, and whose
          `.model_dump(by_alias=True)` emits `userDefined: {myMeta: 1}` — not a top-level
          `myMeta`;
      (b) a `_`-prefixed key (`_address`) on the same block is NOT swept into `user_defined`;
      (c) an unknown key (a typo of a real key included) still round-trips, now under
          `userDefined`.
      Confirm fails today (`extra="allow"` keeps `myMeta` top-level; no `user_defined` field).
      (RED confirmed failing on `AttributeError: 'RegisterData' object has no attribute 'user_defined'` / `KeyError: 'userDefined'`.)
- [x] 26a.2 **Verify the sweep is the only raw-dict → `model_validate` path.** `extra="ignore"`
      silently drops non-declared keys at *any* `model_validate` of a raw element block that
      does not first pass through `load()`'s sweep — data loss, not the advertised
      indent-only relocation. Grep for `ModuleData(`/`RegisterData(`/`FieldData(` and
      `.model_validate(` construction sites; confirm every one either takes explicit keyword
      args from a wrapper (not raw YAML) or goes through `load()`. Record the finding in the
      design bullet, plus a note that any future raw-dict validate site must route through the
      sweep or replicate it. If a second raw-dict path exists today, STOP and raise it — the
      sweep must cover it before GREEN.
      (PASSED — sole raw-dict→model_validate path confirmed; code comment added at the sweep.)
- [x] 26a.3 **§6 sign-off — BLOCKING, get it before GREEN.** On-disk change: a
      module/register/field's user-defined parameters move from bare top-level keys in that
      element's YAML block to entries under a `userDefined:` mapping in the same block.
      Enumerate for the user: (i) which keys relocate — any key not in that element's declared
      schema and not `_`-prefixed; (ii) indent-only — key names, values, and types unchanged;
      (iii) old files still load (the sweep upgrades them in memory); (iv) the re-saved shape
      changes only once RM6 makes `model_dump` the encoder — UD0 itself is byte-identical on
      disk; (v) the narrow forward-compat regression (older build round-tripping a
      newer-schema file misfiles the new declared key under `userDefined:`). Record the granted
      sign-off verbatim in the design bullet.
      (§6 sign-off granted 2026-09-10, recorded verbatim in the design status bullet.)
- [x] 26a.4 GREEN:
      - Add `user_defined: dict[str, typing.Any] = pydantic.Field(default_factory=dict,
        alias="userDefined")` to `ModuleData` / `RegisterData` / `FieldData`
        (`core/io_model/_module.py` / `_register.py` / `_field.py`).
      - Swap each model's `model_config` from `extra="allow"` to `extra="ignore"` (the sweep
        re-homes every real user key before validate; `ignore` over `forbid` so a genuinely
        unknown key from a newer build is not a hard load error).
      - `io_model.RegisterMap.load()`: BEFORE `model_validate`, recursively walk the raw
        `data` dict (map → modules → registers → bit_fields, mirroring the existing
        validated-model walk) and, per element block, fold every key that is neither a
        declared field/alias of that block's model nor `_`-prefixed into that block's
        `userDefined` sub-dict. Known-key set per level =
        `set(Model.model_fields) | {f.alias for f in Model.model_fields.values() if f.alias} | {"userDefined"}`
        (superset — see design.md UD0 bullet for why the alias-only form was rejected). This one
        `startswith("_")` check replaces every scattered legacy `_`-prefix filter.
      - No new `_BASE_*` entry; legacy `acquire_user_*` / `__encode_user_parameters` paths
        untouched this slice — consistent, since pre-RM6 the on-disk shape does not change.
      (Done, BUT known-key set implemented as the superset, not the alias-only formula shown above — see design.md UD0 bullet.)
- [x] 26a.5 Rewrite the 3 `Test*DataUserDefinedParameters` (`tests/ci/unit/core/io_model/
      test_{module,register,field}.py`) for the `userDefined` shape. Update any `tests/ci/`
      fixture carrying a user param — grep `tests/ci/**/*.yml` plus the inline-fixture strings
      in `tests/ci/integration/test_yaml_io.py` and `tests/ci/unit/core/elements/*/test_yaml_io.py`.
      (3 model tests rewritten; `TestModuleDataLegacyOmitGuard`/`TestRegisterDataLegacyOmitGuard` updated for `extra="ignore"` dropping the `_`-prefixed computed keys; no `.yml` fixture carried a user param.)
- [x] 26a.6 Add a `tests/ci/integration/` round-trip (constitution §8): load a legacy-shaped
      map carrying a user param on a module, a register, and a field; assert it loads, the
      params are readable via `element['name']`, and re-save is byte-identical (legacy encoder
      still in use pre-RM6). A second assertion on `map.data` (`ModuleData.user_defined` etc.)
      confirms the sweep populated the model.
      (`TestUserDefinedParametersRoundTrip` (2 methods) added — the `map.data` assertion was done via `io_model.RegisterMap.load()` directly (the sweep isn't wired into `core.RegisterMap.from_yaml_data` until RM5).)
- [x] 26a.7 Pre-existing-bug tracker (AGENTS.md "bug noticed during unrelated work"): the UD0
      review found MN8 already drops register/field user params from a whole-map
      `to_yaml_data()`. Added `tests/ci/integration/test_yaml_io.py::
      TestRegisterAndFieldUserParamsSurviveWholeMapRoundTrip` as `xfail(strict=True)` —
      promote to a normal assertion when UD1/UD2 flip it. (Independently reproduced:
      module param survives, register + field params `KeyError` on reload.)
- [x] 26a.8 Full `pytest tests/ci/unit tests/ci/integration` green; byte-identical YAML still
      holds (UD0 changes no encoder); `design.md` Group UD bullet + a "## Migration status"
      bullet (record the §6 sign-off, the sole-entry-point finding, and the
      `model_fields`-derived known-key technique); commit.
      (Full suite 1067 passed / 2 xfailed; pre-commit all Passed; unit coverage 95.6%; staged, not committed (GPG).)

### 26b. Slice UD1 — `Field` user-param encode mirror

Capability slice, RN13/MN9/RM4 shape. Legacy encode/decode paths unchanged. The
`acquire_user_*` call site added here is throwaway scaffolding — RM5's decode inversion
deletes that closure and populates `__user_data` from `model.user_defined` instead (same as
the RN13/MN9/RM4 write-site hooks).

- [x] 26b.1 RED: unit in `tests/ci/unit/core/elements/field/` — `field["myKey"] = "v"` then
      `field.data.user_defined == {"myKey": "v"}`; and after `Field.from_yaml_data(<field dict
      with a user param>)`, same. Confirm both RED (`field.data.user_defined` stays `{}`).
      *(Landed in `test_field_data.py::TestFieldUserDefinedMirror` (consolidated next to B8's
      `TestFieldParentSerializeFlip`), not a standalone file — cleanliness-reviewer. 3rd method
      `test_user_defined_survives_commit_base_rebuild_on_size_write` pins the `_commit_base` `user_defined=`
      carry.)*
- [x] 26b.2 GREEN: `Field.__mirror_user_params_to_base()` — clear-and-rebuild
      `self.__base.user_defined = {k: p.value for k, p in self.__user_data.items()}`
      (insertion order preserved). Call from `__setitem__`'s user-param branch, from
      `acquire_user_parameters` on decode, and re-run at encode time in
      `__encode_core_parameters` (next to `__mirror_parent_to_base`). Legacy
      `__encode_user_parameters` still emits from `__user_data` — unchanged.
- [x] 26b.3 Full suite green; byte-identical YAML; `design.md` bullet; commit.
      *(1070 passed / 2 xfailed; ruff/mypy clean; unit coverage 95.6%; `pre-commit run --all-files`
      green; byte-identical YAML confirmed HEAD-vs-working. Staged, not committed (GPG). `xfail`
      `TestRegisterAndFieldUserParamsSurviveWholeMapRoundTrip` still xfail — UD2 flips it.)*

### 26c. Slice UD2 — `Register` user-param encode mirror

- [x] 26c.1 RED: `register["myKey"] = "v"` → `register.data.user_defined == {"myKey": "v"}`;
      and after decode. Confirm RED.
      *(Landed in `test_register_data.py::TestRegisterUserDefinedMirror` — 2 methods, appended to
      the existing `RegisterData`-focused test module; no third "survives rebuild" case — see
      26c.2 note. Both failed `assert {} == {'myKey': 'v'}` before GREEN.)*
- [x] 26c.2 GREEN: `Register.__mirror_user_params_to_base()`, same shape as UD1; call sites =
      `__setitem__` user branch, `acquire_user_defined_parameters`, encode-time re-run in
      `__encode_core_parameters`. `_PHANTOM_USER_PARAM_ON_DISK_KEYS` untouched (legacy-decode
      path only; RM5 obviates it).
      *(No `_commit_base`-style carry needed, unlike UD1/`Field` — `RegisterData` is constructed
      exactly once, in `Register.__init__`, never rebuilt elsewhere in `_register.py`
      (grep-confirmed one `RegisterData(` call site) — architecture-reviewer confirmed this is a
      real asymmetry with UD1, not an oversight.)*
- [x] 26c.3 Full suite green; byte-identical YAML; `design.md` bullet; commit.
      *(1072 passed / 2 xfailed; ruff/mypy clean; unit coverage 95.6%; `pre-commit run --all-files`
      green; byte-identical YAML confirmed HEAD-vs-working. Staged, not committed (GPG).
      **The whole-map `TestRegisterAndFieldUserParamsSurviveWholeMapRoundTrip` xfail does NOT
      flip here** — verified empirically with `--runxfail` (still genuinely `KeyError`, not just
      xfail-marked). The UD1 status bullet's "UD2 flips it" claim was wrong; corrected in this
      commit along with the UD0 status bullet. Root cause: MN8 (`_module.py`) and RN11
      (`_register.py`) `model_dump(exclude={"user_defined": True, ...})` — load-bearing since UD0,
      untouched by this slice, closed only at RM6 (see the new flag on tasks.md task 28.2 and the
      UD2 design.md bullet). xfail test itself left completely untouched.)*

### 26d. Slice UD3 — `Module` user-param encode mirror

- [x] 26d.1 RED: `module["myKey"] = "v"` → `module.data.user_defined == {"myKey": "v"}`; and
      after decode. Confirm RED.
      *(Landed in `test_module_data.py::TestModuleUserDefinedMirror` — 2 methods, appended to
      the existing `ModuleData`-focused test module; no third "survives rebuild" case, same
      reason as UD2. Both failed `assert {} == {'myKey': 'v'}` before GREEN.)*
- [x] 26d.2 GREEN: `Module.__mirror_user_params_to_base()`, same shape; call sites =
      `__setitem__` user branch, `acquire_user_defined_parameters`, encode-time re-run in
      `__encode_core_parameters`.
      *(No `_commit_base`-style carry needed, same asymmetry as UD2 — `ModuleData` is
      constructed exactly once, in `Module.__init__`, never rebuilt elsewhere
      (grep-confirmed one `ModuleData(` call site) — architecture-reviewer confirmed.)*
- [x] 26d.3 Full suite green; byte-identical YAML; `design.md` bullet; **Group UD done**;
      commit.
      *(1074 passed / 2 xfailed; ruff/mypy clean; unit coverage 97.1%; `pre-commit run
      --all-files` green; byte-identical YAML confirmed via `git worktree add` against HEAD
      (not `git stash`) diffing `to_yaml_data()` output of an identically-constructed map.
      Staged, not committed (GPG). The whole-map `TestRegisterAndFieldUserParamsSurviveWholeMapRoundTrip`
      xfail does NOT flip here either, as expected — UD3 only mirrors `Module`'s own top-level
      user params, which were never affected by the MN8/RN11 excludes that gate the
      Register/Field case (see the UD2 design.md bullet); xfail test left completely
      untouched. **Group UD is now complete: UD0, UD1, UD2, UD3 all landed.**)*

---

## Group RM (continued)

### 27. Slice RM5 — decode inversion

- [ ] 27.1 **Verify every prerequisite is done**: RM0, B8, RN12, MN4, MN8, RN13, MN9, RM4,
      B7.6, MN0b, and **UD0** (`userDefined:` field + `load()` sweep — RM5's decode reads
      `model.user_defined`; without it the inversion drops every module/register/field user
      param). UD1–UD3 gate RM6, not RM5, but the plan lands all of Group UD before RM5 anyway
      — if any of UD0–UD3 is not done, STOP.
- [ ] 27.2 Decide the slice split (design RM5 says it likely needs more than one reviewable
      commit). Candidate split: (a) replace `from_yaml_data` for a map with no modules; (b) add
      modules; (c) add constraints/bit_maps; (d) legacy-backfill path. Add sub-tasks here once
      chosen.
      - **User-param decode read** (fold into whichever sub-slice builds each element): after
        constructing a `Field`/`Register`/`Module` wrapper from its validated
        `FieldData`/`RegisterData`/`ModuleData`, populate `element.__user_data` from
        `model.user_defined` — a plain dict, no filtering (UD0's sweep already did it). Retire
        that element's `acquire_user_*` closure. Round-trip integration test per level: a user
        param on a module / register / field survives inverted decode.
- [ ] 27.3 RED per sub-slice: an integration test that the inverted decode produces an
      object graph equivalent to the legacy decode for a representative fixture (start with
      `_PRE_006_YAML_FIXTURE`, then a post-006 fixture, then a constraint-heavy fixture).
- [ ] 27.4 GREEN: `RegisterMap.from_yaml_data` calls `io_model.RegisterMap.load(yaml_data)` and
      builds the wrapper graph from the validated model; retire the per-element
      `acquire_*` / `from_yaml_data` calls it replaces.
- [ ] 27.5 **§6 sign-off** on every error-type/message divergence from the legacy decoders
      (enumerate them in the slice's `design.md` bullet).
- [ ] 27.6 Full unit + integration suite green after each sub-slice; `design.md` bullet per
      sub-slice; commit per sub-slice.

### 28. Slice RM6 — encode via `model_dump`

Absorbs the cancelled RM3b (§25b): the top-level `modules` list is the last collection still
assembled the legacy way (`[m.to_yaml_data() for m in live]`); RM6's recursive re-mirror +
`model_dump` of `__base` covers it directly.

- [ ] 28.1 RED: `RegisterMap.to_yaml_data()` output is byte-identical to the pre-slice output
      for every `tests/ci/integration/` fixture, with encode now going through
      `__base.model_dump(by_alias=True, exclude_none=True)`.
- [ ] 28.2 GREEN: add a recursive re-mirror of the whole tree (map → modules → registers →
      fields) as the first step of `to_yaml_data`, then `model_dump`. Delete the per-element
      `__encode_*` chain it replaces.
      - **RM6 consolidation checklist:** Fold the `load()` raw-dict sweep walk into the single
        validated-model traversal (two parallel 3-deep walks today); drop the
        `bitFields`/`bit_fields` dual-key accommodation in the sweep — it exists only for
        snake_case test fixtures, not the on-disk shape RM0 pinned.
      - **Flagged during UD2 (2026-09-11), do not lose before this lands:** `_module.py`'s MN8
        `registers` branch and `_register.py`'s RN11 serialize-flip branch both currently call
        `model_dump(..., exclude={"user_defined": True, ...})` — unconditionally, regardless of
        content — to avoid emitting `userDefined: {}` on every register/field and breaking
        byte-identical YAML (load-bearing since UD0). Deleting the per-element `__encode_*` chain
        this task describes necessarily removes those two `exclude=` clauses along with everything
        else they're part of; make sure the replacement whole-tree `model_dump` (task 28.4 already
        specifies user params relocate under a `userDefined:` mapping, not flattened back to legacy
        flat keys — that is the sanctioned §6 on-disk shape change, not a bug to avoid) actually
        emits non-empty `user_defined` content and omits it (or emits `{}`, per whatever 28.3's
        alias/`exclude_none` audit decides) when empty. Closes
        `tests/ci/integration/test_yaml_io.py::TestRegisterAndFieldUserParamsSurviveWholeMapRoundTrip`
        (`xfail(strict=True)` since UD0; UD1+UD2 populate the mirrors but do NOT flip this test —
        verified empirically in UD2, see its design.md bullet) — remove the `xfail` marker as part
        of this task's GREEN and confirm it passes as a normal assertion.
- [ ] 28.3 §6 alias audit: assert every `io_model` field that legacy serialized under a
      camelCase key carries that alias (`FieldData` / `RegisterData` / `MemoryConfiguration` /
      `ConstraintCollection` / `BitMapData` / `ModuleData` / `io_model.RegisterMap`). Fix any
      gap.
- [ ] 28.4 Computed informational keys — legacy DOES emit these on every save (verified
      2026-08-29): `_module.py` emits `_address` + `_spanMemoryUnits`, `_register.py` emits
      `_size_memory_units`, `_instance.py` emits `_address`. Post-UD0 the models are
      `extra="ignore"`, so `model_dump()` NEVER carries these keys (they are not declared and
      never enter `__pydantic_extra__`) — the stale-reemit ambiguity is gone; RM6 must
      recompute-and-inject them at encode time to match legacy, OR drop them and get §6
      sign-off for the removal. Test the chosen behaviour against every
      `tests/ci/integration/` fixture; record the decision in the `design.md` bullet.
      **`userDefined` also `model_dump`s here** — this is where UD0's sanctioned §6
      relocation actually lands on disk (user params indent under `userDefined:`); the UD0
      sign-off covers it, restate it in this slice's bullet.
- [ ] 28.5 Doc: add one line to `docs/user-defined-parameters.rst` noting that on disk, user
      params now appear under a `userDefined:` mapping in each element's block (the Python API
      and the `_`-prefix rule it documents are unchanged). This is the slice where the shape
      actually lands on disk (constitution §6 — the doc describes the source format).
- [ ] 28.6 Full unit + integration suite green; **run the export harness**
      (`make -C tests/ci/export/c all`, `make -C tests/ci/export/cpp all`) — the exporter reads
      resolved properties, not YAML, so this should pass untouched; confirm.
- [ ] 28.7 `design.md` bullet; commit.

### 29. Slice RM7 — retire the legacy layer + set the dual-`__getitem__` end state

- [ ] 29.1 Inventory dead code: per-element `from_yaml_data`/`to_yaml_data`, `yaml.Export` /
      `yaml.Import` mixins, `_parameters.py` `Parameter` subclasses with no remaining
      constructor. Grep-verify each is unreferenced (outside tests that only test it).
- [ ] 29.2 Remove in reviewable batches, one commit per coherent batch; anything still used by
      `export/` stays and is noted in the commit message.
- [ ] 29.3 Update `design.md`'s "## Wrapping pattern" section to state the end state for the
      live-collaborator keys (`constraints`, `bit_map`, `fields`, `registers`, `modules`): one
      source of truth (`__base`) behind the legacy `__getitem__` object, not parallel storage.
- [ ] 29.4 Update `AGENTS.md`'s "Ongoing migration to pydantic" section — the migration is
      substantially complete; adjust the guidance accordingly.
- [ ] 29.5 Full suite green; `design.md` bullet marking the migration complete; commit.

---

## Final gate

- [ ] 90. `pre-commit run --all-files` clean (ruff format check, ruff check, mypy, unit tests,
      coverage ≥ 90% floor).
- [ ] 91. `pytest tests/ci/integration` green; `make -C tests/ci/export/c all` and
      `make -C tests/ci/export/cpp all` green.
- [ ] 92. `doc-consistency-adversary` pass over `AGENTS.md`, `specs/system/004-io-model-migration/`,
      and `registermap/core/` docstrings/comments — catch stale `io_model` references,
      `structure/` mentions, and dead file:line citations left by the migration.
