# Requirements: `core/`/`export/` camelCase → snake_case Cleanup

Status: Approved
Author:
Date: 2026-08-13
Related spec(s): `specs/features/completed/013-structure-to-core-elements-migration/` (this spec resolves
that spec's own deferred "public API naming" open question — see its `design.md`'s "Decision:
public method naming" section and `requirements.md`'s first Open question), `specs/constitution.md`
§7 (this spec is the explicit, acknowledged exception §7 anticipates — see Constitution
compliance)

## Problem statement

Two separate, independently-confirmed pockets of pre-PEP-8 naming remain in `registermap`,
found while investigating what CLAUDE.md's "Mixed naming/style conventions" section does and
doesn't already cover:

1. **`core/elements/` still has camelCase in its public API**, by `013`'s own deliberate
   choice, not oversight: `013`'s `design.md` explicitly decided *not* to rename already-public
   method names during that migration (`Module.addRegister`, `Register.addField`/
   `RegisterInstance.addField`, `Field.coreParameters`/`userParameters`/`convertToLocal`/
   `convertToGlobal`, `Register.coreParameters`/`userParameters`/`sizeAllocatedFields`/
   `fieldExists`, `RegisterInstance.moduleOffset`, `ResetValueParameter.maxValue`,
   `ModeParameter.validModes`), reasoning that bundling a breaking Python-API rename into a
   behavior-preserving relocation conflated two different kinds of risk. It left this as an
   explicit open question for "its own follow-up spec" — this is that spec.

   A narrower, genuinely unreviewed leftover sits beside this: `registermap/core/_parameters.py`
   (top-level `core/`, outside `013`'s `structure/elements/`-scoped migration entirely) still has
   camelCase locals (`foundItem`) and an inconsistent private attribute
   (`ModulesParameter.__parameterName`, unlike every sibling `*_parameters.py` file's already
   `__parameter_name`). Confirmed the rest of `core/` (`bits/`, `memory/`, `interval/`,
   `observer/`, `set/`, `io_model/`, `constraints/`) is genuinely already fully snake_case — the
   only camelCase-shaped text remaining there is `logging.getLogger` (stdlib), YAML dict key
   string literals (`"destinationId"`), and pydantic `alias=` values deliberately preserving the
   legacy on-disk key spelling (`alias="fixedAddress"`) — none of which are Python identifiers to
   rename, and renaming the string literals would break the YAML format (constitution §6).

2. **All of `export/` (58 production `.py` files across `base/`, `c/`, `cpp/`, `commonCppC/`,
   `io/`) still predates the PEP-8 cleanup**, exactly as CLAUDE.md and constitution.md §7 already
   document — confirmed still true, not stale documentation. `export/commonCppC/` is a partial
   exception worth noting: it already has zero camelCase *method names*, but still has camelCase
   locals/parameters throughout, so it isn't as clean as its method-name-only signature suggests.
   Unlike `core/elements/`'s public API, nothing in `export/` has a documented external Python
   entry point (`docs/getting-started-using-python.rst` doesn't reference `export/` at all — the
   only documented way to drive export is the `export-map` CLI, confirmed by `014`'s own
   `requirements.md`), so renaming here carries no user-facing breaking-change cost — only an
   internal call-site cascade across `registermap/` and `tests/`.

Cost of not doing this now: `013` already flagged its own deferred piece as needing a follow-up
spec rather than staying open indefinitely; every additional caller of `addRegister`/`addField`/
etc. added before this lands (tests, docs, and any future spec' example code) is one more call
site this spec's cascade has to touch. Docs are already visibly stale in one concrete way this
investigation found: `docs/getting-started-using-python.rst:81` still shows
`isGlobal = True`, even though `Register.addField`'s own parameter has been `is_global` (snake_case)
since `013` — the method *name* is the last piece of that particular example still wrong.

## Goals

1. Rename `core/elements/`'s already-public camelCase methods to snake_case, completing `013`'s
   deferred decision, as a clean breaking Python API change: `Module.addRegister` →
   `add_register`; `Register.addField`/`RegisterInstance.addField`/`RegisterInterface.addField`
   → `add_field`; `Field.coreParameters`/`userParameters`/`convertToLocal`/`convertToGlobal` →
   `core_parameters`/`user_parameters`/`convert_to_local`/`convert_to_global`;
   `Register.coreParameters`/`userParameters`/`sizeAllocatedFields`/`fieldExists` →
   `core_parameters`/`user_parameters`/`size_allocated_fields`/`field_exists`;
   `RegisterInstance.moduleOffset` → `module_offset`; `ResetValueParameter.maxValue` →
   `max_value`; `ModeParameter.validModes` → `valid_modes`. No deprecation shim — matches `013`'s
   own finding that no soft-transition precedent exists anywhere in this codebase to model one
   on.
2. Cascade every rename to every call site: production code (confirmed these names appear
   across `registermap/core/elements/` and `registermap/export/base/register.py`, which reads
   `RegisterInstance.moduleOffset` directly), the test suite (`addRegister`/`addField` alone
   appear in 31/36 files respectively), and docs (`docs/getting-started-using-python.rst`,
   `docs/canonical-names.rst`, `docs/getting-started-using-yaml.rst`,
   `docs/user-defined-parameters.rst`) — including fixing the already-stale `isGlobal` example
   noted in the Problem statement while those doc files are open for the rename anyway.
3. Fix `registermap/core/_parameters.py`'s narrow leftover: rename `foundItem` locals and
   `ModulesParameter.__parameterName` → `__parameter_name`, matching every sibling
   `*_parameters.py` file's existing convention. Pure internal cleanup, zero API surface change.
4. Apply the same PEP-8 modernization pass `013` already gave `core/elements/` (snake_case
   locals/private methods/parameters, full type annotations, matching `013`'s own
   double-underscore-mangled-private-method precedent) to all of `export/`
   (`export/base/`, `export/c/`, `export/cpp/`, `export/commonCppC/`, `export/io/`, plus
   `export/arguments.py`, `export/exporters.py`, `export/options.py`) — including `export/`'s own
   internal cross-class contract methods (`LanguageParser.acquireOptions`,
   `OutputInterface.generate`'s parameter names, `OutputBase.createDirectory`, etc.), since
   nothing in `export/` is externally-documented API per the Problem statement.
5. Update CLAUDE.md's "Mixed naming/style conventions" section and constitution.md §7's example
   sentence ("`structure/`, `constraints/`, and most of `export/` predate a PEP-8 cleanup...") to
   reflect the post-cleanup state once this spec ships.

## Non-goals

1. Not touching `core/bits/`, `core/memory/`, `core/interval/`, `core/observer/`, `core/set/`,
   `core/io_model/`, or `core/constraints/` — confirmed already fully snake_case (Problem
   statement); nothing to do there.
2. Not renaming or restructuring YAML on-disk keys — every camelCase YAML key
   (`fixedAddress`, `resetValue`, `destinationId`, `structuredName`, ...) stays exactly as-is;
   this spec is Python identifier naming only, never touches string literals that are YAML key
   names or pydantic `alias=` values (constitution §6).
3. Not providing a deprecation shim, compatibility alias, or transition period for the renamed
   `core/elements/` public methods — Goal 1 states this explicitly; this codebase has no existing
   precedent for one (confirmed by `013`), and inventing one here would be new, unreviewed scope.
4. Not changing any renamed method's behavior, signature order, default values, or already-
   snake_case parameter names (`013` already renamed `addField`'s own parameters —
   `register_bit_interval`, `field_bit_interval`, `is_global` — this spec renames only the
   method name itself).
5. Not touching `export/`'s generated *output* (C/C++ source text, `.svd` files, etc.) — those
   are unaffected; this is Python source naming only, verified by the exporter regression tests
   already in place (`tests/ci/integration/test_exporter.py`) continuing to pass unchanged.
6. Not attempting `014`/`015` (CMSIS-SVD export/import) or any other in-flight/unstarted feature
   spec — this is a pure naming cleanup, orthogonal to and non-blocking of that work (though
   whoever implements `014`/`009`/etc. after this ships should use the new names, not the old
   ones, in any new `export/` code they write).

## User-facing behaviour

This has real, if narrow, user-facing impact — unlike `013`, which was purely internal:

- **Breaking change**: any external code calling `module.addRegister(...)`,
  `register.addField(...)`, `field.convertToLocal(...)`/`.convertToGlobal()`,
  `.coreParameters`/`.userParameters` on `Module`/`Register`/`Field`/`RegisterInstance`, or
  `.moduleOffset` on `RegisterInstance` must update to the new snake_case names
  (`add_register`, `add_field`, `convert_to_local`, `convert_to_global`, `core_parameters`,
  `user_parameters`, `module_offset`) after this ships. Flagged prominently in this spec's
  design/release notes per constitution §7's own caution about user impact.
- No change to the `export-map` CLI's behavior, flags, or output — Goal 4's `export/` pass is
  entirely internal to how `registermap` is implemented, not how it's invoked.
- No change to any YAML file a user has on disk (Non-goal 2).

Before/after example (`docs/getting-started-using-python.rst`'s own style):

```python
# Before
myRegister = myMap["modules"]["mymodule"].addRegister("myregister")
myField = myRegister.addField("my-local-field", [2, 4], (4, 6))

# After
myRegister = myMap["modules"]["mymodule"].add_register("myregister")
myField = myRegister.add_field("my-local-field", [2, 4], (4, 6))
```

## Functional requirements

- FR-1: Every `core/elements/` method listed in Goal 1 is renamed at its declaration and at
  every call site in `registermap/`, `tests/`, and `docs/` — no call site left referencing the
  old name (mirrors `013` FR-4's own cascade requirement).
- FR-2: The old camelCase names no longer exist anywhere as callable attributes on
  `Module`/`Register`/`RegisterInstance`/`RegisterInterface`/`Field`/`ResetValueParameter`/
  `ModeParameter` — confirmed by grep returning zero hits for each old name across
  `registermap/` after the rename (mirrors `013`'s own "confirmed via grep" verification style).
- FR-3: `registermap/core/_parameters.py`'s `foundItem` locals and
  `ModulesParameter.__parameterName` are renamed to `found_item`/`__parameter_name`, with no
  behavior change.
- FR-4: Every method/function/local/parameter in `export/base/`, `export/c/`, `export/cpp/`,
  `export/commonCppC/`, `export/io/`, `export/arguments.py`, `export/exporters.py`, and
  `export/options.py` that is currently camelCase is renamed to snake_case, at its declaration
  and every call site, with full type annotations added where currently missing (matching `013`'s
  own scope for `core/elements/`).
- FR-5: `docs/getting-started-using-python.rst`'s `isGlobal = True` example (the one already-
  stale piece the Problem statement found) is corrected to `is_global=True` as part of this
  spec's doc pass, not left for a separate, later fix.
- FR-6: The full existing `tests/ci/unit`/`tests/ci/integration` suites pass with their
  assertions unchanged in *meaning* (only referencing the new names, per FR-1/FR-4) — no
  behavior change anywhere this spec touches.
- FR-7: `make -C tests/ci/export/c all` and `make -C tests/ci/export/cpp all` still build and
  pass unchanged after `export/`'s internal rename (FR-4) — confirms the rename didn't leak into
  generated output or the packaged-wheel build path.

## Non-functional requirements

- Per constitution.md §7: this spec is the explicit exception that section's own text
  anticipates ("Legacy names should only be changed to PEP-8 where there is no impact to
  users") — Goal 1/User-facing behaviour section states the impact directly rather than
  understating it; §7's default (don't rename user-impacting legacy names casually) is
  overridden here by explicit user decision, not silently bypassed. See Constitution compliance
  below.
- Per constitution.md §8 (coverage floor): the 90% floor must be maintained after this
  cleanup — a pure rename isn't expected to reduce coverage, but must be checked (mirrors `013`'s
  own non-functional requirement almost verbatim).
- Constitution.md §6 (YAML backward compatibility) does not apply to the Python renames
  (Non-goal 2) — stated explicitly to close off the question, matching `013`'s own precedent for
  this exact sentence.

## Acceptance criteria

- Given the cleanup is complete, when `grep -rE "\.addRegister\(|\.addField\(|def addRegister|def addField"
  registermap/ tests/ docs/` is run, then it returns zero hits.
- Given the cleanup is complete, when the full local gate (`ruff format --check`, `ruff check`,
  `mypy registermap`, `pytest --cov=registermap --cov-report=term-missing tests/ci/unit
  tests/ci/integration`) is run, then it is green with coverage at or above the 90% floor.
- Given `make -C tests/ci/export/c all` and `make -C tests/ci/export/cpp all`, when run after
  this cleanup, then both still pass unchanged (FR-7).
- Given `docs/getting-started-using-python.rst`'s code examples, when read after this cleanup,
  then every example uses the new snake_case method names and the already-corrected
  `is_global=True` spelling, and — if actually run — executes without error against the current
  API.
- Given CLAUDE.md's "Mixed naming/style conventions" section and constitution.md §7's example
  sentence, when read after this cleanup, then neither still describes `export/` (or any
  `core/elements/` method) as camelCase.

## Constitution compliance

- §7 (match surrounding convention / "legacy names should only be changed... where there is no
  impact to users"): this spec is a deliberate, explicit, user-approved exception for the
  `core/elements/` public API rename specifically — the impact is stated directly (User-facing
  behaviour section), not minimized, and is scoped to exactly the names `013` already flagged as
  the open question needing its own spec. The `export/` portion (Goal 4) has no such conflict:
  confirmed no external Python entry point exists there (Problem statement), so §7's
  "impact to users" clause doesn't apply to that half of this spec at all.
- §6 (YAML compatibility): not applicable, confirmed explicitly (Non-goal 2).
- §8 (coverage floor): addressed above.

## Open questions

- Whether to provide any transitional guidance (e.g. a CHANGELOG entry, a version bump
  signal) beyond the docs/code changes themselves — this spec's scope is the rename itself;
  whether/how release process communicates the breaking change is a project-process question
  `design.md` should note but may leave to the user's own release workflow rather than invent
  new machinery for.
- Migration order for `design.md` to decide: whether `core/elements/`'s rename (Goal 1-3) and
  `export/`'s pass (Goal 4) should land as fully independent, separately-reviewable chunks
  (they touch disjoint files, so there's no dependency forcing an order) or interleaved somehow
  — leaning independent, mirroring `013`'s own per-class incremental philosophy, but not pinned
  down here.
- Whether `export/`'s rename (Goal 4) should be split into per-subpackage steps
  (`base/` → `c/`/`cpp/`/`commonCppC/` → `io/`, or some other order) the way `013` split
  `field`/`register`/`module` — `export/`'s internal dependency graph (`c/`/`cpp/` both depend on
  `base/` and `commonCppC/`) needs a similar analysis before `tasks.md` can commit to an order.
