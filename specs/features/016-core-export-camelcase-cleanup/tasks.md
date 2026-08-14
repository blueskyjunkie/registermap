# Tasks: `core/`/`export/` camelCase → snake_case Cleanup

Implements: `design.md` in this directory

Break the design into small, independently testable steps, roughly in implementation order.
Each task should be small enough to review on its own. Check items off as they're completed;
leave the checklist in the spec as the historical record of how the feature was actually
built (update it if the plan changes mid-implementation rather than deleting history).

Two independent chunks (`design.md`'s Summary): Step 1 (`core/_parameters.py`, low-risk
warm-up) and Step 2 (`core/elements/`'s breaking public-API rename) land first since
`export/base/register.py` reads `RegisterInstance.moduleOffset` directly and must be fixed in
the same commit that renames it (task 5), before Step 3 gets to rename `export/base/` itself.
Step 3 (`export/`) then follows `design.md`'s Dependency graph order: `base/`+`io/` →
`commonCppC/` → `c/`+`cpp/` → the top-level `export/arguments.py`/`exporters.py`/`options.py`/
`registermap/exporter.py`. Step 4 is docs/CLAUDE.md/constitution.md cleanup, done last since it
references names that must already exist under their new spelling.

Resolved before writing this file (`design.md`'s Open questions): `exporter.py`'s
`acquireRegisterMap`/`main` and `export/arguments.py`'s `parseArguments` have no external
references (confirmed by grep — only `registermap/exporter.py`, `registermap/export/arguments.py`,
`registermap/export/__init__.py`, and two test files reference them; a same-named
`parseArguments` in `tests/ci/export/yaml/defineSimpleRegisterMap.py` is an unrelated, unimported
standalone script, out of scope), so they're in scope for Step 3. No keyword-argument calls to
`generate(...)`/`acquireOptions(...)` exist anywhere, so their parameter renames carry zero
call-site risk.

## Step 1: `core/_parameters.py` (independent, low-risk warm-up)

- [ ] 1. Rename `registermap/core/_parameters.py`'s `foundItem` locals → `found_item` and
      `ModulesParameter.__parameterName` → `__parameter_name` (matching every sibling
      `*_parameters.py` file's existing `__parameter_name`). Pure internal rename, no call sites
      outside this file (confirmed by `requirements.md`'s own investigation — these names aren't
      referenced elsewhere). Verify: `pytest tests/ci/unit/core` green, `ruff`/`mypy` clean.

## Step 2: `core/elements/` public API rename (breaking change)

- [ ] 2. `Field`: rename `coreParameters`/`userParameters`/`convertToLocal`/`convertToGlobal` →
      `core_parameters`/`user_parameters`/`convert_to_local`/`convert_to_global` in
      `core/elements/field/_field.py`. Cascade to every call site within `core/elements/field/`
      itself and its own test directory (`tests/ci/unit/core/elements/field/`, including
      `test_field.py`/`test_field_local_global_conversion.py` per `requirements.md`'s file
      inventory). Verify: `pytest tests/ci/unit/core/elements/field/` green.
- [ ] 3. `ResetValueParameter.maxValue` → `max_value` in `core/elements/field/_parameters.py`,
      cascaded to `tests/ci/unit/core/elements/field/parameters/test_reset_value_parameter.py`.
      Landed alongside task 2 (same directory), separate task for reviewability since it's a
      different class. Verify: `pytest tests/ci/unit/core/elements/field/` green.
- [ ] 4. `Register`: rename `coreParameters`/`userParameters`/`sizeAllocatedFields`/
      `fieldExists` → `core_parameters`/`user_parameters`/`size_allocated_fields`/`field_exists`
      in `core/elements/register/_register.py`, and `ModeParameter.validModes` → `valid_modes`
      in `core/elements/register/_parameters.py`. Cascade to `tests/ci/unit/core/elements/register/`
      (including `test_register_parameter_types.py` for `validModes`, confirmed by `013`'s own
      grep as the one external reference to it). Verify: `pytest tests/ci/unit/core/elements/register/`
      green.
- [ ] 5. `addField` → `add_field` on all three implementations (`Register`, `RegisterInstance`,
      `RegisterInterface` — `core/elements/register/{_register,_instance,_interface}.py`), and
      `RegisterInstance.moduleOffset` → `module_offset` (`_instance.py`). **Must also fix**
      `export/base/register.py:81`'s `self._element.moduleOffset` read site in this same task
      (per `design.md`'s Dependency graph note) — `export/base/register.py` itself isn't
      renamed until task 12, so this is a temporary form (reads the new `module_offset`
      attribute name from code that's otherwise still camelCase) that resolves cleanly once task
      12 lands, mirroring `013`'s own step-boundary temporary-import pattern. Cascade to every
      `addField`/`moduleOffset` call site across `core/elements/register/`,
      `core/elements/module/` (which calls `RegisterInstance.addField` via
      `Module.addRegister`... — actually confirm during implementation whether `module/_module.py`
      calls `addField` directly or only `Register`/`RegisterInstance` do), and their test
      directories. Verify: `pytest tests/ci/unit/core/elements/register/
      tests/ci/unit/export/base/test_export_register_base.py` green (the one `export/` test
      that already exercises `moduleOffset`).
- [ ] 6. `Module.addRegister` → `add_register` in `core/elements/module/_module.py`. Cascade to
      every call site in `core/elements/module/` and `tests/ci/unit/core/elements/module/`.
      Verify: `pytest tests/ci/unit/core/elements/module/` green.
- [ ] 7. Mop-up pass: `grep -rE "\.addRegister\(|\.addField\(|\.coreParameters\b|\.userParameters\b|
      \.convertToLocal\(|\.convertToGlobal\(|\.sizeAllocatedFields\b|\.fieldExists\(|
      \.moduleOffset\b|\.maxValue\b|\.validModes\b" registermap/ tests/` and fix every remaining
      hit outside `core/elements/` itself — expected: the rest of `tests/ci/unit/`
      (`core/bits/`, `core/set/`, `core/memory/` fixture files per `013` task 8's own precedent
      of cross-directory `Field`/`RegisterInstance` fixture usage) and all of
      `tests/ci/integration/` (`test_yaml_io.py`, `test_register_map.py`, `test_exporter.py`,
      `test_load_save.py`). Confirms FR-1/FR-2 directly: rerun the same grep after fixing and
      confirm zero hits (excluding `export/` — task 12 handles `export/base/register.py`'s own
      declaration, task 7 only needs `export/`'s *call sites* of the renamed `core/elements/`
      names fixed, which is the same set task 5 already started).
- [ ] 8. Update docs: `docs/getting-started-using-python.rst` (every `addRegister`/`addField`
      example, plus the already-stale `isGlobal = True` → `is_global=True` fix from FR-5),
      `docs/canonical-names.rst`, `docs/getting-started-using-yaml.rst`,
      `docs/user-defined-parameters.rst`. Docs-only, no code — matches `005` task 15's/`006` task
      22's own precedent that a docs-only change doesn't need the full pre-commit gate rerun.
- [ ] 9. Full local gate for Step 2: `ruff format --check`, `ruff check`, `mypy registermap`,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit tests/ci/integration`
      green, 90% coverage floor maintained. This is the natural pause point before Step 3 begins
      (disjoint files, per `design.md`'s Alternatives-considered note that the two chunks don't
      need to land together).

## Step 3: `export/` PEP-8 pass (non-breaking — internal only)

- [ ] 10. `export/base/`: full snake_case pass (locals/private methods/parameters, full type
      annotations) on `memory.py` (`sizeType` → `size_type`), `interface.py` (`acquireOptions` →
      `acquire_options`), `output.py`/`template.py` (`outputDirectory`/`createDirectory` →
      `output_directory`/`create_directory`), `field.py`, `module.py`, `registerMap.py`. Verify:
      `pytest tests/ci/unit/export/base/` green (this directory's own tests still construct
      these classes directly, so this is the first real check that the rename didn't break
      anything).
- [ ] 11. `export/io/yaml/parameters/{encode,parse}.py`: `hexIntRepresenter`/`booleanParameter`/
      `stringParameter`/`integerParameter`/`complexParameter` → `hex_int_representer`/
      `boolean_parameter`/`string_parameter`/`integer_parameter`/`complex_parameter`. Fully
      independent of `export/base/` (Dependency graph), can land before or after task 10 — placed
      here for a simple linear checklist order, not because it depends on task 10. Cascade to
      every call site in `core/elements/*/_register.py`/`_field.py`/`_module.py`/`_registermap.py`
      etc. (these are the legacy YAML encode/decode helpers every element class imports) and
      `tests/ci/unit/export/io/`. Verify: `pytest tests/ci/unit/export/io/
      tests/ci/unit/core/elements/ tests/ci/integration/` green (broad check since these
      helpers are used throughout the legacy YAML layer).
- [ ] 12. `export/commonCppC/output/*.py`: snake_case pass on locals/parameters (already
      snake_case at the method-name level per `requirements.md`'s own finding — this task is
      locals/parameters/type-annotations only). This also completes task 5's temporary
      `export/base/register.py.moduleOffset` → `module_offset` rename left pending from Step 2
      **if `export/base/register.py`'s own property name is touched here** — confirm during
      implementation whether that property lives in `base/register.py` (task 10's territory) or
      needs restating here; per the Affected components table it's `export/base/register.py`, so
      this is likely already resolved by task 10, and this note is a cross-check, not new work.
      Verify: `pytest tests/ci/unit/export/` green.
- [ ] 13. `export/c/`: full snake_case pass on `arguments.py` (`acquireOptions`),
      `elements/*.py` (`sizeType` and others), `output/*.py`, `registerMap.py`. Depends on tasks
      10 and 12 (Dependency graph: `c/` imports `base/` and `commonCppC/`). Verify:
      `pytest tests/ci/unit/export/c/` green.
- [ ] 14. `export/cpp/`: same pass as task 13, independently (Dependency graph: `cpp/` doesn't
      depend on `c/`). Verify: `pytest tests/ci/unit/export/cpp/` green.
- [ ] 15. Top-level `export/arguments.py` (`parseArguments` → `parse_arguments`),
      `export/exporters.py`, `export/options.py`, and `registermap/exporter.py`
      (`acquireRegisterMap`, `main` — confirmed in-scope, see this file's header note). Verify:
      `pytest tests/ci/unit/export/test_arguments.py tests/ci/integration/test_exporter.py`
      green.
- [ ] 16. Mop-up pass: `grep -rE` for every renamed `export/` name (per task, not one giant
      regex — mirrors task 7's per-chunk approach) across `registermap/` and `tests/`, fix any
      remaining hits. Full `pytest tests/ci/unit tests/ci/integration` green.
- [ ] 17. `make -C tests/ci/export/c all` and `make -C tests/ci/export/cpp all` still build and
      pass unchanged (FR-7) — run once now that Step 3 is complete; these build against a
      packaged wheel, so intermediate per-subpackage states aren't expected to pass this check.
- [ ] 18. Full local gate for Step 3: `ruff format --check`, `ruff check`, `mypy registermap`,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit tests/ci/integration`
      green, 90% coverage floor maintained.

## Step 4: Documentation wrap-up

- [ ] 19. Update CLAUDE.md's "Mixed naming/style conventions" section: retire the
      `core/elements/`-public-method-naming caveat (nothing camelCase left there) and rewrite
      the `export/` description to state it's now PEP-8'd — matching `013`'s own precedent of
      updating this file post-migration.
- [ ] 20. Update `specs/constitution.md` §7's example sentence ("`structure/`, `constraints/`,
      and most of `export/` predate a PEP-8 cleanup...") to no longer cite `export/` (and drop
      the already-stale `structure/` mention, which hasn't existed since `013`).
- [ ] 21. Final full local gate, end to end: `ruff format --check`, `ruff check`,
      `mypy registermap`, `pytest --cov=registermap --cov-report=term-missing tests/ci/unit
      tests/ci/integration` green, 90% floor maintained; `make -C tests/ci/export/c all`/
      `make -C tests/ci/export/cpp all` green — this spec's own acceptance criteria, confirmed
      once more after the docs-only Step 4 changes (which shouldn't affect any of these, but
      verified rather than assumed).