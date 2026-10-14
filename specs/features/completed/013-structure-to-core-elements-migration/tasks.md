# Tasks: `structure/elements/` → `core/elements/` Migration

Implements: `design.md` in this directory

Break the design into small, independently testable steps, roughly in implementation order.
Each task should be small enough to review on its own. Check items off as they're completed;
leave the checklist in the spec as the historical record of how the feature was actually
built (update it if the plan changes mid-implementation rather than deleting history).

Task order follows `design.md`'s Dependency graph (`field` → `register` → `module`, bottom-up)
and its "one commit per class" decision. Task 1 (the leftover `base/` test relocation) has no
dependency on the three-class chain and can land first as an independent, low-risk warm-up.

- [x] 1. Relocate the leftover `base/` test gap (`design.md` Goal 2): `git mv` each file under
      `tests/ci/unit/structure/elements/base/` to `tests/ci/unit/core/elements/base/`, update
      their imports, confirm they pass. `tests/ci/unit/structure/elements/base/` is now empty.

      **Checkbox correction, no new work**: this had already been done, folded into the final
      migration commit (`90a2934`, "migrate structure/elements/ to core/elements/, PEP-8
      modernize Module/Register/Field") rather than landing as its own separate commit —
      that commit's message notes "merges a leftover base/ test file found along the way
      (tests/ci/unit/core/elements/base/test_parameter.py)" and its diff deletes
      `tests/ci/unit/structure/elements/base/{__init__,test_id,test_parameter}.py`. Just never
      got its checkbox ticked here. Confirmed both files exist at
      `tests/ci/unit/core/elements/base/` (`test_id.py`, `test_parameter.py`),
      `tests/ci/unit/structure/elements/base/` no longer exists, and
      `pytest tests/ci/unit/core/elements/base/` — 14 passed.

## Step 1: `field`

- [x] 2. `git mv registermap/structure/elements/field` (whole directory, not just the two
      files, so `__init__.py` moved with them and git recorded clean renames) to
      `registermap/core/elements/field`, then `git mv field.py _field.py` and
      `git mv parameters.py _parameters.py` inside the new location. **Correction to this
      task's original wording**: `_field.py`'s `from .parameters import (...)` line *did* need
      to change — to `from ._parameters import (...)` — since the filename change was the
      module name changing, not just a sibling-directory change as originally assumed; fixed.
- [x] 3. PEP-8 pass on `_field.py`/`_parameters.py`: snake_case locals/private methods,
      `yamlData` → `yaml_data`, `parentRegister` → `parent_register`, etc., full type
      annotations (`_T = typing.TypeVar("_T", bound="Field")` / `self: _T` pattern, matching
      `core/bits/_bitrange.py` and friends) — matching the precedent commit `2168115` set for
      `core/elements/base/`. Per `design.md`'s Decision, already-public names are unaffected:
      `coreParameters`, `userParameters`, `parent`, `convertToLocal`, `convertToGlobal` all keep
      their current names (in addition to the already-snake_case `bit_map`/`canonical_id`/
      `from_yaml_data`/`to_yaml_data` this task's original wording called out).

      **Correction to this task's original wording**: private methods are renamed keeping the
      double-underscore, name-mangled form (`__decodeField` → `__decode_field`), not the
      single-underscore `_decode_field` this task originally guessed — checked against actual
      precedent in already-modernized `core/` files (`core/memory/_configuration.py`'s
      `__calculate_number_page_registers`, `core/bits/_bitmap.py`'s `__add_elements` etc.),
      which consistently keep double-underscore for private methods, not just private
      attributes.

      **Scope this task's wording didn't anticipate**: parameter names on otherwise-public
      methods were renamed too (`from_yaml_data(parentRegister=...)` → `parent_register=`,
      `convertToLocal(parentRegister, removeOthers=...)` → `parent_register`, `remove_others=`),
      following the same `2168115` precedent applied to parameter names generally, not just
      `__init__`'s. This broke one **production** call site
      (`structure/elements/register/parameters.py`'s `Field.from_yaml_data(...,
      parentRegister=parent)`) and three test call sites using the old keyword names — all
      fixed as part of this same task. Two `# type: ignore[union-attr]` comments added in
      `_field.py`'s `__encode_core_parameters` where `typing.Optional[typing.Any]` on
      `__parent_register` created a mypy false positive mypy can't resolve from the
      runtime-guaranteed "non-global implies has parent" invariant.

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (125 files, 0
      errors), `import registermap` succeeds, `pytest tests/ci/unit
      --ignore=tests/ci/unit/structure/elements/field` — 741 passed (the excluded directory
      remains broken exactly as expected pending task 5).
- [x] 4. Update `registermap/core/elements/field/__init__.py` (new file, moved from
      `structure/elements/field/__init__.py`) to `from ._field import Field`. **Landed early**,
      as part of task 2's commit rather than on its own — leaving it unfixed would have made
      `core.elements.field` an unimportable package immediately after task 2's `git mv`, which
      would have violated `design.md`'s "tree is import-valid after every step" principle.
- [x] 5. `git mv tests/ci/unit/structure/elements/field/` to `tests/ci/unit/core/elements/field/`
      (including the `parameters/` subdirectory). Updated every import to
      `registermap.core.elements.field`/`._parameters`, and along the way fixed several
      accidental re-export imports (`ConfigurationError`/`ParseError` reached through the field
      module instead of `registermap.exceptions`) rather than relocating that anti-pattern.
      Created the missing `tests/ci/unit/core/elements/__init__.py` package marker.

      **Two hard blockers this task's original wording didn't anticipate**:
      1. `mock_observer.py` — a shared test utility one level up, at
         `tests/ci/unit/structure/elements/`, needed by `field/`'s own tests. Moved it to
         `tests/ci/unit/core/elements/mock_observer.py`, which cascaded into fixing 17 other
         files: 14 in the not-yet-migrated `module/`/`register/` test trees (switched to
         absolute `tests.ci.unit.core.elements.mock_observer` imports, matching this codebase's
         existing absolute-import precedent, e.g. `tests.ci.unit.core.set.utility`), plus 3 more
         in `core/memory/`, `core/constraints/`, `core/bits/` that referenced the old absolute
         path directly.
      2. **A real regression caught from task 3**: task 3 had incorrectly renamed the public
         `ResetValueParameter.maxValue` property to `max_value`, violating `design.md`'s own
         Decision to leave public API names untouched. It went undetected in task 3 because the
         tests exercising it lived in the (then-uncollectible) old field test directory. Caught
         once those tests could run again here; reverted to `maxValue`.

      A related pre-existing gap was found but deliberately **not** touched (out of this task's
      scope): `tests/ci/unit/structure/elements/test_parameter.py` (root level, sibling to
      `base/`/`module/`/`register/`/`field/`) already tests `core.elements.base.Parameter`/
      `ConstraintsParameter` from the old location — a second, non-duplicate leftover from
      `2168115` that task 1 didn't cover (different test classes than
      `tests/ci/unit/core/elements/base/test_parameter.py`). It doesn't block anything currently
      in progress, so it's flagged here for whoever does cleanup once `structure/` is deleted
      (task 21), rather than folded in now.

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (125 files),
      `pytest tests/ci/unit` — 815 passed, `pytest tests/ci/integration` — 53 passed, old
      `tests/ci/unit/structure/elements/field/` confirmed gone.
- [x] 6. Run `pytest tests/ci/unit/core/elements/field/` — green. Folded into task 5's
      verification above (815/815 unit tests passing includes this directory).

## Step 2: `register`

- [x] 7. `git mv`'d the whole `structure/elements/register/` directory to
      `core/elements/register/`, then renamed the four files to `_register.py`, `_instance.py`,
      `_interface.py`, `_parameters.py`. Fixed internal cross-references: `_register.py`'s
      `.parameters` → `._parameters`, `_instance.py`'s `.interface`/`.register` →
      `._interface`/`._register`, and `__init__.py`'s two re-exports.

      **Cascading breaks fixed** (same pattern as tasks 2/8 for `field`, since moving `register/`
      out from under `structure/elements/` breaks anything that transitively imports
      `structure.elements.register`, including via `structure/elements/__init__.py` executing on
      any `structure.elements.*` import): `structure/elements/__init__.py`'s own
      `from .register import Register, RegisterInstance`, and — genuinely new scope this task's
      wording didn't name — `structure/elements/module/module.py` and
      `structure/elements/module/parameters.py`, both of which import `RegisterInstance` (module
      depends on register, per `design.md`'s Dependency graph). Also fixed 6 test files outside
      the register test directory that use `RegisterInstance` as a fixture dependency
      (`core/elements/field/{test_canonical_id,test_field_local_global_conversion,
      test_yaml_io}.py`, `core/bits/bitmap/test_remove_map.py`,
      `core/set/field_set/{test_add_field,test_remove_field}.py`) — mirrors task 2's equivalent
      field-fixture cleanup.

      Left `tests/ci/unit/structure/elements/register/` itself untouched — that's task 11's job,
      matching the field/task-5 boundary already established.

      Verified: `import registermap` succeeds, `ruff format`/`ruff check` clean,
      `mypy registermap` clean (125 files), `pytest tests/ci/unit
      --ignore=tests/ci/unit/structure/elements/register` — 687 passed (the excluded directory
      fails with the expected `ModuleNotFoundError`, 6 collection errors, task 11's territory),
      `pytest tests/ci/integration` — 53 passed.
- [x] 8. Fix the cross-package import broken by Step 1: `structure/elements/register/
      parameters.py`'s `from ..field import Field` → `from ....core.elements.field import Field`
      (absolute, 4 dots to reach `registermap` from `structure.elements.register`, per
      `design.md`'s Dependency graph note on the step-1→step-2 window — `register` isn't under
      `core/elements/` yet at this point in the sequence, only `field` is). **Landed early**,
      as part of task 2's commit, for the same "tree must stay import-valid" reason as task 4 —
      once `field/` moved, this line broke immediately, and so did every module that transitively
      imports `structure.elements.register` (since importing it executes
      `structure/elements/__init__.py`, which also did `from .field import Field`).

      **Scope this task's original wording missed entirely** (not just landed early, but not
      previously identified as needed): fixing `_parameters.py` alone was insufficient.
      `structure/elements/register/register.py` had its own independent
      `from ...elements.field import Field` (a different relative-import spelling reaching the
      same old location) that also needed the same fix. `structure/elements/__init__.py`'s own
      `from .field import Field` needed to become `from ...core.elements.field import Field` —
      without this, importing *anything* under `structure.elements.*` (including `register`/
      `module`, which haven't moved yet) raises `ModuleNotFoundError`, since Python executes a
      package's `__init__.py` before any of its submodules. And five test files outside the
      `tests/ci/unit/structure/elements/field/` directory that task 5 will relocate — files that
      use `Field` as a fixture dependency rather than testing it directly
      (`tests/ci/unit/core/bits/bitmap/{test_remove_map,test_bitmap_yaml_encode}.py`,
      `tests/ci/unit/core/set/field_set/{utility,test_remove_field,test_add_field}.py`,
      `tests/ci/unit/export/base/test_export_field_base.py`) — all imported
      `registermap.structure.elements.field` directly and needed updating to
      `registermap.core.elements.field`. All fixed as part of the same task-2 commit; verified
      by `import registermap` succeeding and `pytest tests/ci/unit
      --ignore=tests/ci/unit/structure/elements/field` passing all 741 tests (the only failures
      left are inside the not-yet-relocated `tests/ci/unit/structure/elements/field/` directory
      itself, exactly as expected — that's task 5's job).
- [x] 9. PEP-8 pass on all four `register/` files, same shape as task 3: snake_case
      locals/private methods (double-underscore-mangled kept, e.g. `__decode_register`),
      constants lowercased (`__DEFAULT_SIZE_MEMORY_UNITS` → `__default_size_memory_units`,
      `__YAML_NAME` → `__yaml_name`), full type annotations. Per `design.md`'s Decision,
      already-public names kept: `addField`, `coreParameters`, `userParameters`, `parent`,
      `memory`, `size`, `sizeAllocatedFields`, `fieldExists`, `moduleOffset`, and
      `ModeParameter.validModes` (confirmed via grep it's used externally in
      `tests/ci/unit/structure/elements/register/test_register_parameter_types.py`).

      **Extended the task-3 parameter-renaming precedent** to `addField`'s parameters across
      all three classes implementing it (`Register`, `RegisterInstance`, `RegisterInterface`):
      `registerBitInterval` → `register_bit_interval`, `fieldBitInterval` →
      `field_bit_interval`, `isGlobal` → `is_global` — fixing 9 keyword-argument call sites
      across 5 test files (`core/test_elements_parameter.py`,
      `core/elements/field/test_field_local_global_conversion.py` ×4,
      `structure/elements/register/common/fields.py` ×2 (not-yet-relocated, fixed anyway per
      the task-3 precedent of not leaving known-future breakage for the next task),
      `ci/integration/test_register_map_length.py` ×2).

      **Real typing issues surfaced and fixed**, not just renames — adding annotations made
      mypy check these previously-unannotated bodies for the first time:
      - A `nonlocal` binding mypy couldn't resolve inside `link_to_existing_global_field`'s
        closure once the enclosing `addField` gained annotations — `# type: ignore[misc]` with
        an explanatory comment, kept as two separate `nonlocal` statements (mypy pointed at
        `existing_fields` specifically) rather than one combined statement.
      - Two `from_yaml_data` overrides (`_register.py`, `_instance.py`) incompatible with the
        abstract `yaml.Import` contract — `# type: ignore[override]`, matching `Field`'s
        precedent from task 3.
      - `list(BitRange.value)` where `.value` is `Optional[frozenset]` — `# type:
        ignore[arg-type]` ×2.
      - `RegisterInstance.size_memory_units`/`Register.size_bits` interface-conformance
        mismatches against `AddressableElementInterface`/`BitStoreInterface`'s stricter
        contracts (the latter also required by `MapElement`, since `BitMap(self)` needs
        `Register` to structurally satisfy it) — resolved by keeping both typed to match their
        interface contracts (`int`, not `Optional`) with a targeted `# type:
        ignore[return-value]`, rather than loosening the interface-facing types.

      Verified: `import registermap` succeeds, `ruff format`/`ruff check` clean,
      `mypy registermap` clean (125 files), `pytest tests/ci/unit
      --ignore=tests/ci/unit/structure/elements/register` — 687 passed (unchanged from task 7,
      confirming no behaviour change), excluded directory fails with the same expected 6
      collection errors, `pytest tests/ci/integration` — 53 passed.
- [x] 10. Update `registermap/core/elements/register/__init__.py` to
      `from ._instance import RegisterInstance` / `from ._register import Register`. **Landed
      early**, as part of task 7's commit — same "package must stay importable" reasoning as
      tasks 4/8.
- [x] 11. `git mv`'d `tests/ci/unit/structure/elements/register/` (including `common/` and
      `mocks.py`) to `tests/ci/unit/core/elements/register/`. Updated every stale import:
      `structure.elements.register.instance`/`.register` (direct submodule imports) normalized
      to the public `registermap.core.elements.register import RegisterInstance`/`Register`
      (matching the same public-package-level normalization task 5 applied for `Field`), across
      `test_register_instance.py`, `test_register_instance_address.py`,
      `test_register_instance_yaml_address.py`, `test_register.py`,
      `test_register_canonical_id.py`. `test_register_parameter_types.py` had the same
      accidental-re-export anti-pattern task 5 found for `Field` — `Field`,
      `BitFieldsParameter`, `ModeParameter`, `PublicParameter` were all reached through
      `structure.elements.register.register` instead of their real homes; split into
      `registermap.core.elements.field import Field` and
      `registermap.core.elements.register._parameters import (BitFieldsParameter,
      ModeParameter, PublicParameter)` (direct private-module import, matching how task 5
      imported `Field`'s own parameter classes). `Module` references (still at
      `structure.elements.module`, not yet migrated) left untouched.

      Verified: `import registermap` succeeds, `ruff format`/`ruff check` clean,
      `mypy registermap` clean (125 files), `pytest tests/ci/unit/core/elements/register/` —
      128 passed, `pytest tests/ci/unit` — 815 passed (matches task 5's total, confirming
      `field`+`register` are both now fully migrated with no regressions), old
      `tests/ci/unit/structure/elements/register/` confirmed gone, `pytest tests/ci/integration`
      — 53 passed.
- [x] 12. Run `pytest tests/ci/unit/core/elements/{field,register}/` — green. Folded into task
      11's verification above (128/128 passing, and the full-suite 815/815 already covers both
      directories together) — same pattern as task 6.

## Step 3: `module`

- [x] 13. `git mv`'d the whole `structure/elements/module/` directory to
      `core/elements/module/`, then renamed the four files to `_module.py`, `_instance.py`,
      `_interface.py`, `_parameters.py`. Fixed internal cross-references: `_module.py`'s
      `.interface`/`.parameters` → `._interface`/`._parameters`, `_instance.py`'s `.interface`
      → `._interface`.

      **Cascading breaks fixed** (same pattern as tasks 2/7): `structure/elements/__init__.py`'s
      `from .module import Module`, and — this is the two production import sites `design.md`'s
      Affected components table always intended for a later, standalone task 19 — `core/
      _registermap.py:36` and `core/_parameters.py:16`'s `from ..structure.elements.module
      import Module`, both landing early here for the same "package must stay importable"
      reason as every other cascading fix in this migration. Also fixed 4 test files outside
      the module test directory using `Module` as a fixture dependency
      (`core/test_elements_parameter.py`, `core/elements/field/test_canonical_id.py`,
      `core/elements/register/{test_register_canonical_id,test_register_instance_address}.py`).

      With all three classes now moved, `structure/elements/` contains nothing but two
      `__init__.py` files acting as a pure re-export shim pointing at `core/elements/` —
      exactly the transient state expected until task 21 deletes the tree; not a contradiction
      of `design.md`'s Alternative 2 (no *permanent* shim), just where the sequence sits
      mid-step.

      Verified: `import registermap` succeeds, `ruff format`/`ruff check` clean,
      `mypy registermap` clean (125 files), `pytest tests/ci/unit
      --ignore=tests/ci/unit/structure/elements/module` — 736 passed (excluded directory fails
      with the expected `ModuleNotFoundError`, 8 collection errors, task 17's territory),
      `pytest tests/ci/integration` — 53 passed (confirms the full public
      `RegisterMap`/`Module`/`Register`/`Field` chain still works end-to-end mid-migration).
- [x] 14. Checked: `_module.py`'s and `_parameters.py`'s register import needed **no change**.
      Task 7's cascading fix already converted it to the absolute `from ....core.elements.
      register import RegisterInstance` (not the relative `from ..register import
      RegisterInstance` this task's wording assumed), and since `structure.elements.module` and
      `core.elements.module` have the same package depth (4 components each), that absolute
      form resolves identically before and after task 13's move — verified by grep showing the
      line unchanged, and confirmed working by task 13's full test run.
- [x] 15. PEP-8 pass on all four `module/` files, same shape as tasks 3/9: snake_case
      locals/private methods (double-underscore-mangled kept), constants lowercased
      (`__DEFAULT_NUMBER_INSTANCES`/`__DEFAULT_MODULE_SIZE_MEMORY_UNITS`/`__YAML_NAME` →
      `__default_number_instances`/`__default_module_size_memory_units`/`__yaml_name`,
      `RegistersParameter.__parameterName` → `__parameter_name`,
      `ModuleInstance.__INSTANCE_PARAMETERS`/`__VALID_CONSTRAINTS` →
      `__instance_parameters`/`__valid_constraints`), full type annotations. Per `design.md`'s
      Decision, `addRegister` keeps its current name (no camelCase parameters to rename this
      time — its only parameter is `name`). Confirmed no external `memorySpace=`/`yamlData=`
      keyword-argument call sites existed for `Module`'s `__init__`/`from_yaml_data` before
      renaming those parameters, same check as tasks 3/9.

      **A real pre-existing bug found and fixed**, not a rename artifact: `_interface.py`'s
      abstract `memory` property had a body — `return self.__memory` — left over from what was
      presumably a non-abstract method once; since `abc.abstractmethod` bodies never execute
      (every concrete subclass overrides it), this was silently dead, broken code (`self.__memory`
      doesn't exist on `ModuleInterface` itself) invisible until adding a return-type annotation
      let mypy check the body for the first time. Fixed to `pass`, matching every other abstract
      method in the same file — behavior-preserving since the line was provably unreachable.

      **Typing wrinkles suppressed with `# type: ignore`**, matching the tasks 3/9 pattern —
      each is a runtime invariant (address/end-address won't actually be `None` at the point
      these run) mypy can't prove statically, not a real bug: three `Optional`-arithmetic spots
      in `_module.py` (`__recalculate_instance_start_addresses`, `__calculate_total_span`,
      `__calculate_register_only_single_module_span`'s nested closure) — `# type:
      ignore[operator]` ×3; `_instance.py`'s `base_address` accessing `__previous_element.
      end_address` where `__previous_element` is typed `Optional[Any]` — `# type:
      ignore[union-attr]` ×2, same pattern as `Field.__parent_register` in task 3.

      Verified: `import registermap` succeeds, `ruff format`/`ruff check` clean,
      `mypy registermap` clean (125 files), `pytest tests/ci/unit
      --ignore=tests/ci/unit/structure/elements/module` — 736 passed (unchanged from task 13,
      confirming no behaviour change), excluded directory fails with the same expected 8
      collection errors, `pytest tests/ci/integration` — 53 passed.
- [x] 16. Update `registermap/core/elements/module/__init__.py` to `from ._module import
      Module`. **Landed early**, as part of task 13's commit — same reasoning as tasks 4/8/10.
- [x] 17. `git mv`'d `tests/ci/unit/structure/elements/module/` to
      `tests/ci/unit/core/elements/module/` (git's rename detection matched the moved empty
      `__init__.py` files against other pre-existing empty `__init__.py`s elsewhere by content
      coincidence — a cosmetic `git status` artifact, not a real problem; verified the actual
      file landed correctly). Updated every stale import across all 8 affected files:
      `Module` normalized to the public `registermap.core.elements.module` package import
      (`test_module_register_addresses.py`, `test_canonical_id.py`,
      `test_module_user_defined_parameter.py`, `test_module.py`,
      `test_module_multiple_instances.py`, `test_yaml_io.py`, `test_module_parameters.py`,
      `test_module_instance.py`); `ModuleInstance` and `RegistersParameter` (no public
      re-export exists for either, matching the old package's own shape) normalized to direct
      private-module imports (`core.elements.module._instance`/`._parameters`), matching how
      tasks 5/11 handled `Field`'s/`Register`'s own parameter classes. The same
      accidental-re-export anti-pattern tasks 5/11 found recurred here too:
      `ConfigurationError`/`ParseError`/`RegisterInstance` were being reached through
      `structure.elements.module.module` instead of their real homes
      (`registermap.exceptions`, `registermap.core.elements.register`) — split out in
      `test_module_register_addresses.py`, `test_yaml_io.py`, `test_module_parameters.py`.

      Verified: `import registermap` succeeds, `ruff format`/`ruff check` clean,
      `mypy registermap` clean (125 files), old `tests/ci/unit/structure/elements/module/`
      confirmed gone, no remaining `structure.elements.module` references anywhere in
      `registermap/`/`tests/`.
- [x] 18. Run `pytest tests/ci/unit/core/elements/` (all four subpackages) — 79 passed in the
      module directory alone; full `tests/ci/unit` — **815 passed**, identical to the totals
      after task 5 (`field`) and task 11 (`register`), confirming all three classes are now
      fully migrated with zero regressions across the whole suite. `pytest tests/ci/integration`
      — 53 passed. Checked what's left of the `structure/` trees: `registermap/structure/` is
      down to its two `__init__.py` shim files (Goal 6 territory for task 21);
      `tests/ci/unit/structure/` similarly, plus the previously-flagged leftover
      `tests/ci/unit/structure/elements/test_parameter.py` (task 5's note) still there, still
      deliberately untouched, still task 21's to resolve.

## Wiring the rest of `registermap/` and cleanup

- [x] 19. Update the two remaining production import sites: `core/_registermap.py:36`
      (`from ..structure.elements.module import Module` → `from .elements.module import Module`)
      and `core/_parameters.py:16` (same change). **Landed early**, as part of task 13's
      commit — these were exactly the two production sites broken by moving `module/` out from
      under `structure/elements/`, so they had to be fixed immediately to keep `import
      registermap` working, per every other cascading-fix precedent in this migration.
- [x] 20. Updated `registermap/core/elements/__init__.py` to add the re-exports
      `structure/elements/__init__.py` still provides: `from .field import Field`,
      `from .module import Module`, `from .register import Register, RegisterInstance`.
      Checked for circular-import risk first — none of `_field.py`/`_register.py`/`_module.py`
      import the parent `core.elements` package itself (each imports specific submodules like
      `core.elements.base`/`core.elements.field`), so adding these re-exports at the parent
      level is safe. Left `structure/elements/__init__.py` as-is (still correctly pointing at
      `core.elements.field`/`.module`/`.register` directly, from task 13) rather than
      simplifying it to import from the new `core.elements` re-export — not worth touching a
      file task 21 deletes outright.

      Verified: `import registermap` succeeds,
      `from registermap.core.elements import Field, Module, Register, RegisterInstance`
      succeeds, `ruff format`/`ruff check` clean, `mypy registermap` clean (125 files),
      `pytest tests/ci/unit` — 815 passed, `pytest tests/ci/integration` — 53 passed (both
      unchanged from task 18).
- [x] 21. Confirmed both trees were down to `__init__.py`/cache-only, with one exception:
      `tests/ci/unit/structure/elements/test_parameter.py` (flagged back in task 5/18) — a
      second, non-duplicate leftover from `2168115`'s original `base/` move, containing
      `TestParameter` (init/to_yaml_data/from_yaml_data) and `TestConstraintsParameter`
      (init/round-trip/bad-data/optional-data), neither covered by
      `tests/ci/unit/core/elements/base/test_parameter.py`'s existing `TestObserveParameter`.
      Resolved by merging both classes into that existing file (no name collisions; both test
      files' production target is the same module, `core/elements/base/_parameter.py`, so one
      combined test file matches CLAUDE.md's package-mirroring convention better than a second
      new file) — verified the merged file passes (12/12: 1 + 5 + 6) before removing the
      source. Then `git rm -f`'d/deleted: `registermap/structure/__init__.py`,
      `registermap/structure/elements/__init__.py` (confirmed its content was still exactly the
      pure re-export shim from task 20 before forcing the removal past git's staged-content
      warning), `tests/ci/unit/structure/__init__.py`,
      `tests/ci/unit/structure/elements/__init__.py`, and the merged-away `test_parameter.py`;
      remaining untracked `__pycache__`/`.pytest_cache` directories (confirmed gitignored)
      removed with a plain `rm -rf` of both tree roots.

      Checked for any remaining `structure.elements`/`structure/elements` references anywhere
      in `registermap/`/`tests/`: one hit, a comment in `tests/ci/unit/core/io_model/
      test_registermap.py` (`005`'s unrelated io_model tests) mentioning "legacy
      structure/elements/" conceptually to explain why `canonical_id` isn't tested there —
      harmless, out of this migration's scope, left as-is. No packaging config
      (`pyproject.toml`) references the old path either (uses automatic package discovery, no
      explicit package list to update).

      Verified: `import registermap` succeeds, `ruff format`/`ruff check` clean,
      `mypy registermap` clean (**123** source files, down from 125 — the two removed `structure`
      shim `__init__.py` files), `pytest tests/ci/unit` — 815 passed, `pytest tests/ci/integration`
      — 53 passed (both unchanged), `registermap/structure/` and `tests/ci/unit/structure/`
      confirmed gone from the filesystem.
- [x] 22. Full `tests/ci/unit` and `tests/ci/integration` run, green, coverage at or above the
      90% floor: `pytest --cov=registermap --cov-report=term-missing tests/ci/unit
      tests/ci/integration` — **868 passed** (815 + 53), **96.74% total coverage** ("Required
      test coverage of 90.0% reached"), well clear of the `pyproject.toml`
      `[tool.coverage.report] fail_under` floor.
- [x] 23. Verified: **unable to run to completion locally**, for reasons unrelated to this
      migration — not a clean pass, but not a regression either. `make -C tests/ci/export/c all`
      and `make -C tests/ci/export/cpp all` both fail on this machine (macOS, `arm64`/Apple
      Silicon) with two identical root causes in both harnesses:
      1. The vendored `tests/ci/export/{c,cpp}/include/catch.hpp` test framework's debugger-trap
         macro uses x86-only inline assembly (`__asm__("int $3\n")`), not correctly excluded on
         `arm64` — a pre-existing third-party-header/architecture incompatibility, nothing to do
         with `registermap` code.
      2. Generated output (`uint8_t volatile :5;`-style anonymous padding bitfields) is rejected
         by this machine's clang as "anonymous bit-field cannot have qualifiers" — a C/C++
         standard-strictness tightening in newer Apple clang. Traced to the `export/c`/
         `export/cpp` Jinja2 templates themselves, which this migration never touched — confirmed
         by `design.md`'s own investigation that `export/` doesn't import `structure.elements`/
         `core.elements` at all, and reconfirmed identical in both the C and C++ harnesses.

      Both failures reproduce identically regardless of any change this spec made, tracing to
      (a) a vendored dependency and (b) generated-code patterns from untouched templates — not
      to `structure/elements` → `core/elements` relocation. Per CLAUDE.md, this check normally
      runs "against a packaged wheel" in CI (a controlled environment, presumably Linux
      x86_64/compatible), which is where this task's actual gate should be considered
      authoritative rather than this local macOS/arm64 dev machine.

## Spec and documentation updates

- [x] 24. Corrected `structure/elements/` → `core/elements/` in
      `specs/system/001-domain-model-and-propagation/design.md` and
      `specs/system/004-io-model-migration/{requirements,design}.md`.

      `001`'s design.md needed more than the path swap alone — while fixing it, found and
      corrected several references that were *already* stale before this migration (leftovers
      from the much earlier `2168115` `base/` move and the "rename core observable/parameters/
      registermap to private modules" commit, never updated): `registermap/registermap.py` →
      `registermap/core/_registermap.py`, `core/observable.py` → `core/_observable.py`,
      `structure/set/` → `core/set/` (that package was never under `structure/` at all),
      `from_yamlData`/`to_yamlData` → `from_yaml_data`/`to_yaml_data` (already snake_case
      everywhere in current code), and a reference to a `tests/ci/unit/utility/observer/`
      directory that doesn't exist. Re-verified (not guessed) the `review_size_change`/
      `review_address_change` line-number citations against the actual current files
      (`_module.py:250,272`, `_register.py:119`, `_field.py:176`,
      `register/_instance.py:93,122`, `core/elements/base/_element.py:65`) since those
      classes were just modernized in tasks 9/15; for the ripple-example's secondary,
      multi-number citations (specific `add_observer` call sites within each step) that
      weren't practical to re-trace precisely without disproportionate effort, dropped the
      exact line numbers in favour of file-level references rather than risk stating
      confidently-wrong numbers.

      `004`'s two files needed only the mechanical `structure/elements/` → `core/elements/`
      swap (plus the same `from_yamlData`/`to_yamlData` → snake_case fix) — every reference was
      generic prose about "the legacy classes," not a specific stale filename, so a straight
      substitution read correctly in every context; re-read both files in full afterward to
      confirm.

      Verified: `grep -rn "structure/elements\|structure\.elements"` across all three files —
      zero remaining matches.
- [x] 25. Corrected `specs/features/completed/006-legacy-layer-structured-name-wiring/{design,tasks}.md`
      — the concrete unblock for resuming that paused work. Needed substantially more than the
      mechanical path swap `001`/`004` did: `006` cites specific old filenames
      (`module.py`/`register.py`/`field.py`/`instance.py`), specific old line numbers, and
      specific old method/attribute names, all of which changed in `013`'s own tasks 3/9/15
      PEP-8 passes — a straight `structure/elements/` → `core/elements/` substitution would
      have left the doc pointing at nonexistent files, wrong line ranges, and renamed
      identifiers, i.e. actively unusable rather than merely imprecise. Re-verified every
      citation against the current code (not guessed) before writing it:

      - Renamed identifiers throughout both files: `__coreData`/`__userData` →
        `__core_data`/`__user_data`, `createNewField` → `create_new_field`,
        `linkToExistingGlobalField`/`linkToExistingLocalField` →
        `link_to_existing_global_field`/`link_to_existing_local_field`,
        `__validateAddedRegister` → `__validate_added_register`, `__parentRegister` →
        `__parent_register`, `isGlobal` → `is_global` (task 9's parameter rename).
      - Re-derived every line-number citation against the actual current files: `_module.py`'s
        `addRegister` (`:197-217`), `from_yaml_data`/`__decode_module`/`to_yaml_data`
        (`:438-520,553-569`), `acquire_user_defined_parameters` (`:494-503`); `_register.py`'s
        `create_new_field` (`:269-312`), `link_to_existing_global_field`/
        `link_to_existing_local_field` (`:314-353`); `_instance.py`'s `canonical_id` (`:177`),
        `addField` (`:225-238`), `to_yaml_data` (`:273`), class docstring (`:48`); `_field.py`'s
        `parent`-key emission (`:365-369`); `core/_registermap.py`'s `add_module`/
        `to_yaml_data`/`from_yaml_data` (unchanged at `:105-123`/`:169-238` — confirmed task
        13's import edit was net-zero on line count, not assumed). Left `core/bits/_bitrange.py`
        and `core/io_model/{module,register,field}.py` citations untouched — neither was
        touched by `013` (the former predates it, the latter is the unrelated pydantic layer).
      - **A genuine forward-looking correction, not just a rename**: `design.md`'s API-surface
        section suggested a future private method name, `_assign_structured_name`
        (single-underscore) — predating `013`'s confirmed finding (tasks 9/15) that this
        codebase's actual private-method convention is double-underscore-mangled. Corrected to
        `__assign_structured_name` with a note pointing at `013`'s precedent survey, so `006`'s
        eventual implementation doesn't follow a naming convention `013` itself disproved.

      Verified: `grep -rn "structure/elements\|structure\.elements"` and a follow-up sweep for
      un-prefixed `module.py`/`register.py`/`field.py`/`instance.py` mentions across both files
      — zero remaining matches (the one surviving `module.py` hit is `core/io_model/module.py`,
      correctly unrelated to this migration).
- [x] 26. Corrected the still-`Draft`, unimplemented specs. `007`/`008`/`011` needed only
      mechanical fixes — mostly generic prose plus, in `007`'s case, two specific
      `structure/elements/module/instance.py` citations for the `Module.instances` "series
      module" mechanism, updated to `core/elements/module/_instance.py` (fixed the path/filename
      only — did not adjudicate whether that citation is the architecturally correct one for
      007's own purposes, which is outside this task's scope).

      `010` needed the same depth of treatment as `006` — it plans *new*, not-yet-written
      production code inside `Field`/`_parameters.py`, so every stale reference had to be
      re-verified or rewritten, not just path-swapped: `__coreData`/`__userData` →
      `__core_data`/`__user_data`, `__decodeField`/`__encodeCoreParameters`/`recordSize`/
      `getParameters` → snake_case, `to_yamlData`/`from_yamlData` → `to_yaml_data`/
      `from_yaml_data`, `Field.__validateNumericType` (a proposed *new* method) →
      `__validate_numeric_type`, line citations re-derived against current files
      (`_parameters.py:31` for `BooleanParameter`, `:205` for `SizeParameter.value`'s setter;
      `_field.py:241` for `record_size`, `:351-358` for the description/summary non-empty-append
      pattern).

      **A substantive correction, not just a rename**: `requirements.md`'s §7 compliance
      statement and `design.md`'s illustrative `NumericTypeParameter` code sketch were both
      built on the premise that `core/elements/field/` is (still) legacy camelCase — true when
      `010` was drafted, false after `013`'s own tasks 3/9/15. Rewrote §7's compliance note to
      say new code should follow the *current* snake_case convention (matching
      `ResetValueParameter`'s current shape, not its pre-`013` one), and rewrote the code sketch
      itself in snake_case/typed style to match — leaving the stale version in place would have
      pointed `010`'s eventual implementation at the wrong style right after `013` established
      the correct one. Explicitly did **not** touch the YAML key spelling
      (`numericType`/`fractionBits`/`signed` stay camelCase) — that's an on-disk-format decision
      (constitution.md §6) orthogonal to internal Python style and untouched by `013`. Left one
      genuinely open, undecided question as-is (`design.md`'s hypothetical
      `field.setNumericType(...)` naming for a *new* public method) — not this task's call to
      resolve, since `013`'s Decision only settled naming for *existing* public methods.

      Verified: `grep -rn "structure/elements\|structure\.elements\|to_yamlData\|from_yamlData\|
      __coreData\|__userData\|__decodeField\|__encodeCoreParameters\|recordSize\|getParameters"`
      across all six files, plus a follow-up sweep for un-prefixed `field.py`/`parameters.py`/
      `module.py`/`instance.py` mentions — zero remaining matches (surviving hits are all
      `core/io_model/field.py`/`export/c/elements/field.py`, correctly unrelated).
- [x] 27. Updated `specs/templates/design-template.md`'s three example-path mentions:
      `registermap/structure/elements/register/register.py` → `registermap/core/elements/
      register/_register.py` in the Affected components example row,
      `tests/ci/unit/structure/elements/register/...` → `tests/ci/unit/core/elements/
      register/...` in the same table, and the Domain model changes section's generic
      "`structure/elements/` API" phrase → "`core/elements/` API". Checked
      `requirements-template.md`/`tasks-template.md` too — neither had any `structure/elements/`
      references, so only `design-template.md` needed changes, matching this task's original
      scope exactly. Verified: `grep -rn "structure/elements\|structure\.elements"
      specs/templates/` — zero remaining matches.
- [x] 28. Updated `CLAUDE.md`. Fixed straightforward path staleness in "Domain model and the
      address/size propagation mechanism" and "Ongoing migration to pydantic": `structure/
      elements/` → `core/elements/`, plus two pre-existing (pre-`013`, never-fixed) staleness
      bugs found along the way — `registermap/core/registermap.py` → `registermap/core/
      _registermap.py` and `core/observable.py` → `core/_observable.py` (both from the earlier
      "rename core observable/parameters/registermap to private modules" commit, never
      corrected here). Also fixed "Export pipeline"'s `coreData` → `__core_data` and the
      "Commands" section's single-test example command path. "Tests" section's
      `tests/ci/unit/structure/elements/register/common/*.py` → `tests/ci/unit/core/elements/
      register/common/*.py`.

      Rewrote "Mixed naming/style conventions" substantively, not just path-swapped — its whole
      premise (a directory-level camelCase/snake_case split) no longer holds: `structure/`
      doesn't exist at all now, and its former contents are fully snake_case/type-annotated
      under `core/elements/`, matching every other `core/` subpackage's `_`-prefixed-private-
      module shape. Also corrected the `constraints/` claim — checked `core/constraints/
      _constraints.py` directly, confirmed it's already fully snake_case, another pre-existing
      inaccuracy unrelated to `013` fixed while rewriting this section anyway. New text states
      the one deliberate exception explicitly (`addRegister`/`addField` keep camelCase *names*
      only, per `013`'s Decision — everything else about those methods, including their own
      parameter names, is snake_case) so a reader doesn't mistake it for a missed spot, and
      notes `export/` remains the sole actually-unmigrated legacy-style area, with the reason
      (`013` confirmed `export/` never imports `structure.elements`/`core.elements`).

      Verified: `grep -n "structure/elements\|structure\.elements" CLAUDE.md` — the one
      remaining hit is this section's own accurate historical/explanatory prose, not a stale
      reference. Full file re-read after editing to confirm every touched section still reads
      coherently.

- [x] 29. Full local gate, all green:
      - `ruff format --check registermap tests` — 283 files already formatted.
      - `ruff check registermap tests` — all checks passed.
      - `mypy registermap` — success, 123 source files, 0 errors.
      - `pytest --cov=registermap --cov-report=term-missing tests/ci/unit
        tests/ci/integration` — 868 passed, 96.74% total coverage, identical to task 22's run,
        confirming the doc-only changes since then (tasks 24–28) had zero effect on code
        behavior.
      - `pre-commit run --all-files` — all 6 hooks passed: virtual environment/`uv.lock` check,
        Ruff formatting, Ruff lint, mypy, unit tests, coverage.

      This is the closing checkpoint for `specs/features/completed/013-structure-to-core-elements-
      migration/` — every task (1–29) is now checked off. `structure/elements/` no longer
      exists anywhere in `registermap/` or `tests/`; `Field`/`Register`/`RegisterInstance`/
      `Module` all live under `core/elements/{field,register,module}/` as private,
      underscore-prefixed, snake_case, fully type-annotated modules matching every other
      `core/` subpackage, with `addRegister`/`addField` as the one deliberate, documented
      exception. Every spec and CLAUDE.md reference to the old location has been corrected.
      `specs/features/completed/006-legacy-layer-structured-name-wiring/` is unblocked and ready to
      resume against the new paths whenever picked back up.