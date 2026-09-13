# Design: `core/`/`export/` camelCase → snake_case Cleanup

Status: Approved
Implements: `requirements.md` in this directory

## Summary

Two independent renaming passes, landed as separately-reviewable chunks since they touch
disjoint files and have no dependency forcing an order between them:

1. **`core/elements/` public API rename** (`requirements.md` Goals 1-3): rename the already-
   public camelCase methods `013` deliberately deferred, plus fix `core/_parameters.py`'s
   narrow leftover, cascading to every call site in `registermap/`, `tests/`, and `docs/`. This
   is a breaking Python API change — explicit, no deprecation shim (Non-goal 3).
2. **`export/` PEP-8 modernization pass** (Goal 4): the same treatment `013` already gave
   `core/elements/` — snake_case locals/private methods/parameters, full type annotations —
   applied to all of `export/`. Purely internal; nothing here is externally-documented API
   (`requirements.md` Problem statement), so this carries no user-facing breaking-change cost.

Both follow `013`'s own established method: rename at the declaration, grep for every remaining
reference to the old name, fix it, repeat until grep returns zero hits, verify the full test
suite and `mypy`/`ruff` stay green after each step.

## Dependency graph (determines `export/` migration order within Goal 4)

Confirmed by reading every `export/*/*.py` import block:

```
export/base/        (no dependency on any other export/ subpackage — only core/interval, jinja2, stdlib)
export/io/           (fully independent — no dependency on base/c/cpp/commonCppC at all)
  ↑                  ↑
export/commonCppC/   imports export/base/ only (TemplateBase, TemplateInterface)
  ↑
export/c/            imports export/base/ and export/commonCppC/
export/cpp/           imports export/base/ and export/commonCppC/ (independent of export/c/)
```

`export/base/` and `export/io/` are both leaves with no cross-`export/` dependency — either can
move first, or in parallel. `export/commonCppC/` depends on `export/base/` only, so it must
follow `base/`. `export/c/` and `export/cpp/` each depend on `base/` and `commonCppC/` but not on
each other, so they can be done in either order, or in parallel, once `commonCppC/` is done. This
mirrors `013`'s own dependency-driven ordering approach (`field` → `register` → `module`), applied
to `export/`'s actual import graph instead.

`core/elements/`'s rename (item 1 above) has no import relationship to any `export/` file's
*naming* — `export/base/register.py` reads `RegisterInstance.moduleOffset` as an attribute access
(`self._element.moduleOffset`), not an import, so item 1's rename of `moduleOffset` →
`module_offset` has exactly one `export/` call site to fix (`export/base/register.py:81`'s own
`moduleOffset` property, which Goal 4 renames anyway) — noted here so whoever sequences `tasks.md`
doesn't miss that one cross-package touch point.

## Affected components

