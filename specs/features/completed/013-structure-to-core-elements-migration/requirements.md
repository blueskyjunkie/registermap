# Requirements: `structure/elements/` → `core/elements/` Migration

Status: Reviewed
Author:
Date: 2026-08-09
Related spec(s): `specs/system/001-domain-model-and-propagation/` (describes the current
architecture at the paths this spec moves), `specs/system/004-io-model-migration/` (the
pydantic-wrap direction this spec is orthogonal to — see Non-goals), `specs/features/
006-legacy-layer-structured-name-wiring/` (paused pending this migration, per user request)

## Problem statement

`registermap/core/elements/base/` already holds the PEP-8'd, fully type-annotated base mixins
(`Parameter`, `ElementList`, `IdentityElement`, `AddressObservableInterface`/
`SizeObservableInterface`) — moved there from `structure/elements/base/` by commit `2168115`
("PEP-8 rename and type-annotate core/elements/base/, cascade to call sites"). That move was
scoped to `base/` only: `Module`/`RegisterInstance`/`Register`/`Field`
(`structure/elements/{module,register,field}/*.py`) still live under the old `structure/`
package, still mostly camelCase locals/methods with sparse annotations, and already import
their base classes from the new `core/elements/base/` location while the concrete classes
themselves sit in the old one. CLAUDE.md's own "Mixed naming/style conventions" section
documents this split as an in-progress state, not a stable end state — `base/` is "newer",
the concrete element classes are still "older".

A related cleanup was also left behind by that same commit: its test suite wasn't relocated
with it — `tests/ci/unit/structure/elements/base/{test_id.py,test_parameter.py}` still test
classes that now live at `registermap/core/elements/base/`, which violates CLAUDE.md's own
stated rule that `tests/ci/unit/` mirrors the `registermap/` package layout.

Cost of not finishing this now: several specs already cite `structure/elements/` paths that
go stale the moment this migration lands — one paused pending exactly this work (`006`, whose
`design.md` is `Reviewed` with concrete `structure/elements/module/module.py:192`-style
references not yet implemented against), several still `Draft` and unimplemented in code
(`007`, `008`, `010`, `011`), two retroactive system specs describing current architecture at
the old paths (`001`, `004`), and the requirements/design templates' own example paths. Every
additional commit or spec that lands against the old location before this migration happens
adds to what has to be corrected afterward.

## Goals

1. Relocate `structure/elements/{module,register,field}/*.py` (`module.py`, `instance.py`,
   `interface.py`, `parameters.py` under `module/` and `register/`; `field.py`, `parameters.py`
   under `field/`) to `core/elements/{module,register,field}/`, completing the move `base/`
   already went through.
2. Finish the leftover `base/` test relocation: move
   `tests/ci/unit/structure/elements/base/*` to `tests/ci/unit/core/elements/base/`.
3. Relocate `tests/ci/unit/structure/elements/{module,register,field}/` to
   `tests/ci/unit/core/elements/{module,register,field}/`, restoring the package-layout mirror
   CLAUDE.md documents.
4. Apply the same PEP-8 modernization pass `base/` already received to the moved code:
   snake_case locals/methods, full type annotations — per commit `2168115`'s own precedent,
   cascading any renamed shared/overridden method or attribute to every call site in
   `registermap/` and `tests/`, not just its declaration.
5. Update every import in `registermap/` (`core/_registermap.py`, `core/_parameters.py` are
   the only two production files outside `structure/elements/` itself that import from it —
   confirmed by inventory) and across `tests/` (~35 files) to the new module paths.
6. Once `structure/elements/` is empty, remove the now-empty `structure/` package entirely
   (`structure/elements/` is its only content, confirmed by inventory) rather than leaving an
   empty shell.
