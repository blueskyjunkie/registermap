# Tasks: Legacy Layer `structured_name` Wiring

Implements: `design.md` in this directory

Break the design into small, independently testable steps, roughly in implementation order.
Each task should be small enough to review on its own. Check items off as they're completed;
leave the checklist in the spec as the historical record of how the feature was actually
built (update it if the plan changes mid-implementation rather than deleting history).

Order follows `design.md`'s confirmed migration order (`Module` → `Register` → `Field`): each
class's in-memory assignment logic lands with its own tests before YAML persistence is wired
for all three together, since `RegisterMap.from_yaml_data`/backfill is inherently cross-cutting.

## Reordering note (post-task-14 revision)

Task 14's original resolution (recorded below, still kept as history) picked "each legacy class
backfills independently" over routing through `core.io_model.RegisterMap.load`, because a
prototype showed the two YAML shapes don't line up: no aliases between legacy's camelCase keys
and `io_model`'s snake_case field names, *and* `field.parent`/`bitmap.destinationId` hold
`canonical_id` values in legacy today, not the `StructuredName`-shaped values `io_model.FieldData
.parent`/`io_model.BitMapData.destination_id` expect — a value-shape mismatch aliasing alone
can't fix.

Revisited: full `io_model` aliasing was chosen instead, which requires the `parent`/
`destinationId` cutover (originally tasks 18–19, scheduled last "once Field migrates") to happen
*first* — and by the time this reorder was decided, both prerequisites (`Register` migrated at
task 8, `Field` migrated at task 13) were already satisfied, so there's no actual dependency
reason left to defer them. Tasks 18–19–20 are therefore pulled forward and done next, ahead of
15–17, keeping their original numbers (the historical record stays intact per this file's own
convention above — see each task's own writeup for exactly when it was actually done). New work
this revision requires that didn't exist in the original plan — a minimal slice of
`specs/features/completed/012-io-model-user-defined-parameters/` (the `extra="allow"` prerequisite) and
full `io_model` field aliasing — is tracked in those tasks' own specs, cross-referenced from
task 14's revised writeup below once that work lands.

- [x] 1. Added `next_module_global_field_index: int = 0` to `SetCollection`
      (`core/set/__init__.py`) — the shared module/global-field counter. No behaviour change yet;
      nothing reads or writes it until task 3. Verified: `ruff format`/`ruff check` clean,
      `mypy registermap` clean (123 files), `pytest tests/ci/unit tests/ci/integration` — 868
      passed, unchanged from before this task.
- [x] 2. `Module`: added private `__structured_name: typing.Optional[StructuredName]` (imported
      from `core.io_model._names`), read-only `structured_name` property, and
      `__assign_structured_name(value)` — the assign-once method design.md left TBD, finalized
      here as a double-underscore-mangled private method (matching `013`'s confirmed
      private-method convention), raising `ConfigurationError` if `__structured_name` is already
      set. Also added `__next_register_index: int = 0` alongside it, per task 6's own text
      ("the counter added alongside `structured_name` in task 2") and design.md's Affected
      components table describing both in the same `Module` row. No caller wires either up yet
      (task 3/6's job).

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files),
      `pytest tests/ci/unit tests/ci/integration` — 868 passed, unchanged (nothing calls the new
      property/method yet).
- [x] 3. Wired `RegisterMap.add_module` (`core/_registermap.py`) to call
      `StructuredName.next_module_global_field(self.set_collection.next_module_global_field_index)`,
      assign the result to the new `Module` via `_assign_structured_name`, and store the
      returned counter back onto `self.set_collection.next_module_global_field_index`.

      **Correction to task 2's choice, discovered while wiring this up**: `Module`'s assign
      method can't actually be double-underscore-mangled `__assign_structured_name` as task 2
      left it — Python name-mangling makes it unreachable from `RegisterMap.add_module` (a
      different class), and design.md's whole point is that the *owning container* calls it.
      Renamed to single-underscore `_assign_structured_name`, matching the established
      cross-class-but-restricted-by-convention precedent already in this codebase
      (`core/bits/_bitmap.py`'s `_remove_reciprocal_map`, called `destination.bit_map.
      _remove_reciprocal_map(...)` from a different `BitMap` instance, with a docstring warning
      instead of language-enforced privacy) — not a new pattern invented here.

      Verified: `import registermap` succeeds, `ruff format`/`ruff check` clean,
      `mypy registermap` clean (123 files), `pytest tests/ci/unit tests/ci/integration` — 868
      passed (unchanged — no test exercises this path yet, that's task 4). Manually confirmed
      the wiring end to end: `RegisterMap().add_module("module1")` → `structured_name == "m0"`,
      a second module → `"m1"`, counter left at `2`; a manual second call to
      `_assign_structured_name` on the same module correctly raises `ConfigurationError`.
- [x] 4. New `tests/ci/unit/core/elements/module/test_structured_name.py` (matching
      `test_canonical_id.py`'s precedent of a dedicated file per identity concept):
      `TestModuleStructuredNameAssignedAtCreation` (`RegisterMap().add_module(...)` — first
      module gets `m0`, second gets `m1`, counter left at `2` on `set_collection`),
      `TestModuleStructuredNameUnassigned` (a bare `Module()`, not constructed via
      `add_module`, has `structured_name is None` — the property's documented default, not
      assumed automatic), `TestModuleAssignStructuredNameGuard` (assign-once succeeds,
      reassignment raises `ConfigurationError`, and — a case worth its own test since "raises"
      alone doesn't prove the original value survived — a rejected reassignment leaves the
      original `structured_name` unchanged).

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files), the 7
      new tests pass, `pytest tests/ci/unit/core/elements/module/` — 86 passed (existing suite
      unchanged, FR-9), full `pytest --cov=registermap tests/ci/unit tests/ci/integration` —
      **875 passed** (868 + 7 new), 96.75% coverage, still well above the 90% floor.
- [x] 5. `Register`: added private `__structured_name: typing.Optional[StructuredName]`
      (imported from `core.io_model`, matching the "import from `__init__.py`, not internal
      modules" convention), read-only `structured_name` property, and
      `_assign_structured_name(value)` — single-underscore from the start this time, per task
      3's correction (matches `BitMap._remove_reciprocal_map`'s cross-class-but-restricted
      precedent), raising `ConfigurationError` on a second assignment. Also added
      `__next_field_index: int = 0` alongside it (Register-scoped local-field counter, not
      consumed until task 10). Needed a new `ConfigurationError` import — `_register.py`
      previously only imported `ParseError` from `exceptions`. No caller wires either up yet
      (task 6/10's job).

      Verified: `import registermap` succeeds, `ruff format`/`ruff check` clean,
      `mypy registermap` clean (123 files), `pytest tests/ci/unit tests/ci/integration` — 875
      passed, unchanged. Manually confirmed end to end on a bare `Register`:
      `structured_name` is `None` before assignment, `_assign_structured_name(StructuredName(
      "m0.r0"))` sets it, and a second call correctly raises `ConfigurationError`.
- [x] 6. Wired `Module.addRegister` (`_module.py`) to call
      `StructuredName.next_register(self.__structured_name, self.__next_register_index)`,
      assigning the result to the new `RegisterInstance` and incrementing
      `__next_register_index`.

      **A real gap found while wiring this**: `addRegister` is callable on *any* `Module`
      instance, not just ones created via `RegisterMap.add_module` — 12 existing test files
      construct a bare `Module()` directly and call `.addRegister(...)` on it, with no
      `structured_name` of their own. `StructuredName.next_register` requires a non-`None`
      parent `StructuredName`, so calling it unconditionally would have broken all 12. Guarded
      the assignment: only assign the new register's `structured_name` if the owning module
      already has one; otherwise leave it `None`, consistent with `structured_name` being a
      progressively-populated concept (not yet a hard invariant, since backfill for legacy/
      manually-constructed modules is task 15's job, not this one's).

      **Also needed** (not in this task's original wording, but required to make it work at
      all): `Module.addRegister` only has a `RegisterInstance` in hand, not the underlying
      `Register` `structured_name` actually lives on (per design.md's "Why `Register`, not
      `RegisterInstance`") — `RegisterInstance` had no way to reach its wrapped `Register` from
      outside. Added `RegisterInstance._assign_structured_name(value)`, a small forwarder to
      `self.__register._assign_structured_name(value)`, and pulled task 7's read-only
      `structured_name` delegating property forward alongside it (trivial, and needed to verify
      this task end-to-end) — task 7 itself is now just its own verification/tests.

      Verified: `import registermap` succeeds, `ruff format`/`ruff check` clean,
      `mypy registermap` clean (123 files), `pytest tests/ci/unit tests/ci/integration` — 875
      passed, unchanged (confirms the guard didn't break any of the 12 bare-`Module()` tests).
      Manually confirmed end to end: a module created via `RegisterMap.add_module` gets
      registers `m0.r0`, `m0.r1`; a bare `Module()`'s register stays `None`, no crash.
- [x] 7. `RegisterInstance`: added `structured_name` property delegating to
      `self.__register.structured_name` (`_instance.py`, matching the existing `canonical_id`
      delegation at `:177`). No counter of its own. **Landed early**, as part of task 6's
      commit — needed to verify task 6 end-to-end, and the forwarding
      `_assign_structured_name` task 6 also needed sits right next to it.
- [x] 8. New `tests/ci/unit/core/elements/register/test_structured_name.py` (matching task 4's
      per-identity-concept-file precedent): `TestRegisterStructuredNameAssignedAtCreation`
      (shape `m<N>.r<N>` via `RegisterMap.add_module` + `Module.addRegister`, counter scoped
      per-module — two different modules each independently produce an `r0`, and
      `RegisterInstance.structured_name` delegates to its wrapped `Register`'s value),
      `TestRegisterStructuredNameUnassigned`/`TestRegisterInstanceStructuredNameUnassigned` (a
      bare `Register()`/`RegisterInstance()`, not created via `Module.addRegister`, has
      `structured_name is None`), `TestRegisterAssignStructuredNameGuard`/
      `TestRegisterInstanceAssignStructuredNameGuard` (assign-once succeeds, reassignment raises
      `ConfigurationError`, and — mirroring task 4's own extra case — a rejected reassignment
      leaves the original `structured_name` unchanged, checked on `Register` directly).

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files), the 11
      new tests pass, `pytest tests/ci/unit/core/elements/register/` unchanged aside from the
      new file, full `pytest --cov=registermap tests/ci/unit tests/ci/integration` — **886
      passed** (875 + 11 new), 96.77% coverage, still well above the 90% floor.
- [x] 9. `Field`: added private `__structured_name: typing.Optional[StructuredName]` (imported
      from `core.io_model`), read-only `structured_name` property, and
      `_assign_structured_name(value)` — single-underscore from the start (per task 3's
      correction and task 5's precedent), raising `ConfigurationError` on a second assignment.
      Docstring notes `link_to_existing_global_field`/`link_to_existing_local_field`
      (`_register.py`) reuse an existing `Field` and must NOT call it — relevant once task 10
      wires the assignment call. No caller wires it up yet (task 10's job); no counter added
      here since field indices (`__next_field_index` on `Register`, shared
      `next_module_global_field_index` on `SetCollection`) already exist from tasks 3/5.

      Verified: `import registermap` succeeds, `ruff format`/`ruff check` clean,
      `mypy registermap` clean (123 files), `pytest tests/ci/unit tests/ci/integration` — 886
      passed, unchanged. Manually confirmed end to end on a bare `Field()`: `structured_name` is
      `None` before assignment, `_assign_structured_name(StructuredName("m0.r0.f0"))` sets it,
      and a second call correctly raises `ConfigurationError` while leaving the original value
      unchanged.
- [x] 10. Wired `Register.addField`'s `create_new_field()` for both branches: local field
      (`not is_global`) calls `StructuredName.next_field(self.structured_name,
      self.__next_field_index)` using the counter from task 5, but — mirroring task 6's guard
      for bare `Module()`/`Register()` — only when `self.structured_name is not None`; global
      field (`is_global`) calls `StructuredName.next_module_global_field(...)` against the
      shared `self.__set_collection.next_module_global_field_index` counter, the same one
      `add_module` (task 3) uses, unconditionally (global fields interleave with modules
      regardless of which register created them, so there's no per-register gate to check).
      `link_to_existing_global_field`/`link_to_existing_local_field` are untouched — confirmed by
      reading the diff (only `create_new_field()` changed) and by the manual check below (linking
      to an existing global field neither reassigns its `structured_name` nor bumps the counter).

      Verified: `import registermap` succeeds, `ruff format`/`ruff check` clean,
      `mypy registermap` clean (123 files), `pytest tests/ci/unit tests/ci/integration` — 886
      passed, unchanged (no existing test asserts on `structured_name` yet, that's task 11).
      Manually confirmed end to end: local fields get `m0.r0.f0`, `m0.r1.f0` (per-register
      counters, independent across registers of the same module); a global field gets `m1`
      (drawn from the same counter as modules — `module1` took `m0`, so the global field
      interleaves in as `m1`); linking a second register to that same global field returns the
      identical `Field` object with `structured_name` still `m1` and the shared counter
      unchanged at `2`.
- [x] 11. New `tests/ci/unit/core/elements/field/test_structured_name.py` (matching tasks 4/8's
      per-identity-concept-file precedent): `TestFieldStructuredNameAssignedAtCreation` (local
      shape `m<N>.r<N>.f<N>`, per-register field-index counter scoping — two registers each
      independently produce an `f0`, global shape drawn from the shared module/global-field
      counter — `module1` takes `m0` so a global field on its register becomes `m1`, not scoped
      to the register that created it), `TestFieldLocalStructuredNameUnassignedWhenRegisterHasNone`
      (a local field on a bare `Register()` — no `structured_name` of its own — stays `None`,
      mirroring task 6/10's guard), `TestFieldLinkExistingLocalFieldPreservesStructuredName`/
      `TestFieldLinkExistingGlobalFieldPreservesStructuredName` (re-adding an existing field name
      returns the identical `Field` object with its original `structured_name` unchanged, and
      doesn't consume the relevant counter — verified by confirming the next freshly-created
      field/module still gets the index that would follow if the relink hadn't happened),
      `TestFieldStructuredNameUnassigned`/`TestFieldAssignStructuredNameGuard` (same shape as
      tasks 4/8: bare `Field()` starts `None`, assign-once succeeds, reassignment raises
      `ConfigurationError` and leaves the original value unchanged).

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files), the 13
      new tests pass, `pytest tests/ci/unit/core/elements/field/` — 87 passed (existing suite
      unchanged), full `pytest --cov=registermap tests/ci/unit tests/ci/integration` — **899
      passed** (886 + 13 new), 96.79% coverage, still well above the 90% floor.
- [x] 12. New `TestStructuredNameInterleaving` in `tests/ci/integration/test_register_map.py`
      (alongside task-3-era `TestElementLookup`, since — like that class — it exercises
      `RegisterMap` end to end rather than one element class in isolation): module, then a
      global field on a register of that module, then a second module, built entirely through
      the legacy public API (`RegisterMap.add_module`, `Module.addRegister`,
      `Register.addField(is_global=True)`), assigned `m0`/`m1`/`m2` in that order, with the
      shared counter left at `3` — mirrors `005`'s own cross-class interleaving test
      (`tests/ci/unit/core/io_model/test_registermap.py`, built via `io_model.RegisterMap.load`)
      one layer up, through the legacy classes instead.

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files),
      `pytest tests/ci/integration/test_register_map.py` — 17 passed (existing suite unchanged
      plus the 1 new test), full `pytest --cov=registermap tests/ci/unit tests/ci/integration` —
      **900 passed** (899 + 1 new), 96.79% coverage, still well above the 90% floor.
- [x] 13. Persisted the new state in legacy YAML, all optional on read (`stringParameter`/
      `integerParameter` with `optional=True`, matching every other optional legacy field):
      `RegisterMap.to_yaml_data`/`from_yaml_data` gain `nextModuleGlobalFieldIndex`;
      `Module.to_yaml_data`/`from_yaml_data` gain `structuredName`/`nextRegisterIndex`;
      `Register`'s equivalents gain `structuredName`/`nextFieldIndex`; `Field`'s equivalent
      gains `structuredName`. `structuredName` is written only when assigned (`is not None`) —
      absent for a bare/unmigrated element, matching the `description`/`summary`
      write-if-non-default precedent already in these encoders; the two counters
      (`nextRegisterIndex`, `nextFieldIndex`, `nextModuleGlobalFieldIndex`) are always plain
      `int`s so they're always written. On read, each decoded value is routed back through the
      element's existing assign-once `_assign_structured_name` (for `structuredName`) or a
      direct counter assignment (for the index fields) — no new parsing machinery, reusing the
      same `stringParameter`/`integerParameter` helpers every other legacy field already uses.

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files),
      `pytest tests/ci/unit tests/ci/integration` — **900 passed**, unchanged (no existing test
      asserts on exact YAML dict shape, confirmed by grep before adding the new keys), 96.82%
      coverage. Manually confirmed end to end: built a map with two modules, a local field, and
      a global field through the legacy public API; `to_yaml_data()` → `from_yaml_data()`
      round-trips every `structured_name` (`m0`, `m0.r0`, `m0.r0.f0`, `m1` for the global field,
      `m2`, `m2.r0`) and every counter (`Module.__next_register_index`,
      `Register.__next_field_index`, `SetCollection.next_module_global_field_index`) exactly.
      Also confirmed a hand-built pre-`006`-shaped YAML dict (no `structuredName`/counter keys
      at all) still loads via `Module.from_yaml_data(..., optional=True)` with
      `structured_name is None` and counters left at their `0` default — no crash, absence
      handled as "not yet migrated," not an error.
- [x] 14. Resolved design.md's open "backfill wiring mechanics" question with a concrete
      prototype: built a legacy `RegisterMap` through the public API, saved it via
      `to_yaml_data()`, and fed the result straight to
      `core.io_model.registermap.RegisterMap.load()`. It raised a pydantic `ValidationError`
      (`bit_fields`/`bit_map` required, not present) — the real on-disk legacy shape
      (`bitFields`, `resetValue`, `structuredName`, `nextRegisterIndex`, `nextFieldIndex`,
      `bitmap`/`destinationId`) and `io_model`'s pydantic field names (`bit_fields`,
      `reset_value`, `structured_name`, `next_register_index`, `next_field_index`, `bit_map`)
      are different formats with no aliasing between them (confirmed by reading
      `io_model/module.py`/`register.py`/`field.py` — none of these three declare
      `pydantic.Field(alias=...)`, unlike `io_model.ConstraintCollection`'s deliberate
      legacy-alias technique). `005`'s own "legacy_data" test fixtures turned out to already be
      in `io_model`'s snake_case shape, not real legacy YAML — a naming coincidence that made
      this mismatch easy to miss without running the prototype.

      **Decision: each legacy class backfills independently**, in its own `from_yaml_data`
      (task 13's existing per-class `structuredName`/counter parsing), calling the same
      `StructuredName.next_*` staticmethods creation-time assignment already uses (tasks 3/6/10)
      when `structuredName` turns out absent from the decoded data — not routed through
      `io_model.RegisterMap.load`, which would require a translation layer between the two
      formats that doesn't exist and is out of proportion for what task 15 needs. Recorded in
      design.md's "Domain model changes" (backfill paragraph, now corrected) and "Open
      questions / risks" (backfill bullet, now marked RESOLVED with the prototype's findings)
      sections.

      Verified: `pytest tests/ci/unit tests/ci/integration` — 900 passed, unchanged (no
      production code touched by this task, design/tasks docs only).
- [x] 15. Implemented the chosen backfill path (task 14's decision: each legacy class backfills
      independently) so a pre-`006` YAML file (no `structuredName`/counter keys at all) loads
      successfully and every module/register/field receives a freshly assigned, non-colliding
      `structured_name`, with every counter left in a state consistent with what it just
      backfilled.

      `Module.__decode_module`'s `acquire_structured_name`: when `structuredName` is absent from
      the decoded data, mints one via `StructuredName.next_module_global_field` against
      `self.__set_collection.next_module_global_field_index`, the same shared counter
      `RegisterMap.add_module` (task 3) uses — identical to that call site, just conditioned on
      absence instead of unconditional. Reordered `__decode_module` to run `acquire_structured_name`
      (and `acquire_next_register_index`) *before* `acquire_registers`, so a module's own
      `structured_name` is backfilled (or loaded) before any of its registers are decoded and need
      to consume it.

      Added `Module._next_register_structured_name()` — mints and returns the module's next
      register-scoped `structured_name` via `StructuredName.next_register`, consuming
      `__next_register_index` in the process, or returns `None` if the module itself has no
      `structured_name` (mirrors tasks 6/10's existing guard for bare/unmigrated parents).
      Single-underscore, not double, per task 3's cross-class-but-restricted precedent — needed
      because `Register` (a different class) must call it during its own backfill and has no
      access to `Module`'s private counter otherwise.

      `Register.__decode_register`'s `acquire_structured_name`: when `structuredName` is absent
      *and* the register has a parent module, backfills by calling the parent's
      `_next_register_structured_name()` via `getattr(..., default=None)` rather than direct
      attribute access, so it safely no-ops against lightweight `MockModule`/bare `Module()`
      parents used by existing register-level unit tests that don't implement this concept.

      Added `Register.backfill_field_structured_names()`, called after `acquire_fields` but
      before `acquire_bit_map` (bit map destination matching, task 19, prefers `structured_name`
      over `canonical_id`, so fields must be backfilled first): for each field still missing a
      `structured_name`, mints a local one via `StructuredName.next_field` against the register's
      own `__next_field_index` (only when the register itself has a `structured_name` — same
      guard shape as task 10's creation-time path), or a global one via
      `StructuredName.next_module_global_field` against the shared
      `next_module_global_field_index` counter, unconditionally (matching task 10's
      creation-time asymmetry between local and global fields).

      New `TestStructuredNameBackfillOnLoad` in `tests/ci/integration/test_yaml_io.py`: builds a
      map through the real public API (module, register, local field, global field), encodes it,
      then strips every `structuredName`/`nextRegisterIndex`/`nextFieldIndex`/
      `nextModuleGlobalFieldIndex` key from the nested dict (`strip_structured_name_keys`,
      asserted empty of those keys via `assert_no_structured_name_keys` — a genuine pre-`006`
      fixture, not hand-written YAML text but equivalent in shape) to simulate a real legacy file
      with none of `006`'s new keys anywhere. Reloading assigns `m0`/`m0.r0`/`m0.r0.f0` (local)/
      `m1` (global, drawn from the shared counter) exactly as fresh creation would. Confirms
      counters were left consistent, not just individually correct-looking, by adding a further
      module/register/local field/global field after the backfilled reload and checking each gets
      the next unclaimed index (`m2`, `m0.r1`, `m0.r1.f0`, `m3`) with no collisions.

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files), full
      `pytest --cov=registermap tests/ci/unit tests/ci/integration` — **910 passed** (909 + 1
      new; the 909 baseline reflects 2 commits landed after task 20a — `e9abade`/`774c213` — that
      aren't part of this spec's own task list), 96.87% coverage, still well above the 90% floor.
- [x] 16. Backward-compatibility test: hand-written pre-`006` YAML fixture loads via
      `registermap.load` successfully; every element gets a valid `structured_name`; save →
      reload → add a new module/register/field afterward and confirm its index doesn't collide
      with anything backfilled (mirrors `005`'s own equivalent test, one layer up).

      New `TestStructuredNameBackwardCompatibleFixture` in `tests/ci/integration/test_yaml_io.py`,
      distinct from task 15's `TestStructuredNameBackfillOnLoad` (which strips keys from a
      programmatically-generated dict): `_PRE_006_YAML_FIXTURE` is genuine hand-authored YAML
      *text* — one module/register/local field/global field, `parent`/`destinationId` still
      holding `canonical_id` values (`myModule.myRegister`, `myModule.myRegister.myLocalField`,
      `myGlobalField` — the pre-`018`/`019` shape, not just pre-`006`) and none of the
      `structuredName`/counter keys anywhere — written to a real file via `tmp_path` and loaded
      through the actual `registermap.load(file_name)` entry point (`core/_registermap.py:278`),
      not `RegisterMap.from_yaml_data` on an in-memory dict. Confirmed each key in the fixture
      against a real `to_yaml_data()` dump before hand-writing it (see verification below) rather
      than guessing the on-disk shape, since two keys turned out to already differ from
      `docs/getting-started-using-yaml.rst`'s stale documented example — `memory_space` (not
      `memorySpace`) as the outer wrapping key (`core/memory/_configuration.py`'s own
      `__key_name`, changed independently of this spec) is now what `RegisterMap.from_yaml_data`
      actually expects, and inner fields (`addressBits`, etc.) keep their camelCase aliases per
      `e9abade`; neither is `006`'s to fix, so the fixture matches current behaviour rather than
      the doc.

      Confirms load → backfill (`m0`/`m0.r0`/`m0.r0.f0`/`m1`, same shapes as task 15), then a
      real save-to-file → reload-from-file → add further module/register/local field/global
      field, confirming each gets the next unclaimed index (`m2`, `m0.r1`, `m0.r1.f0`, `m3`) with
      no collisions — proving counters survive an actual file round trip, not just the in-memory
      backfill task 15 already covers.

      **Aside, not part of this task**: while deriving the fixture, found
      `data/registermap_1.0.0.yml` (committed separately, `774c213`) does not currently load —
      its top-level key is `registerMap` (camelCase) but `RegisterMap.__key_name` is
      `"registermap"` (all-lowercase), and it uses the stale `memorySpace` key. Pre-existing,
      unrelated to `006`'s scope; flagged to the user rather than fixed here.

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files),
      `pytest tests/ci/integration/test_yaml_io.py` — 7 passed (5 existing + 2 from tasks 15/16),
      full `pytest --cov=registermap tests/ci/unit tests/ci/integration` — **911 passed** (910 +
      1 new), 96.87% coverage, still well above the 90% floor.
- [x] 16a. **Bug fix, not in the original plan.** GitLab CI's `c-exporter-tests`/
      `cpp-exporter-tests` stages were failing: `export-map` against
      `tests/ci/export/yaml/defineSimpleRegisterMap.py`'s fixture raised a bare `AssertionError`
      in `Register.__decode_register`'s `acquire_bit_map` (`assert len(found_objects) == 1`), not
      even a `ParseError`. Root cause: that fixture names modules `m1`/`m2`/`m3` — the exact
      token shape `StructuredName.next_module_global_field` assigns by counter — so field `f1`'s
      user-derived `canonical_id` (`"m1.r1.f1"`) coincidentally collided with field `f5`'s
      counter-derived `structured_name` (also `"m1.r1.f1"`, module `m2` → `m1`, its second
      register → `.r1`, that register's second field → `.f1`). Task 19's matching predicate
      checked, per candidate field, `(canonical_id == destination_id) or (structured_name ==
      destination_id)` across every field in `field_set` — so *two different fields* matched
      `"m1.r1.f1"` (one via each identifier type), and `len(found_objects) == 1` failed.
      Reproduced directly (not just via the CI log) by running the actual reload with this exact
      module/register/field shape before touching any code.

      **Fix** (`Register.__decode_register`'s `acquire_bit_map`,
      `registermap/core/elements/register/_register.py`): check `structured_name` matches first
      across the whole `field_set`; only fall back to `canonical_id` matches when nothing matched
      by `structured_name`. Not a per-field OR (task 19's bug) — a set-wide precedence order.
      Sound because `structured_name` values are guaranteed globally unique by construction
      (`005` FR-8), so at most one field can ever match that way, and that match is authoritative
      whenever it exists; `canonical_id` is consulted only for data encoded before its
      destination had a `structured_name` at all (genuine pre-cutover legacy data, task 16's own
      fixture), and only reached once the `structured_name` search comes up empty. Confirmed this
      doesn't regress task 16's fixture (its `destinationId`s are canonical-id-shaped and match no
      field's `structured_name`, so they still fall through to the `canonical_id` branch
      correctly) or task 15's backfill test.

      New `TestBitMapDestinationMatchDoesNotCrossFieldIdentifierTypes` in
      `tests/ci/integration/test_yaml_io.py`: reproduces the exact `m1`/`m2`/`m3`-named
      module/register/field shape from `defineSimpleRegisterMap.py` (asserting up front that
      `field1.canonical_id == str(field5.structured_name)`, so the test provably exercises the
      collision rather than passing for an unrelated reason if the counter/canonical_id format
      ever changes), confirmed RED against the pre-fix code (same `AssertionError`) before
      applying the fix.

      Verified beyond the unit/integration suite: ran the real repro end to end —
      `python3 tests/ci/export/yaml/defineSimpleRegisterMap.py tests/ci/export/yaml/` followed by
      reloading `test-export.yml`, previously raising, now succeeds — and both
      `make -C tests/ci/export/c all`/`make -C tests/ci/export/cpp all`'s `export-map` step (the
      step that was actually broken) now completes without error and generates headers; the
      subsequent `g++`/`clang` compile step hits unrelated pre-existing local macOS/clang
      toolchain issues (anonymous-bitfield-qualifier strictness, `catch.hpp`'s x86 `int $3`
      breakpoint trap on arm64) not present under CI's Linux/gcc toolchain, confirmed unrelated
      to this change and not fixed here. `ruff format`/`ruff check` clean, `mypy registermap`
      clean (123 files), full `pytest --cov=registermap tests/ci/unit tests/ci/integration` —
      **912 passed** (911 + 1 new), 96.87% coverage, still well above the 90% floor.
- [x] 17. Integration test: build a register map entirely through the legacy public API
      (`RegisterMap.add_module`, `Module.addRegister`, `Register.addField`/`addField(is_global=True)`),
      save, reload, add further elements, confirm no `structured_name` collisions anywhere in the
      map (round-trip of `005` FR-8's guarantee, exercised through the legacy layer end to end).

      New `TestStructuredNameNoCollisionsRoundTrip` in `tests/ci/integration/test_yaml_io.py`,
      distinct from tasks 15/16 (which each check a handful of specific expected
      `structured_name` values) and from task 12's `TestStructuredNameInterleaving`
      (`tests/ci/integration/test_register_map.py`, in-memory creation order only, no save/
      reload): builds a map with 2 modules, 3 registers (2/1 split), and 5 fields (3 local/2
      global) entirely through the legacy public API — every element already has a
      `structured_name` from creation, no backfill path involved, exercising the *normal*
      persisted round trip instead. `to_yaml_data()` → `from_yaml_data()`, then adds a third
      module (with its own register and local/global fields) and a second register (with a
      local field) onto the *reloaded* `module1` — exercising a reloaded module's own resumed
      `next_register_index`, not just a fresh module's counter starting at `0`.

      New module-level `_all_structured_names(register_map)` helper collects every
      module/register/field `structured_name` via `set_collection`'s three sets (covers the
      whole map without walking `modules`/`registers`/`fields` nesting by hand). Confirms: no
      duplicates before the round trip (`len(names) == len(set(names))`, a sanity check on the
      fixture itself); no duplicates after reload + extension (the actual guarantee under test);
      no `None` entries (every element actually got a `structured_name`, not just "no
      collisions" among however many happened to be assigned); and the post-round-trip count is
      exactly 6 more than pre-round-trip (1 module + 1 register + 2 fields from the new module,
      plus 1 register + 1 field added onto the reloaded module) — confirming the round trip
      neither lost elements nor silently skipped assigning any of the new ones a
      `structured_name`.

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files),
      `pytest tests/ci/integration/test_yaml_io.py` — 9 passed (8 existing + 1 new), full
      `pytest --cov=registermap tests/ci/unit tests/ci/integration` — **913 passed** (912 + 1
      new), 96.87% coverage, still well above the 90% floor.
- [x] 18. **Pulled forward** (see Reordering note above — was originally scheduled after 15–17).
      Cut over `Field.to_yaml_data`'s `parameter("parent", self.__parent_register.canonical_id)`
      to use the parent register's `structured_name` (FR-7, part 1), with a fallback to
      `canonical_id` when the parent has no `structured_name` yet (a bare `Register()` used
      throughout the existing test suite, or not-yet-backfilled legacy data) — matching this
      spec's established "progressively populated, guarded" precedent (tasks 6/10/13) rather
      than making every parent required to already have one. `__decode_field`'s `record_parent`
      updated symmetrically: accepts either the parent's `structured_name` or its `canonical_id`
      (whichever the YAML was actually encoded with), so both old and new data load correctly.

      Also tightened `tests/ci/unit/core/elements/field/test_yaml_io.py`'s existing
      `generate_register` mock helpers (`TestLoadSaveLocalField`/
      `TestLoadSaveUserDefinedParameters`) to explicitly mock `structured_name` (defaulting to
      `None`) instead of leaving it as an unconfigured `autospec` attribute — the tests were
      passing before this task only because two calls to the same mock's auto-generated
      `structured_name` child-mock happened to produce matching (if meaningless) reprs, which is
      fragile, not because they exercised the intended `None`-fallback path deliberately. Added
      new `TestLoadSaveLocalFieldParentStructuredName` covering the new behaviour directly:
      encode uses `structured_name` when the parent has one, round-trips through decode
      correctly, and a mismatched `structured_name` between two different mocked parents still
      raises `ParseError`.

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files),
      `pytest tests/ci/unit/core/elements/field/test_yaml_io.py` — 12 passed (9 existing + 3
      new), full `pytest --cov=registermap tests/ci/unit tests/ci/integration` — **903 passed**
      (900 + 3 new), 96.83% coverage. Manually confirmed end to end through the real public API:
      a local field on a `RegisterMap.add_module`-created register encodes `"parent": "m0.r0"`
      (structured_name); a local field on a bare `Register()` (no structured_name) still encodes
      `"parent": "bareRegister"` (canonical_id fallback) — no crash, no behaviour change for the
      not-yet-migrated case.
- [x] 19. **Pulled forward** (see Reordering note above). Added `structured_name` to
      `MapElement`'s protocol (`core/bits/_bitmap.py`, imports `StructuredName` from
      `..io_model` — no circularity, confirmed by checking `io_model/_names.py`'s own imports).
      Cut over `BitMap.to_yaml_data`'s `"destinationId": destination_data["destination"]
      .canonical_id` to use the destination's `structured_name`, with a fallback to
      `canonical_id` when the destination has none yet — same guarded-fallback shape as task
      18's `field.parent` cutover, for the same reason (a bare `Register()`/`Field()` in
      existing tests, or not-yet-backfilled data, shouldn't crash). `Register.__decode_register`
      's `acquire_bit_map` updated symmetrically: the `destinationId` lookup against
      `self.__set_collection.field_set` now matches on either `canonical_id` or
      `structured_name`, whichever the YAML was actually encoded with.

      Added `TestEncodeYamlBitMapDestinationStructuredName` to
      `tests/ci/unit/core/bits/bitmap/test_bitmap_yaml_encode.py` covering the new
      structured_name-present encode path directly; also had to add an explicit
      `structured_name` mock (returning `None`) to the existing
      `TestEncodeYamlBitMapIntervals.construct_mock_destination` helper — its `mock_destination`
      is a `create_autospec(Field)` object, and once `MapElement.structured_name` existed, the
      unconfigured mock attribute started returning a non-`None` `MagicMock` instead of `None`,
      which broke the existing test's `destinationId == canonical_id` assertion (an
      `autospec`-shape gap the new protocol member exposed, not a design regression).

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files),
      `pytest tests/ci/unit/core/bits/bitmap/` — 26 passed (25 existing + 1 new), full
      `pytest --cov=registermap tests/ci/unit tests/ci/integration` — **904 passed** (903 + 1
      new), 96.81% coverage. Manually confirmed end to end through the real public API in both
      directions: a register built via `RegisterMap.add_module`/`addRegister`/`addField`
      encodes `"destinationId": "m0.r0.f0"` (structured_name) and decodes back correctly
      (`Register.from_yaml_data` resolves the field via the new `structured_name` match branch);
      a bare `Register()` (no structured_name) still encodes `"destinationId":
      "bareRegister.local1"` (canonical_id fallback) and decodes correctly via the
      `canonical_id` match branch — no crash, no behaviour change for the not-yet-migrated case.
- [x] 20. **Pulled forward** (see Reordering note above). New
      `TestStructuredNameCutoverTokens` in `tests/ci/integration/test_yaml_io.py`: builds a
      register map through the real public API (`RegisterMap.add_module`, `Module.addRegister`,
      `Register.addField`, both local and global), saves, and asserts directly against the raw
      YAML dict that `field.parent` (`"m0.r0"`) and both bitmap `destinationId` values
      (`"m0.r0.f0"` for the local field, `"m1"` for the global field — drawn from the shared
      counter, not register-scoped) are `structured_name` tokens, explicitly asserting the old
      name-based values (`"myModule.myRegister"`, `"myModule.myRegister.myLocalField"`,
      `"myGlobalField"`) are *not* present. Reloads via `RegisterMap.from_yaml_data` and confirms
      both fields resolve as the reloaded register's `bit_map.destinations`, and the local
      field's `parent` resolves to that same register (compared via `structured_name` equality,
      not object identity, since `Field.parent` holds the underlying `Register`, not the
      `RegisterInstance` wrapper the module's `["registers"]` lookup returns).

      This task is a pure test addition with no paired production change (tasks 18–19 already
      implemented the behaviour it confirms), so it's test-first by construction — no
      implement-then-verify ordering concern applies here.

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files),
      `pytest tests/ci/integration/test_yaml_io.py` — 5 passed (4 existing + 1 new), full
      `pytest --cov=registermap tests/ci/unit tests/ci/integration` — **905 passed** (904 + 1
      new), 96.81% coverage.
- [x] 20a. **New task, per the Reordering note.** Minimal slice of
      `specs/features/completed/012-io-model-user-defined-parameters/` — the `extra="allow"` prerequisite
      full `io_model` aliasing needs before it's safe (task 14's revision would otherwise risk
      silently dropping every register map's user-defined parameters, per that spec's Problem
      statement). Full record — including the test-first tests — lives in `012`'s own
      `design.md`/`tasks.md`; summary: `pydantic.ConfigDict(extra="allow")` added to
      `ModuleData`/`RegisterData`/`FieldData`, verified by a round-trip test per class
      (`tests/ci/unit/core/io_model/test_module.py`/`test_register.py`/`test_field.py`, each a
      new `Test*DataUserDefinedParameters` class), written test-first this time (confirmed
      `KeyError` before the `model_config` change).

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files), full
      `pytest --cov=registermap tests/ci/unit tests/ci/integration` — **908 passed** (905 + 3
      new), 96.81% coverage.
- [x] 21. Exporter regression test (design.md "Export impact"): render a small register map
      through `export/c` and `export/cpp`, assert no `m\d+(\.r\d+)?(\.f\d+)?`-shaped token
      appears anywhere in the generated source — the guardrail `005` task 14 described but
      couldn't add yet, now meaningful since `Module` (and by the time this task runs, `Register`/
      `Field`) have a reachable `structured_name`.

      New `TestExportedSourceHasNoStructuredNameTokens` in `tests/ci/integration/test_exporter.py`:
      builds a small map (2 modules, 2 registers, 3 fields — 2 local, 1 global) entirely through
      the legacy public API, deliberately using names like `firstModule`/`firstRegister` rather
      than `defineSimpleRegisterMap.py`'s `m1`/`m2`/`m3` (the exact naming choice that triggered
      the unrelated task-16a bitmap-matching bug) — those would make the guard's own regex match
      a real user-chosen name, a false positive unrelated to whether `structured_name` actually
      leaked into the output. Renders through both `registermap.export.c.registerMap.Output` and
      `registermap.export.cpp.registerMap.Output` directly (not through the CLI/YAML round trip
      — task 21 is about the export pipeline specifically) into a real `tmp_path` directory, then
      walks every generated file and asserts none contain a `re.compile(r"\bm\d+(\.r\d+)?
      (\.f\d+)?\b")` match.

      Re-confirmed `005` task 14's own finding still holds unchanged by this spec: `grep -rn
      "structured_name" registermap/export/` returns zero hits — `export/base/*` view classes
      still only ever read `self._element["name"]`. Given that, this guard would pass
      unconditionally without exercising anything live — so, per this project's test-first
      convention, sabotaged it before trusting it: temporarily changed
      `export/base/module.py::ModuleBase.name` to return `str(self._element.structured_name)`
      instead of `self._element["name"]`, reran just this test class, confirmed it fails with
      `AssertionError: structured_name-shaped token 'm0' found in generated source ...
      registermap.hpp` (and the C generator's equivalent file), then reverted the sabotage and
      confirmed the suite is green again — proving the guard would actually catch a real leak,
      not just pass by construction.

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files),
      `pytest tests/ci/integration/test_exporter.py` — 5 passed (3 existing + 2 new), full
      `pytest --cov=registermap tests/ci/unit tests/ci/integration` — **915 passed** (913 + 2
      new), 97.21% coverage, still well above the 90% floor.
- [x] 22. Update `docs/canonical-names.rst`'s "structured_name doesn't currently appear in [the
      legacy] format" caveat (added in `005` task 15), since after this spec it does.

      Replaced the stale "doesn't yet appear in the YAML format ... that format still uses
      name-derived values" wording with the current behaviour: `structuredName` now appears once
      an element has a `structured_name`, alongside the three counter keys
      (`nextRegisterIndex`/`nextFieldIndex`/`nextModuleGlobalFieldIndex`), and `parent`/
      `destinationId` are populated from `structured_name` rather than a name-derived value once
      their target has one (tasks 18-19). Also broadened the opening sentence — it previously
      attributed `structured_name` only to "the register map's newer data model
      (`registermap.core.io_model`)"; since this spec, the legacy element classes constructed via
      `RegisterMap`/`Module`/`Register`/`Field` carry one directly too, so the sentence no longer
      singles out `io_model`. Kept (and extended) the existing "treat it as an opaque, permanent
      identifier, don't hand-edit it" guidance, and added a closing note on backward
      compatibility: loading a pre-`structured_name` file still works, backfilling one onto every
      element that's missing it (tasks 15-16).

      Docs-only change, no code/tests — matches `005` task 15's own precedent ("Docs-only
      change, no code/tests, so the pre-commit gate wasn't re-run for this task"). Confirmed no
      other file changed: `git diff --stat` shows only `docs/canonical-names.rst`.
- [x] 23. Full local gate: `ruff format --check`, `ruff check`, `mypy registermap`,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit tests/ci/integration`
      green, 90% coverage floor maintained (`pyproject.toml` `[tool.coverage.report] fail_under`).

      All four green: `ruff format --check registermap tests` — 286 files already formatted;
      `ruff check registermap tests` — all checks passed; `mypy registermap` — no issues found in
      123 source files; `pytest --cov=registermap --cov-report=term-missing tests/ci/unit
      tests/ci/integration` — **915 passed**, 97.21% coverage, above the 90% floor. This is the
      spec's final task — every other item in this file (1-22) is now checked off.
