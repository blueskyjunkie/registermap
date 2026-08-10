# Tasks: Legacy Layer `structured_name` Wiring

Implements: `design.md` in this directory

Break the design into small, independently testable steps, roughly in implementation order.
Each task should be small enough to review on its own. Check items off as they're completed;
leave the checklist in the spec as the historical record of how the feature was actually
built (update it if the plan changes mid-implementation rather than deleting history).

Order follows `design.md`'s confirmed migration order (`Module` → `Register` → `Field`): each
class's in-memory assignment logic lands with its own tests before YAML persistence is wired
for all three together, since `RegisterMap.from_yaml_data`/backfill is inherently cross-cutting.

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
- [ ] 14. Resolve design.md's open "backfill wiring mechanics" question with a concrete
      prototype: does legacy `RegisterMap.from_yaml_data` route the whole `yaml_data` dict
      through `core.io_model.RegisterMap.load` once up front (reusing `005` task 12's backfill
      walk as-is) and have each class's own `from_yaml_data` read the already-backfilled values
      back out, or does each class backfill independently? Record the decision and rationale in
      design.md before implementing task 15.
- [ ] 15. Implement the chosen backfill path so a pre-`006` YAML file (no `structuredName`/
      counter keys at all) loads successfully and every module/register/field receives a freshly
      assigned, non-colliding `structured_name`, with every counter left in a state consistent
      with what it just backfilled.
- [ ] 16. Backward-compatibility test: hand-written pre-`006` YAML fixture loads via
      `registermap.load` successfully; every element gets a valid `structured_name`; save →
      reload → add a new module/register/field afterward and confirm its index doesn't collide
      with anything backfilled (mirrors `005`'s own equivalent test, one layer up).
- [ ] 17. Integration test: build a register map entirely through the legacy public API
      (`RegisterMap.add_module`, `Module.addRegister`, `Register.addField`/`addField(is_global=True)`),
      save, reload, add further elements, confirm no `structured_name` collisions anywhere in the
      map (round-trip of `005` FR-8's guarantee, exercised through the legacy layer end to end).
- [ ] 18. Cut over `Field.to_yaml_data`'s `parameter("parent", self.__parent_register.canonical_id)`
      (`_field.py:365-369`) to use the parent register's `structured_name` instead (FR-7, part 1) —
      safe once tasks 5–8 (Register migration) are in place.
- [ ] 19. Cut over `BitMap.to_yaml_data`'s `"destinationId": destination_data["destination"].canonical_id`
      (`core/bits/_bitmap.py`) to use the destination's `structured_name` (FR-7, part 2) — per
      design.md's cutover-timing note, do this last, once whichever element type a given bitmap
      can reference (including `Field`, tasks 9–12) has migrated.
- [ ] 20. Integration test: a saved register map's `field.parent` and bitmap `destinationId`
      values are `structured_name` tokens (not names), and loading that file back resolves
      references correctly (confirms tasks 18–19 didn't break bit-map/field-parent resolution).
- [ ] 21. Exporter regression test (design.md "Export impact"): render a small register map
      through `export/c` and `export/cpp`, assert no `m\d+(\.r\d+)?(\.f\d+)?`-shaped token
      appears anywhere in the generated source — the guardrail `005` task 14 described but
      couldn't add yet, now meaningful since `Module` (and by the time this task runs, `Register`/
      `Field`) have a reachable `structured_name`.
- [ ] 22. Update `docs/canonical-names.rst`'s "structured_name doesn't currently appear in [the
      legacy] format" caveat (added in `005` task 15), since after this spec it does.
- [ ] 23. Full local gate: `ruff format --check`, `ruff check`, `mypy registermap`,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit tests/ci/integration`
      green, 90% coverage floor maintained (`pyproject.toml` `[tool.coverage.report] fail_under`).
