# Tasks: Structured Name vs. Canonical Id

Implements: `design.md` in this directory

- [x] 1. Tighten `StructuredName`'s component patterns from the generic free-text
      `NAME_PATTERN` to strict `m\d+`/`r\d+`/`f\d+` (`core/io_model/_names.py`), and switch
      parsing from `re.match` to `re.fullmatch` so trailing invalid content after a valid
      prefix is rejected instead of silently accepted. Unit tests updated in
      `tests/ci/unit/core/io_model/test_names.py` accordingly, including a regression test for
      the trailing-content case. This is foundational for tasks 4–7 below.
- [x] 2. Add `StructuredName.from_indices(module_global_field, register=None, field=None)`
      (`core/io_model/_names.py`) — constructs by formatting then delegating to `cls(value)`,
      so it can never produce a value `__init__` wouldn't accept; rejects `field` given
      without `register`. Unit tests per case (module-only, register, local field, the
      field-without-register error) in `tests/ci/unit/core/io_model/test_names.py`.
- [x] 3. Add three stateless staticmethods to `StructuredName`
      (`core/io_model/_names.py`) — `next_module_global_field(next_index)`,
      `next_register(module_global_field, next_index)`, `next_field(register, next_index)` —
      each taking the caller's current persisted counter value and returning
      `(new_structured_name, incremented_counter)`. Built on `from_indices`/string composition
      off the parent's `__str__`, not by re-parsing digits back out of a formatted name. Unit
      tests per staticmethod (including a non-zero-start case, not just bumping from 0) in
      `tests/ci/unit/core/io_model/test_names.py`. This is what tasks 4–7 use instead of
      hand-formatting `structured_name` strings or bumping counters inline.
- [x] 4. Add `next_module_global_field_index: int = 0` to `core/io_model/registermap.py`'s
      `RegisterMap`. Unit test: a fresh `RegisterMap` starts at 0
      (`tests/ci/unit/core/io_model/test_registermap.py`).
- [x] 5. Add required `structured_name: StructuredName` to `ModuleData`
      (`core/io_model/module.py`), plus a `ModuleData.create(next_module_global_field_index,
      **kwargs) -> (ModuleData, int)` classmethod wrapping
      `StructuredName.next_module_global_field` — the caller passes the `RegisterMap`'s
      current counter and gets back the new module *and* the incremented value to store back
      (FR-1). Unit tests: first module gets `m0`, second gets `m1`
      (`tests/ci/unit/core/io_model/test_module.py::TestModuleDataCreate`). Making
      `structured_name` required (not defaulted) meant updating every existing `ModuleData`
      construction site in `test_module.py`/`test_registermap.py` to supply one.

      Two things discovered and fixed along the way, not scoped to this task originally but
      directly caused by it:
      - Pydantic's `StructuredName` schema validates from a `str` first, so any field
        construction must pass `structured_name=str(structured_name)`, not the `StructuredName`
        object itself — passing the object raises a pydantic `string_type` validation error.
      - `StructuredName` had no `__eq__`/`__hash__`, so two instances with identical content
        weren't `==` (default identity comparison) — this broke `ModuleEncapsulation`'s
        model-equality round-trip test the moment it gained a `StructuredName`-typed field.
        Added `__eq__`/`__hash__` based on `str(self)` to `_names.py`, with its own unit tests.
        (`FieldData.parent`/`BitMapData.destination_id` were typed `StructuredName` before this
        change too but nothing previously compared them for equality, so this gap was latent
        until now.)
      - `ta.dump_python(...)` without `mode="json"` returns the raw `StructuredName` object
        rather than its string form (matching `test_names.py`'s own `test_pydantic_serialize`,
        which already used `mode="json"` for this reason) — `test_round_trip` needed the same.