| Component | Change |
|---|---|
| `registermap/core/elements/module/_module.py` | `addRegister` → `add_register`, cascaded to every internal call site |
| `registermap/core/elements/register/_register.py` | `addField` → `add_field`; `coreParameters`/`userParameters`/`sizeAllocatedFields`/`fieldExists` → `core_parameters`/`user_parameters`/`size_allocated_fields`/`field_exists` |
| `registermap/core/elements/register/_instance.py` | `addField` → `add_field`; `moduleOffset` → `module_offset` |
| `registermap/core/elements/register/_interface.py` | `addField` → `add_field` (abstract method on the interface all three `addField` implementations satisfy) |
| `registermap/core/elements/register/_parameters.py` | `ModeParameter.validModes` → `valid_modes` |
| `registermap/core/elements/field/_field.py` | `coreParameters`/`userParameters`/`convertToLocal`/`convertToGlobal` → `core_parameters`/`user_parameters`/`convert_to_local`/`convert_to_global` |
| `registermap/core/elements/field/_parameters.py` | `ResetValueParameter.maxValue` → `max_value` |
| `registermap/core/_parameters.py` | `foundItem` locals → `found_item`; `ModulesParameter.__parameterName` → `__parameter_name` |
| `registermap/export/base/register.py` | `moduleOffset`/`precedingGapBytes` → `module_offset`/`preceding_gap_bytes`; also reads the renamed `RegisterInstance.module_offset`/`RegisterInstance.add_field` |
| `registermap/export/base/{memory,interface,output,template,field,module,registerMap}.py` | Full snake_case pass: `sizeType` → `size_type`; `acquireOptions` → `acquire_options`; `outputDirectory`/`createDirectory` → `output_directory`/`create_directory`; locals/parameters throughout |
| `registermap/export/c/`, `registermap/export/cpp/` | Full snake_case pass on `arguments.py` (`acquireOptions`), `elements/*.py` (`sizeType` and others), `output/*.py`, `registerMap.py` — each independently, per Dependency graph |
| `registermap/export/commonCppC/output/*.py` | Full snake_case pass on locals/parameters (already snake_case at the method-name level, per `requirements.md`'s own finding, but not below that) |
| `registermap/export/io/yaml/parameters/{encode,parse}.py` | `hexIntRepresenter`/`booleanParameter`/`stringParameter`/`integerParameter`/`complexParameter` → `hex_int_representer`/`boolean_parameter`/`string_parameter`/`integer_parameter`/`complex_parameter` |
| `registermap/export/arguments.py` | `parseArguments` → `parse_arguments` |
| `registermap/export/exporters.py`, `registermap/export/options.py` | Any remaining camelCase locals/parameters (none found at the def level; confirmed by `requirements.md`'s own investigation, but re-checked here since these two files drive every other `export/` change) |
| `registermap/exporter.py` | Call sites for any of the above renamed `export/` names (`acquireRegisterMap`, `main` — confirm during implementation whether these top-level names are themselves in scope for Goal 4's "all of `export/`" or out of scope as the package boundary; leaning in-scope since `exporter.py` is the CLI entry point, not documented Python API either — see Open questions) |
| `tests/ci/unit/core/elements/{module,register,field}/**` | Every test referencing a renamed name updated (31/36 files for `addRegister`/`addField` alone) |
| `tests/ci/unit/export/**` | Every test referencing a renamed `export/` name updated |
| `tests/ci/integration/**` | Same, for integration-level call sites (e.g. `test_exporter.py`, `test_yaml_io.py` build maps via `add_module`/`addRegister`/`addField`) |
| `docs/getting-started-using-python.rst` | Every `addRegister`/`addField`/etc. example updated; `isGlobal = True` corrected to `is_global=True` (FR-5) |
| `docs/canonical-names.rst`, `docs/getting-started-using-yaml.rst`, `docs/user-defined-parameters.rst` | Same renamed-method references corrected |
| `CLAUDE.md` | "Mixed naming/style conventions" section updated: the `core/elements/` public-method-naming caveat is retired (nothing camelCase left there); `export/` section rewritten to describe it as PEP-8'd, matching `013`'s own precedent for updating this file post-migration |
| `specs/constitution.md` §7 | Example sentence ("`structure/`, `constraints/`, and most of `export/` predate a PEP-8 cleanup...") updated to no longer cite `export/` as an example, since `structure/` already doesn't exist either (leftover from before `013`) |

## Domain model changes

None. Every rename in this spec is a Python identifier change only — no `__core_data`/
`__user_data` shape change, no new `io_model` field, no behavior change of any kind (Non-goal 4).

## Constraint interactions

None. This spec touches no constraint-related code path.

## API surface

### Python API (breaking change — `core/elements/` only)

| Old | New |
|---|---|
| `Module.addRegister(name)` | `Module.add_register(name)` |
| `Register.addField(...)` / `RegisterInstance.addField(...)` | `Register.add_field(...)` / `RegisterInstance.add_field(...)` |
| `Field.coreParameters` / `.userParameters` | `Field.core_parameters` / `.user_parameters` |
| `Field.convertToLocal(...)` / `.convertToGlobal()` | `Field.convert_to_local(...)` / `.convert_to_global()` |
| `Register.coreParameters` / `.userParameters` | `Register.core_parameters` / `.user_parameters` |
| `Register.sizeAllocatedFields` | `Register.size_allocated_fields` |
| `Register.fieldExists(name)` | `Register.field_exists(name)` |
| `RegisterInstance.moduleOffset` | `RegisterInstance.module_offset` |

No parameter names, signatures, defaults, or return types change (`requirements.md` Non-goal 4)
— only the callable name itself.

### `export/` internal API (non-breaking — no external Python entry point)

Every `export/` rename in the Affected components table. Not enumerated exhaustively here since
none of it is user-facing; `tasks.md` tracks the concrete per-file list.

### CLI

No change. `export-map`'s flags, positional arguments, and output are unaffected (`requirements.md`
User-facing behaviour section).

### YAML format

No change (constitution §6; `requirements.md` Non-goal 2).

## Alternatives considered

1. **Keep the old camelCase names as deprecated aliases** (e.g. `addRegister = add_register`
   class-level assignment, or a thin wrapper that warns and delegates) instead of a clean break.
   Rejected: `013`'s own investigation found no existing precedent anywhere in this codebase for
   a soft-transition/deprecation-alias pattern, and inventing one here would be new, unreviewed
   scope beyond what this spec's Non-goal 3 wants — a clean break matches how `013` itself was
   executed (pure rename, no shim) for everything it *did* rename.
2. **Only rename `core/elements/`, defer `export/` to a separate future spec.** Considered,
   since the two are independent (Dependency graph note above) and could ship separately.
   Rejected as the primary plan: both were investigated and confirmed together in this spec's
   `requirements.md`, both are pure internal-naming cleanups of the same character, and splitting
   them would mean re-doing the `export/` investigation's file-by-file inventory in a second spec
   for no benefit — but since they're independent, `tasks.md` can still choose to land them as
   fully separate reviewable chunks (in fact should, per the Dependency graph section) without
   needing two specs to do so.
3. **Only rename `export/`, leave `core/elements/`'s public API as `013` left it.** This was the
   default/recommended option surfaced during scoping and explicitly declined by the user in
   favor of including the breaking rename — recorded here since `requirements.md`'s Open
   questions originally framed this as the live decision; the user's choice is now Goal 1, not an
   alternative.

## Export impact

`export/base/register.py`'s `moduleOffset` property reads `RegisterInstance.module_offset`
directly (`self._element.moduleOffset`) — this is the one place `core/elements/`'s rename (item
1) has a concrete `export/` call site, called out in the Dependency graph section above so it
isn't missed as "only a `core/` change." Beyond that one attribute read, `export/`'s rename
(Goal 4) doesn't change what's emitted — verified by the existing exporter regression tests
(`tests/ci/integration/test_exporter.py`, including the `structured_name` token guard added by
`006` task 21) continuing to pass unchanged, and by `make -C tests/ci/export/c all`/
`make -C tests/ci/export/cpp all` still building and passing (FR-7).

## Test plan

- After the `core/elements/` rename: full `pytest tests/ci/unit tests/ci/integration` green,
  `grep -rE "\.addRegister\(|\.addField\(|\.coreParameters\b|\.userParameters\b|\.convertToLocal\(|
  \.convertToGlobal\(|\.sizeAllocatedFields\b|\.fieldExists\(|\.moduleOffset\b|\.maxValue\b|
  \.validModes\b" registermap/ tests/ docs/` returns zero hits (FR-2's concrete verification).
- After each `export/` subpackage step (per Dependency graph: `base/`+`io/`, then `commonCppC/`,
  then `c/`+`cpp/`): the full `tests/ci/unit`/`tests/ci/integration` suites import cleanly and
  pass before moving to the next step — same "tree stays import-valid after every step"
  discipline `013` used.
- `make -C tests/ci/export/c all` and `make -C tests/ci/export/cpp all` pass unchanged, run once
  after `export/`'s full pass completes (FR-7) — these build against a packaged wheel, so
  intermediate per-subpackage states aren't expected to pass this check on their own.
- `ruff format --check`, `ruff check`, `mypy registermap` clean; `pytest --cov=registermap
  --cov-report=term-missing tests/ci/unit tests/ci/integration` at or above the 90% floor, checked
  after each of the two major chunks (`core/elements/`, `export/`), not just at the very end.
- Docs spot-check: every code example in `docs/getting-started-using-python.rst`,
  `docs/canonical-names.rst`, `docs/getting-started-using-yaml.rst`,
  `docs/user-defined-parameters.rst` that exercises a renamed method uses the new name; the
  `isGlobal = True` example specifically corrected and re-verified against the real API (FR-5).

## Open questions / risks

- Whether `exporter.py`'s own top-level names (`acquireRegisterMap`, `main`, and
  `export/arguments.py`'s `parseArguments`/`export/exporters.py`'s `exporters` dict handling)
  are in scope for Goal 4's "all of `export/`" — these sit at the CLI entry-point boundary
  rather than inside a language-specific subpackage. Leaning in-scope (nothing here is
  documented Python API either, per `requirements.md`'s Problem statement), but `tasks.md` should
  confirm by grepping for any external reference to these specific names before renaming, the
  same way this spec's own investigation did for `core/elements/`'s methods.
- Whether renaming `export/`'s `LanguageParser.acquireOptions`/`OutputInterface.generate`'s
  parameter names could affect anything relying on keyword-argument calling convention (e.g. a
  test using `generate(registermap=..., registermapName=...)` rather than positionally) — needs
  a grep check per-file during implementation, same as `013`'s own "check before renaming
  parameters" discipline (see `013` tasks.md's `addField` parameter-rename note).
- This spec's own Non-functional requirements note that release-process communication of the
  breaking change (changelog, version bump) is left to the user's own workflow, not designed
  here — flagged again in case `tasks.md` should add a task for it once the user decides.
