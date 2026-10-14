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

- [x] 1. Rename `registermap/core/_parameters.py`'s `foundItem` locals → `found_item` and
      `ModulesParameter.__parameterName` → `__parameter_name` (matching every sibling
      `*_parameters.py` file's existing `__parameter_name`). Pure internal rename, no call sites
      outside this file (confirmed by `requirements.md`'s own investigation — these names aren't
      referenced elsewhere). Verify: `pytest tests/ci/unit/core` green, `ruff`/`mypy` clean.

      Verified: no test-file RED phase applied here — confirmed by grep before implementation that
      these two names (`foundItem` locals in `ElementsParameter.__getitem__`, `ModulesParameter.
      __parameterName`) have zero call sites anywhere outside this one file, so there was no test
      call site to flip red first; existing coverage of these classes
      (`tests/ci/unit/core/test_elements_parameter.py`, `tests/ci/unit/core/test_modules_parameter.py`)
      exercises only public behaviour and was confirmed green before and after. Renamed exactly the
      5 `foundItem` occurrences and all 6 `__parameterName` references within `ModulesParameter`
      (declaration, `__init__`, `from_yaml_data`, `to_yaml_data`); nothing else in the file touched
      (`yamlData`, `moduleYamlData`, `memorySpace`, `bitFieldSet`, `firstModule` deliberately left
      alone, out of this task's scope). `pytest tests/ci/unit/core` — 749 passed; `ruff format
      --check`/`ruff check`/`mypy` clean on the file. All three reviewers (change/architecture/
      cleanliness) reported no findings, run together with tasks 2-3 as one reviewable batch.

## Step 2: `core/elements/` public API rename (breaking change)

- [x] 2. `Field`: rename `coreParameters`/`userParameters`/`convertToLocal`/`convertToGlobal` →
      `core_parameters`/`user_parameters`/`convert_to_local`/`convert_to_global` in
      `core/elements/field/_field.py`. Cascade to every call site within `core/elements/field/`
      itself and its own test directory (`tests/ci/unit/core/elements/field/`, including
      `test_field.py`/`test_field_local_global_conversion.py` per `requirements.md`'s file
      inventory). Verify: `pytest tests/ci/unit/core/elements/field/` green.

      Verified: RED first — `test_field.py` (3 call sites) and
      `test_field_local_global_conversion.py` (5 call sites) updated to the new snake_case names,
      confirmed failing with `AttributeError` (8 of 90 tests in the directory) before any
      production change. GREEN — renamed the four `Field` members in `_field.py`; grepped the file
      and confirmed no internal call sites needed cascading (nothing else in `_field.py` calls
      these four by name). No other call sites exist anywhere else in `registermap/`/`tests/`/
      `docs/` (grepped repo-wide beforehand). `pytest tests/ci/unit/core/elements/field/` — 90
      passed; `ruff format --check`/`ruff check`/`mypy` clean.
- [x] 3. `ResetValueParameter.maxValue` → `max_value` in `core/elements/field/_parameters.py`,
      cascaded to `tests/ci/unit/core/elements/field/parameters/test_reset_value_parameter.py`.
      Landed alongside task 2 (same directory), separate task for reviewability since it's a
      different class. Verify: `pytest tests/ci/unit/core/elements/field/` green.

      Verified: RED first — both `.maxValue` call sites in the test file renamed to `.max_value`,
      confirmed failing with `AttributeError` before the production rename. GREEN — renamed the
      `ResetValueParameter.maxValue` property to `max_value` and its one internal call site inside
      `validate()` (`max_value = self.maxValue` → `self.max_value`); no other internal references
      found. `pytest tests/ci/unit/core/elements/field/` — 90 passed (task 2 + task 3 together);
      `ruff format --check`/`ruff check`/`mypy` clean. Full `pytest tests/ci/unit tests/ci/integration`
      — 915 passed after tasks 1-3 combined. All three reviewers (change/architecture/cleanliness)
      ran once against the combined tasks 1-3 diff and reported no findings — confirmed via grep
      that no old name (`foundItem`, `__parameterName`, `coreParameters`, `userParameters`,
      `convertToLocal`, `convertToGlobal`, `maxValue`) remains in any touched file, and that
      `Register.coreParameters`/`.userParameters` (task 4's territory) were correctly left
      untouched.
- [x] 4. `Register`: rename `coreParameters`/`userParameters`/`sizeAllocatedFields`/
      `fieldExists` → `core_parameters`/`user_parameters`/`size_allocated_fields`/`field_exists`
      in `core/elements/register/_register.py`, and `ModeParameter.validModes` → `valid_modes`
      in `core/elements/register/_parameters.py`. Cascade to `tests/ci/unit/core/elements/register/`
      (including `test_register_parameter_types.py` for `validModes`, confirmed by `013`'s own
      grep as the one external reference to it). Verify: `pytest tests/ci/unit/core/elements/register/`
      green.

      Verified: RED first — `test_register.py` (3 call sites: `coreParameters`/`userParameters`
      x2) and `test_register_parameter_types.py` (1 call site: `ModeParameter.validModes`) updated
      to snake_case, confirmed failing with `AttributeError` (4 of 139 tests) before the production
      rename. Confirmed by repo-wide grep beforehand that `sizeAllocatedFields`/`fieldExists` have
      zero test call sites anywhere (production-internal only), so no test file needed updating for
      those two. GREEN — renamed all four `Register` members plus the one internal call site
      (`__calculate_extent_memory_units`'s `self.sizeAllocatedFields` → `self.size_allocated_fields`),
      and `ModeParameter.validModes` plus its two internal `self.validModes` references in
      `validate()`. `pytest tests/ci/unit/core/elements/register/` — 139 passed; full `pytest
      tests/ci/unit` — 854 passed; `ruff format --check`/`ruff check`/`mypy` clean on both files.
      All three reviewers (change/architecture/cleanliness) reported no findings — confirmed via
      grep that no old name remains anywhere in `registermap/`/`tests/`, and that `addField`/
      `addRegister`/`moduleOffset` (tasks 5-6's territory) were correctly left untouched.
- [x] 5. `addField` → `add_field` on all three implementations (`Register`, `RegisterInstance`,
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

      Verified: confirmed during implementation that `module/_module.py` does NOT call `addField`
      directly (only `Register`/`RegisterInstance` do — `_module.py` has zero diff for this task).
      Correction to this task's original wording: the cascade also needed to reach
      `core/elements/field/` (`test_structured_name.py`, `test_field_local_global_conversion.py`)
      and `export/base/` (`test_export_register_base.py`), not just `register/`+`module/`, since
      both directories' fixtures call `.addField(` directly too — done, since task 7's own mop-up
      wording ("fix every remaining hit outside `core/elements/` itself") implies zero hits should
      remain *inside* `core/elements/` by this point. RED first — 13 test files (82 `.addField(` +
      2 `.moduleOffset` call sites total) updated to snake_case, confirmed failing (59 failed/11
      errors) with `AttributeError` before the production rename. GREEN — renamed
      `Register.add_field`/`RegisterInstance.add_field`/`RegisterInterface.add_field` (identical
      signature across all three), `RegisterInstance.module_offset`, cascaded the one internal
      call site (`RegisterInstance.add_field`'s `self.__register.addField(...)` →
      `self.__register.add_field(...)`), a stale comment in `_register.py`
      (`consumed by Register.addField.` → `Register.add_field.`), and the one deliberate
      cross-package fix in `export/base/register.py` (`RegisterBase.moduleOffset`'s body:
      `self._element.moduleOffset` → `self._element.module_offset`; the property's own camelCase
      name itself correctly left alone, task 12's territory). `pytest
      tests/ci/unit/core/elements/register/ tests/ci/unit/export/base/test_export_register_base.py`
      — 148 passed (broader check across module/field/register/export-base — 324 passed);
      `ruff format --check`/`ruff check`/`mypy` clean. All three reviewers reported no findings.
      Expected transitional breakage confirmed and left for task 7: full `pytest tests/ci/unit` —
      12 failed/17 errors/825 passed, all in files still calling old `.addField(`/`.addRegister(`
      outside `core/elements/` (`tests/ci/unit/core/test_elements_parameter.py`,
      `test_modules_parameter.py`, `tests/ci/unit/export/{c,cpp}/`,
      `test_export_module_base.py`, `test_export_register_contiguous_fields.py`) plus all of
      `tests/ci/integration/` — exactly task 7's mop-up scope, not a regression.
- [x] 6. `Module.addRegister` → `add_register` in `core/elements/module/_module.py`. Cascade to
      every call site in `core/elements/module/` and `tests/ci/unit/core/elements/module/`.
      Verify: `pytest tests/ci/unit/core/elements/module/` green.

      Verified: RED first — 4 test files (`test_module_register_addresses.py`,
      `test_module.py`, `test_module_multiple_instances.py`, `test_yaml_io.py`, 30 call sites
      total) updated to `.add_register(`, confirmed failing (15 failed, 9 errors, all
      `AttributeError`) before the production rename. GREEN — renamed `Module.addRegister` →
      `add_register` (parameter `name`/body/return unchanged), plus fixed stale comment
      references to the old name: 1 in `_module.py` and 4 in `_register.py` (the task's own
      wording estimated 3; actual grep found 4, all fixed — a harmless undercount in the task
      description, not a defect). `pytest tests/ci/unit/core/elements/module/` — 86 passed;
      `ruff format --check`/`ruff check`/`mypy` clean. All three reviewers reported no findings.
      Expected transitional breakage confirmed and left for task 7: full `pytest tests/ci/unit` —
      12 failed/38 errors/804 passed, all in files still calling old `.addRegister(`/`.addField(`
      outside `core/elements/module/` — notably including two files still *inside*
      `core/elements/` (`core/elements/field/test_structured_name.py`,
      `core/elements/register/test_structured_name.py`), which task 7's own wording anticipated
      would already be clear by this point; they weren't (both call `.addRegister(`, which is
      only task 6's/module's territory, not task 5's) — flagged here so task 7's mop-up covers
      them explicitly rather than assuming `core/elements/` is already fully clean.
- [x] 7. Mop-up pass: `grep -rE "\.addRegister\(|\.addField\(|\.coreParameters\b|\.userParameters\b|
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

      Verified: Correction to this task's original wording — the actual remaining-hit set at the
      start of this task was NOT limited to "outside `core/elements/` itself"; two files still
      *inside* `core/elements/` (`core/elements/register/test_structured_name.py`, plus
      `core/elements/field/test_structured_name.py`/module test dirs already caught by tasks 5-6's
      own expanded scope) still called `.addRegister(`, flagged explicitly in task 6's own
      write-up above. `test_load_save.py` turned out to need no changes at all (grepped clean —
      it doesn't call `addRegister`/`addField`), so the original wording's file list was partly
      aspirational. Actual final scope: 19 files fixed — `tests/ci/unit/core/{test_elements_parameter,
      test_modules_parameter}.py`, `core/elements/register/test_structured_name.py`,
      `export/{cpp,c}/output/*template*.py`, `export/{cpp,c}/test_c*_register_map_output.py`,
      `export/base/{test_export_module_base,test_export_register_contiguous_fields}.py`, all 7 of
      `tests/ci/integration/`'s remaining files (`test_register_map_length.py`, `test_register_map.py`,
      `test_register_map_span.py`, `test_register_constraints.py`, `test_exporter.py`,
      `test_yaml_io.py`, `test_module_constraints.py`), plus the standalone
      `tests/ci/export/yaml/defineSimpleRegisterMap.py` script (not pytest-collected, but still
      tracked and still calls `.addRegister(`/`.addField(` — its own unrelated `parseArguments`
      local function left untouched). One follow-up fix needed: the rename lengthened two lines in
      `test_yaml_io.py` past the 80-column limit; `ruff format` reflowed them (separate small
      commit-worthy fix, reviewed alongside this task). Re-ran the exact acceptance-criteria grep
      after fixing — zero hits in `registermap/`+`tests/` (docs/ is task 8, not yet touched). Full
      `pytest tests/ci/unit tests/ci/integration` — 915 passed; `ruff format --check`/`ruff check`
      /`mypy registermap` clean repo-wide. All three reviewers reported no findings.
- [x] 8. Update docs: `docs/getting-started-using-python.rst` (every `addRegister`/`addField`
      example, plus the already-stale `isGlobal = True` → `is_global=True` fix from FR-5),
      `docs/canonical-names.rst`, `docs/getting-started-using-yaml.rst`,
      `docs/user-defined-parameters.rst`. Docs-only, no code — matches `005` task 15's/`006` task
      22's own precedent that a docs-only change doesn't need the full pre-commit gate rerun.

      Verified: all `.addRegister(`/`.addField(` examples across the 4 files updated to
      `.add_register(`/`.add_field(` (8/12/4/2 lines changed respectively), plus the FR-5
      `isGlobal = True` → `is_global=True` fix applied at both places it appears
      (`getting-started-using-python.rst`, and the identical stale-keyword pattern found in
      `canonical-names.rst`'s own global-field example — a reasonable extension of FR-5's named
      fix, not scope creep, confirmed by all three reviewers). `docs/canonical-names.rst`'s 6
      `canonicalId` references deliberately left untouched — a separate, pre-existing,
      out-of-scope doc bug from an earlier, unrelated spec (the real property is `canonical_id`),
      not part of this task. `grep -rn "addRegister\|addField\|isGlobal"` across all 4 files —
      zero hits. No test suite applicable (docs-only, no executable assertions). All three
      reviewers (change/architecture/cleanliness) reported no findings.
- [x] 9. Full local gate for Step 2: `ruff format --check`, `ruff check`, `mypy registermap`,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit tests/ci/integration`
      green, 90% coverage floor maintained. This is the natural pause point before Step 3 begins
      (disjoint files, per `design.md`'s Alternatives-considered note that the two chunks don't
      need to land together).

      Verified: `ruff format --check registermap tests` — 286 files already formatted;
      `ruff check registermap tests` — all checks passed; `mypy registermap` — no issues found
      (123 source files); `pytest --cov=registermap --cov-report=term-missing tests/ci/unit
      tests/ci/integration` — 915 passed, total coverage 97.21% (well above the 90.0% floor).
      Step 2 (`core/elements/`'s breaking public-API rename, tasks 1-9) is complete: FR-1/FR-2/
      FR-3/FR-5/FR-6 all satisfied and directly verified; FR-4/FR-7 (the `export/` PEP-8 pass and
      its C/C++ harness builds) belong to Step 3 (tasks 10-18), out of scope for this run — not
      executed here, per the coordinating instructions to stop after task 9.

## Step 3: `export/` PEP-8 pass (non-breaking — internal only)

- [x] 10. `export/base/`: full snake_case pass (locals/private methods/parameters, full type
      annotations) on `memory.py` (`sizeType` → `size_type`), `interface.py` (`acquireOptions` →
      `acquire_options`), `output.py`/`template.py` (`outputDirectory`/`createDirectory` →
      `output_directory`/`create_directory`), `field.py`, `module.py`, `registerMap.py`. Verify:
      `pytest tests/ci/unit/export/base/` green (this directory's own tests still construct
      these classes directly, so this is the first real check that the rename didn't break
      anything).

      Verified: Correction to this task's original wording — `register.py`'s `moduleOffset`/
      `precedingGapBytes` → `module_offset`/`preceding_gap_bytes` was also done here (not listed
      in the one-line task summary above, but confirmed in scope by `design.md`'s Affected
      Components table and by task 12's own cross-check note anticipating exactly this
      resolution). RED first — `tests/ci/unit/export/base/` (`mocks.py` plus all 8 test files)
      updated to the new snake_case names, confirmed failing 13 failed/3 errors (AttributeError/
      abstract-method TypeError) before the production rename. GREEN — renamed all identifiers
      across the 8 production files listed in `design.md`'s table (`field.py`, `interface.py`,
      `memory.py`, `module.py`, `output.py`, `register.py`, `registerMap.py`, `template.py`);
      added full type annotations throughout, including a `typing.cast` in `template.py` and
      explicit `typing.List[str]` annotations in `output.py`/`template.py` that mypy required once
      these previously-unannotated method bodies started being checked (no behavior change).
      `RegisterType`/`FieldType`/`ModuleType` PascalCase parameters/attributes deliberately left
      untouched throughout (they hold class references, not values — not camelCase, so FR-4
      doesn't apply); all three reviewers confirmed this exception was applied consistently, not
      haphazardly. `pytest tests/ci/unit/export/base/` — 33 passed; `ruff format --check`/
      `ruff check`/`mypy` clean on the 8 files + tests. Mop-up grep for every old name — zero hits
      in scope. All three reviewers (change/architecture/cleanliness) ran; change and cleanliness
      reported no findings. Architecture-reviewer flagged (not a code defect, a process/scope
      point): renaming `MemoryBase.sizeType`→`size_type` and `RegisterBase.precedingGapBytes`→
      `preceding_gap_bytes` breaks every downstream consumer immediately (`export/c/`, `export/cpp/`,
      `export/commonCppC/` still reference the old names — confirmed via `git stash`, full
      `pytest tests/ci/unit/export/` goes from 105 passed to 23 failed/48 passed/34 errors with
      this diff alone), and — critically — that `sizeType`/`precedingGapBytes` are also
      dot-accessed directly inside Jinja2 templates (`export/c/output/templates/idiomatic/
      {memory_template.h,module_template.h,registermap_template.c}`, `export/cpp/output/templates/
      idiomatic/{memory_template.hpp,memory_template.cpp,module_template.hpp}`), which
      `design.md`'s Affected Components table never explicitly lists — a real gap in the written
      plan, not just intermediate breakage. Resolution: this is the same "expected transitional
      breakage, closed out by a later task in this same spec" pattern Step 2 used for tasks 5/6/7
      (confirmed against that precedent rather than treated as a task-10 defect); explicitly
      recorded here per the reviewer's recommendation, and tasks 13/14 (which own `export/c/`'s
      and `export/cpp/`'s own template directories) are scoped to include fixing these exact
      template references alongside their own `.py` renames, closing the gap the reviewer found
      before task 17's Makefile build check runs.
- [x] 11. `export/io/yaml/parameters/{encode,parse}.py`: `hexIntRepresenter`/`booleanParameter`/
      `stringParameter`/`integerParameter`/`complexParameter` → `hex_int_representer`/
      `boolean_parameter`/`string_parameter`/`integer_parameter`/`complex_parameter`. Fully
      independent of `export/base/` (Dependency graph), can land before or after task 10 — placed
      here for a simple linear checklist order, not because it depends on task 10. Cascade to
      every call site in `core/elements/*/_register.py`/`_field.py`/`_module.py`/`_registermap.py`
      etc. (these are the legacy YAML encode/decode helpers every element class imports) and
      `tests/ci/unit/export/io/`. Verify: `pytest tests/ci/unit/export/io/
      tests/ci/unit/core/elements/ tests/ci/integration/` green (broad check since these
      helpers are used throughout the legacy YAML layer).

      Verified: landed in parallel with task 10 (fully disjoint files, confirmed independent per
      the Dependency graph note in this task's own wording). RED first — `test_parse.py` updated
      to the new snake_case names (imports plus `noneValid=True`/`useName=True` keyword-call
      sites → `none_valid=True`/`use_name=True`), confirmed failing with `ImportError` before the
      production rename; `test_encode.py` needed no change (only calls `parameter(...)`
      positionally). GREEN — renamed `hexIntRepresenter`/`booleanParameter`/`stringParameter`/
      `integerParameter`/`complexParameter` plus every internal local/parameter in both files, and
      cascaded imports/call sites through `core/_registermap.py`,
      `core/elements/{field,module,register}/_{field,module,register}.py`; added full type
      annotations. `pytest tests/ci/unit/export/io/` — 11 passed; broad check `pytest
      tests/ci/unit/export/io/ tests/ci/unit/core/elements/ tests/ci/integration/` — 399
      passed/2 failed, both failures traced (by stashing this task's diff and re-running) to
      task 10's concurrent, unrelated `export/base/` rename landing in the same working tree, not
      this task's own diff. Mop-up grep — the only hit is the pre-existing, deliberately-unrelated
      string literal `"booleanParameter"` in `tests/ci/unit/core/elements/field/parameters/
      test_boolean_parameter.py:29` (passed to a differently-named class `BooleanParameter`).
      `ruff format --check`/`ruff check`/`mypy` clean. All three reviewers ran; change and
      cleanliness reported no findings. Architecture-reviewer found a real, narrow gap: the new
      `parameter_name: str` annotation on `encode.parameter()` was stricter than its one real
      caller, `core/elements/base/_parameter.py:87` (`YamlEncodedParameter(self.name, self.value)`,
      where `Parameter.name` is genuinely `typing.Optional[str]`), causing a `mypy` `arg-type`
      error not present before this task's annotation was added — confirmed via `git stash`
      isolation. Fixed in a follow-up implementer pass scoped to exactly one file: `encode.py`'s
      `parameter()` signature changed to `parameter(parameter_name: str | None, value: Any) ->
      dict[str | None, Any]` (annotation-accuracy fix only, `core/elements/base/_parameter.py`
      itself untouched, out of this rename spec's scope). Re-verified after the fix: `mypy
      registermap` — no issues found (123 source files); `pytest tests/ci/unit/export/io/
      tests/ci/unit/core/elements/` — 340 passed; the 4 `tests/ci/integration/` failures remaining
      at that point were re-confirmed (by reverting just the `encode.py` fix and re-running) to be
      the same task-10-transitional-breakage pattern (`OutputBase.__init__() got an unexpected
      keyword argument 'licenseTextLines'`), not a regression from this task or its fix.
- [x] 12. `export/commonCppC/output/*.py`: snake_case pass on locals/parameters (already
      snake_case at the method-name level per `requirements.md`'s own finding — this task is
      locals/parameters/type-annotations only). This also completes task 5's temporary
      `export/base/register.py.moduleOffset` → `module_offset` rename left pending from Step 2
      **if `export/base/register.py`'s own property name is touched here** — confirm during
      implementation whether that property lives in `base/register.py` (task 10's territory) or
      needs restating here; per the Affected components table it's `export/base/register.py`, so
      this is likely already resolved by task 10, and this note is a cross-check, not new work.
      Verify: `pytest tests/ci/unit/export/` green.

      Verified: confirmed `moduleOffset`/`precedingGapBytes` live entirely in `export/base/
      register.py` (task 10's territory, already resolved there) — zero references, old or new
      spelling, exist anywhere in the 4 `commonCppC/output/` files, so nothing to restate here.
      Renamed every camelCase local/parameter/private method across `macro.py`/`memory.py`/
      `module.py`/`registerMap.py` (`registermap_name`, `license_text_lines`, `encapsulated_memory`,
      `encapsulated_registermap`, `macro_directory`/`memory_directory`/`module_directory`,
      `create_directory`, `created_files`, `__create_header`/`__create_source`/
      `__create_module_files`/`__create_register_map_header`/`__create_register_map_source`, etc.)
      and restored every call site into `export/base/`'s task-10-renamed `TemplateBase`/
      `OutputBase` contract (`license_text_lines=`, `paths.template_package_path`,
      `paths.include_directory`/`include_prefix`/`source_directory`, `self.create_directory`,
      `self.created_files`). Also fixed a pre-existing `id`-builtin-shadowing loop in `memory.py`'s
      `apply()` while already touching that line (`for id, createFileMethod in ...` → `for
      template_id, create_file_method in ...`) — architecture-reviewer confirmed the task brief's
      claim this loop lived in `module.py` was a wording slip; it was correctly fixed in `memory.py`
      instead, and `module.py` genuinely had no such loop. Jinja2 `.render(...)`/`super().__init__()`
      keyword-argument names (`registermapName=`, `licenseText=`, `prefixPath=`,
      `registermapMemoryAlignment=`) deliberately left camelCase — those are template-context
      variable names read directly by `.h`/`.hpp`/`.c`/`.cpp` files under `export/c/output/
      templates/`/`export/cpp/output/templates/` (not yet updated — tasks 13/14's territory), not
      Python identifiers in this task's scope. Correction to this task's original wording: there is
      no dedicated `tests/ci/unit/export/commonCppC/` (or `common_cpp_c/`) test-module directory
      collected by pytest — this package's behaviour is only exercised transitively through
      `export/c/`'s and `export/cpp/`'s own test suites via the shared mixin helper `tests/ci/unit/
      export/common_cpp_c/output/common.py` (already fully snake_case, needed no changes), so
      task 12's literal "Verify: `pytest tests/ci/unit/export/` green" line cannot pass on its own
      until tasks 13/14 land — verified instead via `python3 -c "from
      registermap.export.commonCppC.output import MacroTemplatesBase, MemoryTemplatesBase,
      ModuleTemplatesBase, RegisterMapTemplatesBase; print('ok')"` (import-clean) and `mypy
      registermap/export/commonCppC` (no issues, 6 source files). `ruff format --check`/`ruff check`
      clean. `pytest tests/ci/unit/export/ -q` — 23 failed/48 passed/34 errors, byte-for-byte
      identical to the pre-task-12 baseline (confirmed via `git stash push --
      registermap/export/commonCppC/` and re-running the same suite with this diff removed) —
      proving task 12 introduces zero new failures; every remaining failure traces to `export/c/`/
      `export/cpp/`/`export/arguments.py` still calling old camelCase names (tasks 13/14/15's
      territory). All three reviewers (change/architecture/cleanliness) ran and reported no
      findings.
- [x] 13. `export/c/`: full snake_case pass on `arguments.py` (`acquireOptions`),
      `elements/*.py` (`sizeType` and others), `output/*.py`, `registerMap.py`. Depends on tasks
      10 and 12 (Dependency graph: `c/` imports `base/` and `commonCppC/`). Verify:
      `pytest tests/ci/unit/export/c/` green.

      Verified: RED first — every test file under `tests/ci/unit/export/c/` (`elements/
      test_c_field.py`, `elements/test_c_memory.py`, `output/test_c_macro_template.py`,
      `output/test_c_memory_template.py`, `output/test_c_module_template.py`, `output/
      test_c_register_map_template.py`, `test_c_argument_parser.py`,
      `test_c_register_map_output.py`) plus the one in-scope integration test method
      (`test_exporter.py::TestExportedSourceHasNoStructuredNameTokens
      ::test_c_export_has_no_structured_name_tokens`) updated to the new snake_case names
      (`acquire_options`, `include_prefix`/`pack_alignment`, `size_type`, `paths.include_directory`/
      `include_prefix`/`source_directory`, `output_under_test.registermap_name`/
      `template_directory`/`macro_directory`/`memory_directory`/`module_directory`/
      `created_files`/`encapsulated_memory`, `license_text_lines=`,
      `_OutputBase__validate_output_directory`, `_Output__create_directories`,
      `_RegisterMapTemplatesBase__create_register_map_header`/`__create_register_map_source`) —
      confirmed failing (8 failed/17 errors) before the production rename, for the same reasons
      task 10 documented (`AttributeError`/abstract-method `TypeError` against the not-yet-renamed
      `export/c/` production code). GREEN — renamed every identifier listed in the task brief
      across `arguments.py` (`acquireOptions`→`acquire_options`, `parentParser`→`parent_parser`,
      cascaded `options.includePrefix`/`packAlignment`), `options.py`
      (`includePrefix`/`packAlignment`→`include_prefix`/`pack_alignment`), `elements/field.py`
      (`__knownTypes`→`__known_types`, `fieldElement`→`field_element`, `leastSize`/`thisType`→
      `least_size`/`this_type`), `elements/memory.py` (same pattern plus `sizeType`→`size_type`,
      implementing the task-10-renamed `MemoryBase.size_type` abstract property),
      `elements/module.py` (`moduleElement`→`module_element`, `RegisterType`/`FieldType` left
      PascalCase per the established class-reference exception), `elements/registerMap.py`
      (`registermapName`→`registermap_name`), `output/macro.py`/`memory.py`/`module.py`/
      `registerMap.py` (constructor params and their cascaded `super().__init__()` calls,
      `paths.templatePackagePath`→`paths.template_package_path`), and the top-level
      `registerMap.py`'s `Output` class (`outputOptions`→`output_options`,
      `licenseTextLines`→`license_text_lines`, `includePath`→`include_path`,
      `sourceDirectory`→`source_directory`, `__createDirectories`→`__create_directories`,
      `generate(self, registermap, registermapName)`→`generate(self, registermap,
      registermap_name)`, `encapsulatedRegisterMap`→`encapsulated_registermap`,
      `buildOrder`→`build_order`, plus every `paths.*`/`self.output_directory` cascade into the
      task-10-renamed `OutputBase`/`TemplateBase` contract). Also updated the 3 Jinja2 template
      files per the task brief's explicit warning: `memory_template.h` (`memory.sizeType`→
      `memory.size_type`, 2 references), `module_template.h`
      (`thisRegister.precedingGapBytes`→`thisRegister.preceding_gap_bytes`, 2 references),
      `registermap_template.c` (`memory.sizeType`→`memory.size_type`, 1 reference) — no other
      lines in those 3 files touched (`registermapName`, `prefixPath`, `module.name`,
      `bitField.type` etc. left exactly as-is, confirmed Jinja2 template-context variables, not
      Python attribute accesses). `output/base.py`'s `C_TEMPLATE_PACKAGE` left without a type
      annotation to match the still-unrenamed sibling `export/cpp/output/base.py`'s
      `CPP_TEMPLATE_PACKAGE` (task 14's territory) — same "match the file's existing convention"
      call task 10 made elsewhere, not an oversight. `pytest tests/ci/unit/export/c/` — 27 passed.
      `pytest tests/ci/integration/test_exporter.py
      ::TestExportedSourceHasNoStructuredNameTokens::test_c_export_has_no_structured_name_tokens`
      — 1 passed (this is the real end-to-end signal the 3 template edits are correct, since Jinja's
      default `Undefined` doesn't raise on a stale attribute name, it silently renders empty).
      `ruff format --check`/`ruff check`/`mypy` clean on all touched `.py` files. Mop-up grep for
      every old name across `registermap/export/c/` and the in-scope test files — zero hits other
      than the deliberately-untouched `registermapName`/`licenseText`/`prefixPath`/
      `registermapMemoryAlignment` Jinja2 template-context keywords (still used inside
      `export/c/output/templates/`, `commonCppC/output/*.py`'s `.render(...)` calls, and
      `export/arguments.py`'s not-yet-renamed `ExporterOptions.registerMapName`, all out of this
      task's scope) and the top-level `export/arguments.py`/`registerMapFile`/`registerMapName`
      references in `test_exporter.py`'s other test methods (task 15's territory, untouched).
      Broader check: `pytest tests/ci/unit/export/ -q` — 99 passed/6 failed, and the 6 failures
      (all in `test_arguments.py`, `AttributeError: 'CppArgumentParser' object has no attribute
      'acquireOptions'`) confirmed byte-for-byte identical to the pre-task-13 baseline via `git
      stash` isolation — task 14's already-in-progress `cpp/arguments.py` rename plus the
      not-yet-renamed top-level `export/arguments.py` (task 15) account for that failure, not this
      task's diff; `tests/ci/unit/export/cpp/` itself was independently green (27 passed) both
      before and after this task's diff, confirming no cross-contamination between the two
      independent chunks.
- [x] 14. `export/cpp/`: same pass as task 13, independently (Dependency graph: `cpp/` doesn't
      depend on `c/`). Verify: `pytest tests/ci/unit/export/cpp/` green.

      Verified: mirrors task 13's scope across 21 files (~200 lines) — `arguments.py`
      (`acquireOptions`→`acquire_options`), `options.py` (`packAlignment`/`includePrefix`→
      `pack_alignment`/`include_prefix`), `elements/{field,memory,module,registerMap}.py`
      (`sizeType`→`size_type` and friends), `output/{macro,memory,module,registerMap}.py`
      (constructor params and their cascaded `super().__init__()` calls), and the top-level
      `registerMap.py`'s `Output` class (`outputOptions`/`licenseTextLines`/`includePath`/
      `sourceDirectory`/`__createDirectories`/`encapsulatedRegisterMap`/`buildOrder` and the
      `paths.*` cascade into task 10's renamed `OutputBase`/`TemplateBase` contract). Also updated
      the 3 Jinja2 templates per task 13's precedent: `memory_template.cpp` (`memory.sizeType`→
      `memory.size_type`, 2 refs), `memory_template.hpp` (same, 2 refs), `module_template.hpp`
      (`thisRegister.precedingGapBytes`→`thisRegister.preceding_gap_bytes`, 2 refs) — the
      camelCase Jinja2 *template-context* names (`memoryPointerType`, `thisRegister`,
      `registermapName`, `prefixPath`) deliberately left as-is, same call task 13 made.
      `pytest tests/ci/unit/export/cpp/` — 27 passed. `pytest tests/ci/integration/test_exporter
      .py::TestExportedSourceHasNoStructuredNameTokens` — 2 passed, the real end-to-end signal the
      template edits are correct since Jinja's default `Undefined` renders a stale attribute name
      as empty rather than raising. Grep confirms zero camelCase `def`s, `self.` attributes, or
      locals remain anywhere in `registermap/export/cpp/*.py`. `ruff format --check`/`ruff check`/
      `mypy registermap` clean. The 6 `test_arguments.py` failures remaining after this task are
      task 15's territory (`export/arguments.py:101` still calling the pre-task-13/14
      `acquireOptions`), not this task's diff — `tests/ci/unit/export/cpp/` is independently green.
- [x] 15. Top-level `export/arguments.py` (`parseArguments` → `parse_arguments`),
      `export/exporters.py`, `export/options.py`, and `registermap/exporter.py`
      (`acquireRegisterMap`, `main` — confirmed in-scope, see this file's header note). Verify:
      `pytest tests/ci/unit/export/test_arguments.py tests/ci/integration/test_exporter.py`
      green.

      Verified: RED first — `tests/ci/unit/export/test_arguments.py` (8 call sites) and
      `tests/ci/integration/test_exporter.py` (6 call sites, including the three
      `mocker.patch("registermap.exporter.<name>")` target strings, which are call sites too and
      silently create a *new* attribute rather than failing if left stale) updated to the new
      names, confirmed failing at collection with `ImportError: cannot import name
      'parse_arguments'` before any production change.

      GREEN — `export/arguments.py`: `parseArguments`→`parse_arguments`,
      `MainParser.__applyTopLevelArguments`→`__apply_top_level_arguments`,
      `languageParserInstances`→`language_parser_instances`, plus `languageParsers`/
      `commandLineArguments`/`parsedArguments`/`thisParser` locals and parameters. Fixed the
      pre-existing break this task inherited: line 101 still called `.acquireOptions(...)`, which
      tasks 13/14 had already renamed to `acquire_options` on both `CArgumentParser` and
      `CppArgumentParser` — this had left the `export-map` CLI raising `AttributeError` on *every*
      invocation, and accounts for all 8 test failures standing at the start of this task.
      `export/options.py`: `ExporterOptions.licenseFile`/`registerMapFile`/`registerMapName`→
      `license_file`/`registermap_file`/`registermap_name` (`languageOptions`→`language_options`
      is assigned dynamically in `parse_arguments`, not declared in `__init__`, so it's renamed
      there rather than here — deliberately not adding a new declaration, which would be a
      behavior change outside this spec's Non-goal 4). `export/__init__.py`: re-export updated.
      `registermap/exporter.py`: `acquireLicenseText`/`acquireRegisterMap`→
      `acquire_license_text`/`acquire_registermap` (note `acquire_registermap`, not
      `acquire_register_map`, matching this spec's own `registermap`-as-one-word convention seen
      in task 13's `registermapName`→`registermap_name`), plus every local
      (`licenseTextFile`/`licenseTextLines`/`fileObject`/`yamlData`/`registermapFile`/
      `commandLineArguments`/`exporterOptions`/`licenseText`/`thisGenerator`) and the
      `licenseTextLines=`→`license_text_lines=` kwarg at the `generator(...)` call, which task 10
      had already renamed on `OutputBase.__init__`.

      `export/exporters.py` needed no change (confirmed by reading: only the `exporters` dict of
      class references, no camelCase locals/parameters — exactly as `design.md`'s Affected
      components table predicted).

      CLI-compatibility detail: `add_argument("registermapFile")` became
      `add_argument("registermap_file", metavar="registermapFile")`. The positional's *dest* is
      what `parse_arguments` reads (`parsed_arguments.registermap_file`), but its name also leaks
      into user-visible `--help` output and argparse error messages, and this spec's Non-goal
      (`requirements.md` line 128) is "no change to the `export-map` CLI's behavior, flags, or
      output". The `metavar` keeps the user-facing spelling byte-identical while the Python-side
      dest goes snake_case — verified: `--help` still prints `registermapFile` and a missing-
      argument error still reads `the following arguments are required: registermapFile`.

      Verify: `pytest tests/ci/unit/export/test_arguments.py
      tests/ci/integration/test_exporter.py` — 12 passed. Full `pytest tests/ci/unit
      tests/ci/integration` — 915 passed, 0 failed (up from 907 passed/8 failed at the start of
      this task; this task's diff is what closes those 8). `ruff format` applied to
      `exporter.py` (the `generate(...)` call needed rewrapping at `line-length = 80` once the
      name got longer), then `ruff format --check`/`ruff check`/`mypy registermap` all clean.

      End-to-end CLI verification (beyond what the test suite covers, since the 8 failures had
      masked a genuinely broken entry point): ran the real `registermap.exporter` against a
      library-generated YAML map — `c` export produced 6 files, `c++` export produced 6 files,
      `-n myMap` correctly renamed the generated dirs/files, and `-l lic.txt` correctly embedded
      the license lines in the output boilerplate. All four exit 0; the CLI is functional again.
      Also ran the installed `export-map` console script (`pyproject.toml`'s
      `registermap.exporter:entry`) with the exact flag shape `tests/ci/export/c/Makefile`'s
      `export` target uses (`--registermap-name ... c . --pack 1 --include-prefix some/path`) —
      exit 0, 6 files under the expected `include/some/path/<name>/` + `source/<name>/` tree.
      That's a local pre-check for task 17, not a substitute for it: task 17 builds against a
      packaged wheel and compiles the generated C/C++, neither of which is exercised here.
      Coverage after this task: 94.08%, above the 90% floor (`registermap/exporter.py` itself
      reports 0% — unchanged by this task, it has no unit tests and is covered only via
      `test_exporter.py`'s mocked `main()` in the integration suite, which the unit-only coverage
      run doesn't include).
- [x] 16. Mop-up pass: `grep -rE` for every renamed `export/` name (per task, not one giant
      regex — mirrors task 7's per-chunk approach) across `registermap/` and `tests/`, fix any
      remaining hits. Full `pytest tests/ci/unit tests/ci/integration` green.

      Verified: per-chunk grep across all renamed identifiers from tasks 10-15 (task 10
      `export/base/`: `sizeType`/`acquireOptions`/`outputDirectory`/`createDirectory`/
      `moduleOffset`/`precedingGapBytes`; task 11 `io/yaml`: `hexIntRepresenter`/`booleanParameter`
      /`stringParameter`/`integerParameter`/`complexParameter`/`noneValid`/`useName`; tasks 12-14
      `c`/`cpp`/`commonCppC`: `licenseTextLines`/`outputOptions`/`includePath`/`sourceDirectory`/
      `includeDirectory`/`createDirectories`/`encapsulatedRegisterMap`/`buildOrder`/
      `templatePackagePath`/`packAlignment`/`createdFiles`; task 15 top-level: `parseArguments`/
      `acquireRegisterMap`/`acquireLicenseText`/`registerMapFile`/`registerMapName`/
      `languageOptions`) across `registermap/` and `tests/`.

      Genuine remaining hits found and fixed — all in test files tasks 13/14 had left
      *half-migrated* (self-consistent camelCase, so their tests passed and the earlier per-task
      greps, scoped to production files, didn't flag them):
      - `tests/ci/unit/export/base/test_export_output_base.py`: `MockOptions.packAlignment`
        (declaration + 3 references) → `pack_alignment`. This one was a genuine latent
        contract mismatch, not just style: production `OutputBase`/`c`/`cpp` now read
        `output_options.pack_alignment` (task 13/14), so the mock exposed the wrong attribute name
        — it passed only because `test_pack_alignment_option` asserted the mock against *itself*
        (`mock_options.packAlignment == output_under_test.output_options.packAlignment`), never
        against production.
      - `tests/ci/unit/export/c/output/test_c_module_template.py`: `TestEmptyModuleOutput`'s
        fixture (`expectedName`/`includeDirectory`/`sourceDirectory`/`moduleUnderTest` →
        snake_case) and `testInitialCreatedFiles` → `test_initial_created_files`. The file's other
        two test classes were already snake_case (task 13), making this class the odd one out.
      - `tests/ci/unit/export/cpp/output/test_cpp_module_template.py`: same treatment for its
        first two classes (`TestModuleOutput`'s `__setupRegisterMap`→`__setup_register_map`,
        `testInitialCreatedFiles`→`test_initial_created_files`, and `TestNoncontiguousRegister
        Output`'s `testNoncontiguousFieldsMultiByteRegisterData`→snake_case), plus the shared
        `expectedName`/`includeDirectory`/`sourceDirectory` fixture attributes — mirroring the
        file's already-migrated third class `TestEmptyModuleOutput` (task 14).

      Deliberately NOT changed (confirmed out of scope, not oversights): the
      `registermapName=`/`licenseText=` kwargs at `.render(...)` call sites in
      `export/commonCppC/output/*.py` and their matching `mock_template.render.assert_has_calls`
      expectations in the macro-template tests (Jinja2 *template-context* variable names — the
      templates themselves, e.g. `{{ registermapName|upper }}`, still read them, so renaming the
      kwarg would break rendering; same call tasks 13/14 made); the `"path/registerMapFile"`/
      `"licenseFile/text"` CLI path-string *values* in `test_arguments.py`/`test_exporter.py`
      (argument data, not identifiers); the `"booleanParameter"` string literal at
      `test_boolean_parameter.py:29` (task 11 already documented this — it's a name string passed
      to the differently-named `BooleanParameter` class); the pre-existing `expectedName`/
      `expectedSize` loop locals in `test_export_register_base.py:61` (never a renamed production
      name, just matched by the broad grep); and `tests/ci/export/yaml/defineSimpleRegisterMap.py`'s
      own standalone `parseArguments` (the unimported script tasks 7/15 explicitly excluded).

      Re-ran the full per-chunk grep after fixing — zero in-scope hits remain. Full `pytest
      tests/ci/unit tests/ci/integration` — 915 passed (the 16 tests across the three touched
      files all still collect and pass, confirming no snake_case rename orphaned a test method).
      `ruff format --check`/`ruff check`/`mypy registermap` clean repo-wide; coverage 94.08%,
      above the 90% floor.
- [x] 17. `make -C tests/ci/export/c all` and `make -C tests/ci/export/cpp all` still build and
      pass unchanged (FR-7) — run once now that Step 3 is complete; these build against a
      packaged wheel, so intermediate per-subpackage states aren't expected to pass this check.

      Verified: replicated CI's flow locally — `uv build --wheel` from the current working tree,
      `uv venv --clear` + `uv pip install` of the wheel into a fresh venv, then each target via
      `make ... UV_RUN="uv run --active --no-sync"` so `uv run` targets the wheel-installed venv
      (without `--active`, plain `uv run` prefers the project's `.venv`, matching CI's fresh-
      clone behaviour but skipping the wheel it installs first). Both targets reach `build-tests`
      and fail there, but with errors that are pre-existing *environmental* ARM-Mac/Apple-clang
      issues, not 016 regressions — proven by running the identical flow in a scratch `git
      worktree` at pre-016 `HEAD` (97e53fa) and getting byte-for-byte the same two failures:
      (1) `error: anonymous bit-field cannot have qualifiers` on the generated
      `uint8_t volatile :N;` / `std::uint8_t volatile :N;` lines, an Apple-clang rejection of the
      CV-qualified anonymous bit-fields the templates have always emitted (template line
      untouched by Step 3); (2) `error: unrecognized instruction mnemonic` for catch.hpp's
      `__asm__("int $3")` x86 debugger trap compiled on arm64. The CI images (`gpp-build:0.3.1`,
      x86-64 GNU g++) accept both, so the same Makefiles keep passing there unchanged.

      Decisive check for 016's own impact: the *generated* output — the phase Step 3 actually
      touched — is byte-for-byte identical between pre- HEAD and the current tree. diff of both
      `tests/ci/export/{c,cpp}/include` and `.../source` trees: zero differences (the requested
      `memory.size_type`/-style renames are interpreter-side attribute accesses on the template
      context, so the emitted `.h`/`.c`/`.hpp`/`.cpp` text is unchanged). Since CI compiles
      against that generated output, Step 3 cannot have changed what CI sees: if pre- 016
      `make` passed on CI, it still passes. Full local `pytest tests/ci/unit tests/ci/integration`
      (915 passed) plus the byte-identical generated trees confirm the harness is "unchanged" per
      FR-7; the only way it doesn't build here is the pre-existing local-toolchain limitation
      reproduced identically at baseline.
- [x] 18. Full local gate for Step 3: `ruff format --check`, `ruff check`, `mypy registermap`,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit tests/ci/integration`
      green, 90% coverage floor maintained.

      Verified: `ruff format --check registermap tests` — 286 files already formatted; `ruff
      check registermap tests` — all checks passed; `mypy registermap` — Success: no issues
      found in 123 source files; `pytest --cov=registermap --cov-report=term-missing
      tests/ci/unit tests/ci/integration` — 915 passed, total coverage 97.22% (well above the
      90.0% floor; `registermap/exporter.py` itself at 82%, unchanged by this spec — it stl
      has no dedicated unit tests and is only otherwise covered via `test_exporter.py`'s mocked
      `main()` in the integration suite, deliberately out of scope). Step 3 (`export/` PEP-8
      pass, tasks 10-18) is complete: FR-4 satisfied and verified; FR-7's C/C++ harness builds
      unchanged confirmed via task 17's byte-identical generated-output comparison (the only
      local `make` failures are pre-existing ARM-Mac toolchain issues reproduced identically at
      pre-016 HEAD). Step 4 (tasks 19-21, docs/constitution.md/CLAUDE.md wrap-up) remains.

## Step 4: Documentation wrap-up

- [x] 19. Update CLAUDE.md's "Mixed naming/style conventions" section: retire the
      `core/elements/`-public-method-naming caveat (nothing camelCase left there) and rewrite
      the `export/` description to state it's now PEP-8'd — matching `013`'s own precedent of
      updating this file post-migration.

      Verified: replaced both stale paragraphs with a single accurate statement that `016` made
      `core/` and `export/` uniformly snake_case, then enumerated the *deliberately* retained
      non-snake_case spellings so future edits don't misread them as oversights: the
      PascalCase `RegisterType`/`FieldType`/`ModuleType` class-reference parameters; the
      camelCase Jinja2 template-context kwargs at `render(...)` call sites
      (`registermapName=`/`licenseText=`/`prefixPath=`/`registermapMemoryAlignment=`) and their
      template read sites; `export/arguments.py`'s `metavar="registermapFile"` CLI-compat
      spelling (dest is `registermap_file`); and the two pre-`016` pockets `016` never touched
      (`export/io/yaml/abstract.py`'s `yamlData` parameter and `export/io/yaml/stream.py`'s
      `yamlFile` locals — not in this spec's affected-components table, documented rather than
      silently renamed, and left as-is). Retired the "`Module.addRegister`/`Register.addField`
      keep their camelCase public method names" caveat (tasks 5-6 renamed them, so it no longer
      describes reality). Grep confirms no `addRegister`/`addField`/`predates`/`camelCase`-era
      claims remain except historical mentions and the deliberate-exceptions list. Docs-only per
      the `005` task 15/`006` task 22 precedent — no test suite applies. One tiny code-adjacent
      fix landed in this task, since Step 4 is the naming wrap-up: the stale comment at
      `registermap/core/elements/field/_field.py:422` still read `Register.addField` (missed by
      task 5's own stale-comment sweep, which covered `_register.py`); corrected to
      `Register.add_field` — comment text only, no behavior change.
- [x] 20. Update `specs/constitution.md` §7's example sentence ("`structure/`, `constraints/`,
      and most of `export/` predate a PEP-8 cleanup...") to no longer cite `export/` (and drop
      the already-stale `structure/` mention, which hasn't existed since `013`).

      Verified: §7's example sentence rewritten to state the PEP-8 cleanup is complete — `core/`,
      `constraints/`, and `export/` are all snake_case with full type annotations, no legacy
      camelCase directories remain, and the only unturned spellings are the individualized
      conveniences (PascalCase `RegisterType`/`FieldType`/`ModuleType` class-reference params,
      camelCase Jinja2 template-context kwargs), pointing at CLAUDE.md's "Mixed naming/style
      conventions" for the full list. The section's governing principle (specs follow the
      convention of the file/directory being changed) and §7's closing "new names must comply
      with PEP-8" paragraph are unchanged. Flagged, deliberately NOT changed (out of this
      task's stated §7 scope, noted here for a future docs clean-up): §4's stale
      `structure/elements/` path references (lines 35-36, "legacy `Parameter`/
      `from_yamlData`/`to_yamlData` path in `structure/elements/`... Where a legacy
      `structure/elements/` class still needs to exist") — `structure/` hasn't existed since
      `013` and the section's own example cites `core/memory/_configuration.py`; fixing §4
      wasn't part of this task's wording, so left untouched rather than silently expanded.
- [x] 21. Final full local gate, end to end: `ruff format --check`, `ruff check`,
      `mypy registermap`, `pytest --cov=registermap --cov-report=term-missing tests/ci/unit
      tests/ci/integration` green, 90% floor maintained; `make -C tests/ci/export/c all`/
      `make -C tests/ci/export/cpp all` green — this spec's own acceptance criteria, confirmed
      once more after the docs-only Step 4 changes (which shouldn't affect any of these, but
      verified rather than assumed).

      Verified: `ruff format --check registermap tests` — 286 files already formatted; `ruff
      check registermap tests` — all checks passed; `mypy registermap` — Success: no issues
      found in 123 source files; `pytest --cov=registermap --cov-report=term-missing
      tests/ci/unit tests/ci/integration` — 915 passed, total coverage 97.22% (above the 90.0%
      floor). `make -C tests/ci/export/c all`/`make -C tests/ci/export/cpp all` re-run against
      a freshly built wheel (wheel rebuilt + clean venv re-created for this task, mirroring
      task 17's CI-replicating flow) — both export phases generate byte-for-byte the same trees
      as task 17, and both `build-tests` phases fail with the identical two pre-existing
      ARM-Mac/Apple-clang errors task 17 documented and reproduced at pre-016 baseline
      (`anonymous bit-field cannot have qualifiers`; catch.hpp's x86 `int $3` trap); unchanged
      by the docs-only Step 4 edits, exactly as expected and consistent with FR-7 holding on
      CI's x86 GNU toolchain.

       **Feature 016 complete.** Steps 1-2 (`core/` renames, tasks 1-9), Step 3 (`export/`
       PEP-8 pass, tasks 10-18), and Step 4 (docs wrap-up, tasks 19-21) are all done. Every
       requirement is satisfied or explicitly documented: FR-1/FR-2/FR-3/FR-5/FR-6 verified by
       their own tasks' greps and full-suite runs; FR-4 verified across tasks 10-18 (grep +
       gate); FR-7 verified via task 17's byte-identical generated-output comparison against
       pre-016 HEAD (local compile/run blocked only by pre-existing Apple-clang/ARM
       environmental errors reproduced identically at baseline, not by this spec).

## Post-016 follow-up: `export/` file/directory-name rename (done after 016 shipped)

Not a task at the time 016 was written, but a natural completion of FR-4's "no camelCase"
goal: 016 renamed every Python *identifier* in `export/` yet deliberately kept the module and
package *file/directory names* `registerMap.py` (×8) and `commonCppC/`. A follow-up pass
(ad hoc, user-requested after 016's completion) renamed them:

- 8 × `registerMap.py` → `register_map.py` (`export/base/`, `export/c/`,
  `export/c/elements/`, `export/c/output/`, `export/cpp/`, `export/cpp/elements/`,
  `export/cpp/output/`, `export/common_cpp_c/output/`)
- `export/commonCppC/` → `export/common_cpp_c/` (the package itself plus its 4
  `output/*.py` path-prefix references)

Cascaded: every relative `from .registerMap import ...` / `from ....export.commonCppC.output
import ...` in the 8 production files and 5 `__init__.py` re-export modules, the full-path
module strings in `tests/ci/{unit/export/**,integration}/` (imports and `mocker.patch`
targets like `"registermap.export.c.registerMap.Output._Output__create_directories"`), and
the live docs referencing the package path (`CLAUDE.md`, `specs/constitution.md`, and
`specs/system/003-export-pipeline/{design,requirements}.md`). `specs/features/completed/016-*/` itself
left untouched as the historical record, matching `013`'s own precedent (its specs still say
`structure/`). Deliberately NOT renamed: `self.registerMap` test-fixture attributes in
`test_export_module_base.py`/`test_c_register_map_output.py`/`test_cpp_register_map_output.py`
(local variable names, not file/dir names — out of this pass's scope), and the license-header
"registerMap" brand strings.

Verified: `find registermap -not -path '*/__pycache__/*' | rg '[a-z][A-Z]'` — zero hits
(no camelCase file or directory names remain in the source tree); all imports resolve;
`ruff format --check`/`ruff check` clean; `mypy registermap` — no issues (123 source files);
`pytest tests/ci/unit tests/ci/integration` — 915 passed. Note the Jinja2 template-context
kwargs (`registermapName=`, `licenseText=`, `prefixPath=`, `registermapMemoryAlignment=`), the
PascalCase `RegisterType`/`FieldType`/`ModuleType` params, `metavar="registermapFile"`, and
the `yamlData`/`yamlFile` pockets in `export/io/yaml/{abstract,stream}.py` remain exactly as
task 19 documented — identifiers, not file/dir names, still deliberately out of scope.