- [x] 6. Added required `structured_name: StructuredName` to `FieldData`
      (`core/io_model/field.py`) — introduced now since both the global-field path here and
      the local-field path (task 8) need it, not deferred to task 8 alone. Added
      `FieldData.create_global(next_module_global_field_index, **kwargs) -> (FieldData, int)`,
      which wraps `StructuredName.next_module_global_field` (FR-2) and hard-codes `parent=None`
      internally (not accepted via kwargs, so a caller can't accidentally give a global field a
      parent). Unit tests: first global field gets `m0`
      (`tests/ci/unit/core/io_model/test_field.py::TestFieldDataCreateGlobal`), and
      `test_shares_counter_with_modules` — module, global field, module in sequence get `m0`,
      `m1`, `m2`, proving the counter is genuinely shared across both classes, not just
      independently zero-based in each.

      **Behavior change, flagged rather than silently made**: `field_parent`'s validator had
      `assert v is not None`, with an existing test (`test_parent_rejects_none`) deliberately
      locking in "parent is always required." That directly contradicted
      `docs/getting-started-using-yaml.rst` ("*a global field must not define a parent
      property*") and FR-2 — global fields structurally cannot satisfy a parent-required rule.
      Changed the validator to allow `None` (still enforcing the local-field shape when a
      parent *is* given), and replaced `test_parent_rejects_none` with
      `test_parent_none_is_valid_for_global_field`, which asserts the now-correct behavior
      instead of the old one. Flagged to the user before making this change since it inverted
      a deliberately-tested assertion, not an incidental gap.
- [x] 7. Added `next_register_index: int = 0` to `ModuleData`, with its own default-value
      unit test (mirroring how `RegisterMap.next_module_global_field_index` was tested in
      task 4). Added required `structured_name: StructuredName` to `RegisterData`
      (`core/io_model/register.py`) and `RegisterData.create(module_global_field,
      next_register_index, **kwargs) -> (RegisterData, int)`, wrapping
      `StructuredName.next_register` against the parent module's counter (FR-3). Unit tests:
      first register in a module gets `m2.r0`, and registers in two different modules can both
      be `r0` without collision, disambiguated by module prefix
      (`tests/ci/unit/core/io_model/test_register.py::TestRegisterDataCreate`) — the literal
      task 7 acceptance criterion.

      Also added `next_field_index: int = 0` to `RegisterData` (nominally task 8's field) with
      its own default-value test, since it was cheap to add alongside `structured_name` while
      already touching this file — consistent with how `ModuleData.next_register_index` landed
      alongside its `structured_name` in task 5, not left untested/speculative.

      Making `structured_name` required on `RegisterData` meant updating every existing
      construction site: `test_register.py` (5 sites), `test_bitmap.py`
      (`TestRegisterDataBitMap`), and `test_module.py`'s nested register fixture.
- [x] 8. (`next_field_index` on `RegisterData` was already added in task 7.) Added
      `FieldData.create_local(register, next_field_index, **kwargs) -> (FieldData, int)`
      (`core/io_model/field.py`), wrapping `StructuredName.next_field` against the parent
      register's counter (FR-4). Like `create_global` hard-codes `parent=None`, `create_local`
      hard-codes `parent=str(register)` internally (not accepted via kwargs) — since the
      register argument is already needed for `next_field`, this substantially satisfies task
      10's FR-7 wiring for this creation path as a direct consequence, not a separate step;
      task 10 remains only in case some other creation path needs the same treatment. Unit
      tests: first local field gets `m0.r0.f0` (FR-4's literal acceptance criterion), `parent`
      is set to the register's `structured_name`, and fields in two different registers can
      both be `f0` without collision
      (`tests/ci/unit/core/io_model/test_field.py::TestFieldDataCreateLocal`).
- [x] 9. No production code needed — retirement-on-delete already holds *by construction* of
      tasks 3–8's design: the counters (`RegisterMap.next_module_global_field_index`,
      `ModuleData.next_register_index`, `RegisterData.next_field_index`) are plain persisted
      ints the caller threads explicitly through `create`/`create_local`/`create_global`;
      nothing derives them from `modules`/`registers`/`bit_fields` list contents, so removing
      an element from those lists cannot roll a counter backward — there's no code path
      connecting deletion to the counter at all. `core/io_model` has no delete operation of its
      own yet either, so "delete" here means "stop referencing," matching what task 9's test
      actually needs to prove.

      Added the specific regression test identified in `design.md`'s "Why counter state must
      be persisted explicitly" — delete the highest-indexed element in a scope, create a new
      one, assert its index is strictly greater than the deleted one — for all four cases:
      module (`test_module.py::TestModuleDataCreate::test_deleting_highest_module_does_not_reuse_its_index`),
      register (`test_register.py::TestRegisterDataCreate::test_deleting_highest_register_does_not_reuse_its_index`),
      local field (`test_field.py::TestFieldDataCreateLocal::test_deleting_highest_local_field_does_not_reuse_its_index`),
      and the cross-class shared-counter case — deleting the highest global *field* must not
      let a subsequently created *module* reuse its index
      (`test_field.py::TestFieldDataCreateGlobalDeletion::test_deleting_highest_global_field_does_not_reuse_its_index`).
      All four passed immediately with no implementation change, confirming the guarantee holds
      as designed rather than by accident; each is the test that would catch a regression
      toward the rejected scan-and-resume approach if the counter were ever changed to derive
      from list contents instead of being threaded explicitly.
- [x] 10. Confirmed, not just assumed: `grep -rn "FieldData(" registermap` (production code,
       not tests) finds exactly one hit — the class definition itself in `field.py`. The only
       two places `parent=` is ever set for `core.io_model.FieldData` are `create_global`'s
       `parent=None` and `create_local`'s `parent=str(register)` (both from task 8). No other
       `.parent` read or reassignment exists anywhere in `core/io_model/`. Every other
       `parent=` hit in the repo belongs to the unrelated legacy `structure/elements/` layer
       (out of scope per Non-goal 3). So FR-7's field-creation-time wiring is fully satisfied
       by task 8's `create_local` — there is no other creation path in this spec's current
       scope that needed separate wiring here. (Loading an already-persisted `parent` value
       from YAML via plain pydantic validation is a different concern — not "creation," just
       accepting previously-assigned data — and is task 12's territory, not this one's.)
- [x] 11. `BitMapData.destination_id` was already a required `StructuredName` field (unlike
       `FieldData.parent`, no missing piece to add) — but constructing one directly with an
       actual `StructuredName` object would hit the same pydantic string-input gotcha from
       task 5 (`Input should be a valid string`). Added
       `BitMapData.create(target, destination, source) -> BitMapData` wrapping
       `destination_id=str(target)`; unlike `ModuleData`/`RegisterData`/`FieldData`'s
       factories, there's no counter to thread through since `BitMapData` never has a
       `structured_name` of its own (Non-goal 6) — `target` is purely a reference, so `create`
       returns a plain `BitMapData`, not a `(BitMapData, int)` tuple. Unit test in
       `test_bitmap.py::TestBitMapDataCreate` asserts `destination_id == target` (using
       `StructuredName.__eq__` from task 5).
- [x] 12. Added `RegisterMap.load(data: dict) -> RegisterMap` (`core/io_model/registermap.py`).
       Scoping notes worth recording:
       - `next_module_global_field_index`/`next_register_index`/`next_field_index` never needed
         explicit backfill logic — they already default to `0` via pydantic. The only fields
         genuinely missing from legacy data are the three required `structured_name` fields.
       - `core/io_model`'s `parent`/`destination_id` have *always* been `StructuredName`-typed,
         even before this feature existed — "backward-compatible load" here means "a
         `core/io_model`-shaped document that predates `structured_name`," not translating the
         old free-text canonical-id YAML format from `docs/getting-started-using-yaml.rst`
         (that translation is legacy-layer territory, Non-goal 3).
       - `BitMapData.destination_id` needed **no backfill logic at all** — unlike
         `structured_name`, it isn't new to this feature (always required), so there's no
         missing-value case to handle for it.

       Implementation walks `modules` → `registers` → `bit_fields` on a `copy.deepcopy` of the
       input (verified not to mutate the caller's dict), injecting `structured_name` wherever
       absent via the same `StructuredName.next_*` staticmethods normal creation uses, then
       writing the resulting counter value back onto the owning dict
       (`next_module_global_field_index` on the top level, `next_register_index` on each
       module, `next_field_index` on each register) — this is the part that actually matters:
       without writing counters back, a freshly loaded map's counters would default to `0`
       even though indices are already in use, silently reintroducing the exact collision bug
       tasks 3–9 exist to prevent, right in the load path. A field's local-vs-global scope is
       read from whether its (already-required, pre-existing) `parent` key is non-null, exactly
       matching `field_parent`'s own local/global distinction from task 6.

       Unit tests, one behavior at a time: single module, multiple modules (sequential
       indices), input-not-mutated, register (with correct `next_register_index` written
       back), local field (with correct `next_field_index` written back), global field sharing
       the module counter (interleaved correctly), and a comprehensive hand-written legacy YAML
       fixture (parsed via real `yaml.safe_load`, modeled on
       `docs/getting-started-using-yaml.rst`'s two-module global-field example) exercising every
       case together end-to-end, including pre-existing valid `bit_map` entries loading through
       unchanged (`tests/ci/unit/core/io_model/test_registermap.py::TestRegisterMapLoad`).
- [x] 13. Added `TestRegisterMapRenameRoundTrip::test_structured_name_references_survive_save_rename_save_reload`
       (`tests/ci/unit/core/io_model/test_registermap.py`) — save → rename → save → reload,
       confirming `structured_name`-based references survive the rename intact.

       **Scoping decision (made by the user, not re-litigated here)**: `canonical_id` only
       exists in the legacy `structure/elements/` layer — confirmed via
       `grep -rliE "canonical" registermap/` returning zero hits under `core/io_model/`. Wiring
       the legacy layer to `structured_name` is out of scope for this spec (Non-goal 3,
       deferred to task 16), so this test is scoped to `core/io_model` only: no `canonical_id`
       assertion is possible or attempted here. Since `canonical_id` is derived from an
       element's `name` in the legacy layer, the test asserts the renamed elements'
       `name` fields reflect the rename instead, as an explicit, commented-in-code stand-in for
       "canonical_id-based lookups reflect the rename" — not a silent reinterpretation of the
       requirement.

       **Location decision**: lives in `tests/ci/unit/core/io_model/test_registermap.py`
       (a new `TestRegisterMapRenameRoundTrip` class alongside the existing `TestRegisterMap`/
       `TestRegisterMapLoad` classes), not `tests/ci/integration/`. `tests/ci/integration/`
       currently contains only legacy-layer tests (`test_load_save.py`, `test_yaml_io.py`, and
       friends import `registermap.registermap.RegisterMap`/`from_yamlData`/`to_yamlData` with
       real file I/O) — a different layer this spec doesn't touch. This new test exercises only
       `core/io_model` pydantic models in memory (`model_dump(mode="json")` standing in for
       "save," a plain dict mutation for "rename," `RegisterMap.load` for "reload" — no actual
       file I/O anywhere), which is exactly the shape `TestRegisterMapLoad` already uses in this
       same file for the load path. `design.md`'s Affected-components table and Test-plan
       section originally named `tests/ci/integration/` and `canonical_id` for this test before
       either scoping call was made during implementation; both have been corrected to match
       what was actually built, following the precedent tasks 5, 6, and 12 set for recording
       this kind of deviation inline rather than leaving the design doc stale.

       Built the map using the `.create`/`.create_local` factories (`ModuleData.create` →
       `RegisterData.create` → `FieldData.create_local`) plus `BitMapData.create` for a bitmap
       targeting the local field's `structured_name` — never hand-built `structured_name`
       strings — then assembled the final nested tree with `model_copy(update=...)` rather than
       calling any `.create*` factory twice for the same element (which would have reassigned
       its `structured_name` and consumed a second counter slot, corrupting the very invariant
       under test). The "rename" renames *both* the register (the target `FieldData.parent`
       references) and the field (the target `BitMapData.destination_id` references) in the
       saved dict, so both invariants named in this task's acceptance criterion are exercised in
       one test, not just one of them. Assertions compare the reloaded `parent`/`destination_id`
       values against the pre-rename values captured from the original `model_dump` (not just
       against hardcoded expected literals), making the "byte-for-byte unchanged" claim
       non-tautological.

       The test passed immediately with no production-code change, confirming task 13's
       acceptance criterion already holds given tasks 1–12's prior work — this task was a
       verification/regression-proof addition, not new feature work. All three independent
       reviews (change, architecture, cleanliness) came back clean on the test itself; the one
       finding — that `design.md`/`tasks.md` hadn't yet been updated to match the scoping and
       placement decisions made while implementing this task — is what this write-up and the
       corresponding `design.md` edits resolve.
- [x] 14. Verify exporter output (`export/base/*`, `export/c`, `export/cpp`) never surfaces a
       raw `structured_name` token as a generated symbol (design.md's Export impact note) —
       add an explicit test/assertion if a plausible leak path exists, otherwise document why
       none does.

       **Investigated, no leak path found, no test added — documented here instead of inventing
       a synthetic one.** Traced the actual export pipeline end to end rather than assuming from
       the Export impact note's prediction:
       - `registermap/exporter.py::acquireRegisterMap` calls `RegisterMap.from_yamlData` from
         `registermap/registermap.py` (the top-level import is `from .registermap import
         RegisterMap`) — the **legacy** `structure/elements/` layer, not `core/io_model`. This
         is the object every exporter (`export/exporters.py`'s `CArgumentParser`/
         `CppArgumentParser`) is handed and the only object `export/base/*`'s view classes
         (`RegisterMapBase`, `ModuleBase`, `RegisterBase`, `FieldBase`) ever wrap.
       - `grep -rn "structured_name" registermap/export/` and the same grep against
         `registermap/structure/` both return zero hits. `structured_name` exists nowhere in
         either the export pipeline or the legacy layer it consumes — confirming task 13's
         finding (`canonical_id` only exists in `structure/elements/`) has a mirror-image
         counterpart: `structured_name` only exists in `core/io_model/` (`field.py`,
         `register.py`, `module.py`, `registermap.py`, `bitmap.py` — confirmed by `grep -rln
         "structured_name" registermap/`).
       - The one place `core/io_model` *is* reachable from the legacy layer is
         `registermap/core/memory/_configuration.py`, which wraps `io_model.MemoryConfiguration`
         (`from ..io_model import MemoryConfiguration as MemoryConfigurationBase`) per the
         wrapping pattern `CLAUDE.md` describes. `MemoryConfiguration` is not one of this
         spec's `structured_name`-bearing models (only `ModuleData`, `RegisterData`,
         `FieldData`, `RegisterMap`, and `BitMapData` gained `structured_name`/
         `destination_id`/`parent` in this spec) — so even this one reachable seam carries no
         `structured_name` token.
       - `RegisterMap.from_yamlData` (legacy) does its own hand-rolled parsing
         (`ModulesParameter.from_yamlData`, etc.) and never calls `core.io_model.RegisterMap.load`
         (task 12's new method) at all — the two YAML-loading paths are entirely separate today.
         So even task 12's backfill logic, which does construct `StructuredName` values, is not
         wired into anything the exporter runs.
       - Confirmed the actual symbol source: `export/base/module.py::ModuleBase.name`,
         `export/base/register.py`, and `export/base/field.py::FieldBase.name` all read
         `self._element["name"]` off the wrapped legacy `Parameter`-dict element — the
         user-given `name`, not anything structured-name-shaped. A regression-style test
         asserting "no `m\d+(\.r\d+)?(\.f\d+)?`-shaped token in generated output" would
         necessarily pass today, but it wouldn't be testing anything this spec's code changed
         or could plausibly break — there is no code path connecting `structured_name` to
         export output at all yet, so such a test has nothing live to guard and was not added
         (matches this task's own instruction not to invent a synthetic test just to have one).
       - **Forward-looking risk for task 16**: this guardrail's premise — "exporters currently
         have no reason to touch `structured_name`" — holds only because the legacy layer isn't
         wired to `core/io_model`'s identity fields yet. The moment task 16 (or whatever spec
         actually wires `structure/elements/` to `structured_name`, per `specs/system/
         004-io-model-migration/`'s pattern) gives `export/base/*`'s view classes any reachable
         path to a `ModuleData`/`RegisterData`/`FieldData`/`BitMapData` instance, this
         investigation's "zero hits" result stops holding automatically and an explicit test
         (rendering a small map through `export/c` or `export/cpp` and asserting no
         `m\d+(\.r\d+)?(\.f\d+)?`-shaped token appears in the generated source) becomes
         both possible and worth adding at that point — not before, since today it would be
         untestable-by-construction (nothing in the code could make it fail) rather than a
         meaningful regression guard. Whoever scopes task 16 should re-run this task's grep
         checks (`grep -rn "structured_name" registermap/export/`,
         `grep -rn "structured_name" registermap/structure/`) as part of confirming the wiring
         and add the guardrail test at that point, not defer it further.
- [x] 15. Added a "Canonical names vs. structured names" section to
       `docs/canonical-names.rst` (the location the task itself named, not a new page — the
       existing page is already the natural home since it's where `canonicalId` is
       documented, and the new section exists specifically to contrast the two). Docs-only
       change, no code/tests, so the pre-commit gate wasn't re-run for this task.

       What it covers: canonical name is derived/renameable (recapping the page's existing
       content), `structured_name` is assigned once at creation and never changes, and
       internal references (a field's parent, a bitmap's destination) use `structured_name`
       precisely so they survive a rename without hand-updating every reference — the same
       "why" already spelled out in `design.md`'s "Why counter state must be persisted
       explicitly" section, restated here for a docs reader who won't be reading `design.md`.

       One accuracy point worth recording since it shapes what the note actually says: per
       task 14's finding, `structured_name` is **not** currently reachable from the YAML
       format `registermap.load`/`save` produce today (`from_yamlData` never calls
       `core.io_model.RegisterMap.load`) — that format still uses the name-derived
       `parent`/`destinationId` values shown earlier in this same doc and in
       `getting-started-using-yaml.rst`. Writing the note as though `structured_name` were
       already something a user could open a current file and see would have been misleading,
       so the note says explicitly that it doesn't appear in that format yet, frames
       `structured_name` as internal `core.io_model` plumbing, and tells a reader who *does*
       encounter one (e.g. via newer in-development tooling) to treat it as an opaque,
       permanent value and never hand-edit it to "fix" a rename. This keeps the note accurate
       today and still correct once task 16 eventually wires the legacy layer through, at
       which point the "doesn't yet appear" caveat is the one line that would need updating.
- [x] 16. Decided: defer legacy `structure/elements/` layer wiring to a follow-up spec rather
       than pulling it into this one. Recorded as an actual spec reference, not just a
       sentence — created `specs/features/006-legacy-layer-structured-name-wiring/` (next
       unused number per `specs/features/README.md`'s single-sequence rule across
       `system/`+`features/`) with a `requirements.md` stub: a filled-in Problem statement
       (grounded in task 14's finding that the legacy layer and `core/io_model/` aren't
       connected at all today — `registermap.load`/`save` never calls
       `core.io_model.RegisterMap.load`) plus placeholder Goals/Non-goals/FRs/acceptance
       criteria left for whoever actually picks up that spec to fill in, per the normal
       requirements-before-design-before-tasks workflow in `specs/README.md`. Deliberately
       did not write `006`'s `design.md`/`tasks.md` — deciding *that* migration's design is
       exactly the "inline work" this task was scoped to avoid.

       Rationale for the decision itself (not just where to park it): `specs/system/
       004-io-model-migration/` already establishes migrating `structure/elements/` classes
       to wrap `core/io_model/` one class at a time, reviewed and shipped independently,
       specifically to avoid a large high-risk rewrite — the same reasoning applies here.
       Task 14's finding hardens this from a stylistic preference into a concrete scoping
       fact: since the two layers aren't wired together *at all* today, doing this "inline"
       would mean building that connection from scratch as unplanned, unscoped work in the
       middle of `005`, not a small addition.

       `design.md`'s "Open questions / risks" section updated to mark this resolved, pointing
       at `006`. `006`'s own `requirements.md` records the three concrete open questions worth
       preserving for whoever starts it: migration order among
       `Module`/`Register`/`Field`/`BitMap`, whether the legacy YAML format should start
       emitting `structured_name` incrementally or only once every consumer is migrated, and
       an explicit pointer back to task 14's exporter guardrail — noting that grep-based
       "zero hits" guarantee stops holding automatically the moment this wiring lands, so the
       regression test task 14 described but didn't add belongs in `006`'s scope.
- [x] 17. Full local gate run and green:
       - `ruff format --check registermap tests` — 284 files already formatted, no
         changes needed.
       - `ruff check registermap tests` — all checks passed.
       - `mypy registermap` — 37 errors in 9 files, identical count/location to the
         baseline already confirmed pre-existing during task 13's cleanliness review
         (via `git stash` comparison). None are in any file this feature touched
         (`core/io_model/_names.py`, `registermap.py`, `module.py`, `register.py`,
         `field.py`, `bitmap.py`) — spot-checked directly against the full error list
         rather than just trusting the count matched.
       - `pytest --cov=registermap --cov-report=term-missing tests/ci/unit
         tests/ci/integration` — 835 passed, 95% total coverage (floor is 90%,
         `pyproject.toml` `[tool.coverage.report] fail_under`).

       No production code changes were needed to make this pass — tasks 1–16 already
       left the tree in a fully green state; this task is the confirming checkpoint,
       not a fix-up step.