7. Correct every `structure/elements/` file:line reference in specs that haven't shipped
   against the old paths: `specs/system/001-domain-model-and-propagation/` and
   `specs/system/004-io-model-migration/` (retroactive architecture specs — correct to match
   reality after this lands), `specs/features/completed/006-legacy-layer-structured-name-wiring/`
   (paused specifically for this — its `design.md`/`tasks.md` file:line references need
   updating before that work resumes), `specs/features/007,008,010,011` (`Draft`,
   unimplemented — update so whoever implements them isn't handed stale paths), and
   `specs/templates/design-template.md`'s example paths.
8. Update CLAUDE.md's own package-layout description (Architecture section, "Mixed
   naming/style conventions" section) to match the post-migration state.

## Non-goals

1. Not doing the `004`/`006`/`012` pydantic/`io_model`-wrapping work — this is pure relocation
   plus style modernization. `__coreData`'s `Parameter`-dict structure and the
   Observer/Observable wiring are unchanged in shape, only moved and renamed.
2. Not changing the on-disk YAML format — no key renames, no behavior changes visible to a
   register-map author.
3. Not necessarily renaming still-camelCase *public* API methods (`Module.addRegister`,
   `Register.addField`/`RegisterInstance.addField`) to snake_case for consistency with
   `RegisterMap.add_module` (already snake_case, itself a product of the `base/` cascade). That
   would be a breaking Python API change, a different kind of decision than renaming internal
   locals/private methods — left as an open question, not assumed in scope.
4. Not touching `ModuleInstance`'s (`structure/elements/module/instance.py`) behavior or
   evaluating its apparent unused-in-production-code status (it's referenced only by its own
   tests and by `007`'s draft design as "a promising fit" for future work) — it moves as-is.
5. Not re-litigating `005`/`006`'s already-decided migration order or wrapping approach — this
   spec only changes where code lives and its naming style, not what it does or in what order
   `004`'s pydantic migration proceeds.

## User-facing behaviour

None — purely an internal reorganization. The Python public API (`RegisterMap`, `load`, `save`
from `registermap/__init__.py`, and the objects returned by `add_module`/`addRegister`/
`addField`) is unaffected in what it does; nothing in a register-map author's YAML workflow or
the `export-map` CLI changes. The only visible effect is to a developer navigating the source
tree or importing `registermap.structure.elements.*` directly (undocumented, not part of the
public API surface per `registermap/__init__.py`'s exports).

## Functional requirements

- FR-1: Every symbol currently importable from `registermap.structure.elements.*` is
  importable from the equivalent `registermap.core.elements.*` path after migration, with
  identical behavior.
- FR-2: `registermap.structure` no longer exists as a package once migration completes.
- FR-3: `tests/ci/unit/core/elements/{base,module,register,field}/` exists and passes,
  mirroring `registermap/core/elements/{base,module,register,field}/`;
  `tests/ci/unit/structure/` no longer exists.
- FR-4: Every renamed shared/overridden method or attribute is renamed consistently at its
  declaration and at every call site in `registermap/` and `tests/` — not left renamed in one
  place and referenced by its old name elsewhere (mirrors `2168115`'s own cascade rule).
- FR-5: `registermap/__init__.py`'s public exports (`RegisterMap`, `load`, `save`) are
  unaffected — this migration adds/removes nothing from the top-level public API surface
  (aside from whatever Non-goal 3's open question eventually decides).
- FR-6: No behavior change: the full existing `tests/ci/unit`/`tests/ci/integration` suites
  pass with their assertions unchanged (only their own file locations/import paths change, per
  FR-3), and the C/C++ reference export harnesses
  (`make -C tests/ci/export/c all`, `make -C tests/ci/export/cpp all`) still build and pass.
- FR-7: Every `structure/elements/`-path file:line reference in the specs listed under Goal 7
  is corrected to its new `core/elements/` location.

## Non-functional requirements

- Per constitution.md §7 (match surrounding convention) — applied in reverse here: this spec
  is exactly the case where the surrounding convention itself is deliberately brought into line
  with the newer `core/` style already established for `base/`, not a case of preserving an
  existing inconsistency.
- Per constitution.md §8 (coverage floor): the 90% floor (`pyproject.toml`
  `[tool.coverage.report] fail_under`) must be maintained after migration — a pure move/rename
  isn't expected to reduce coverage, but must be checked, since a missed `__init__.py` or
  conftest path can silently drop tests from discovery.
- Constitution.md §6 (YAML backward compatibility) does not apply — nothing serialized changes;
  stated explicitly to close off the question rather than leave it implicit.

## Acceptance criteria

- Given the migration is complete, when `import registermap.core.elements.module` (and the
  `register`/`field` equivalents) is attempted, then it succeeds and provides the same classes,
  by behavior, that previously lived at `registermap.structure.elements.*`.
- Given the migration is complete, when `registermap/structure/` is checked, then it no longer
  exists.
- Given the full local gate (`ruff format --check`, `ruff check`, `mypy registermap`,
  `pytest --cov=registermap --cov-report=term-missing tests/ci/unit tests/ci/integration`) is
  run, then it is green with coverage at or above the 90% floor.
- Given `make -C tests/ci/export/c all` and `make -C tests/ci/export/cpp all`, when run after
  migration, then both still pass unchanged.
- Given `specs/features/completed/006-legacy-layer-structured-name-wiring/design.md`'s Affected
  components table, when re-read after this migration, then every file path it cites resolves
  to a real file at that path.

## Constitution compliance

- §7 (match surrounding convention): addressed above — this spec resolves an existing
  in-progress inconsistency rather than creating one.
- §8 (coverage floor): addressed above.
- §6 (YAML backward compatibility): not applicable, confirmed explicitly.

## Open questions

- Whether still-camelCase *public* API methods (`Module.addRegister`, `Register.addField`/
  `RegisterInstance.addField`) get renamed to snake_case for consistency with
  `RegisterMap.add_module` (already snake_case). This is a breaking Python API change for any
  external caller, unlike renaming internal locals/private methods. No deprecation-alias
  precedent exists elsewhere in this codebase to model a soft transition on — if renaming is
  chosen, it's a clean break, not a compatibility shim.
- Whether to relocate in one mechanical commit (`git mv`, low-risk since it's pure code motion,
  not a behavior migration) or split into module/register/field as three smaller reviewable
  steps mirroring `004`/`006`'s per-class incremental philosophy — that philosophy exists to
  de-risk *behavior* changes reviewed independently, which may not apply the same way to a pure
  move; needs a decision in `design.md`.
- Whether `ModuleInstance`'s apparent unused-in-production status is worth flagging or
  investigating while its file is being touched anyway, versus explicitly deferring per
  Non-goal 4.
- Confirm moves use `git mv` (or equivalent history-preserving operation) file-by-file rather
  than delete+recreate, so `git log --follow`/blame remain usable after the migration.
