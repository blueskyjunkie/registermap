# AGENTS.md

This file provides guidance to coding AI systems when working with code in this repository.


## General instructions

- Keep responses short & focused. 
- Caveman speak as much as possible.
- Always construct responses using Smart Brevity structure. High level information first, descending to the most detailed information last.
- Don't be agreeable. I need you to challenge me in a constructive way, suggesting alternatives & highlighting linked counter-evidence to my expectations.

## What this is

`registermap` is a Python 3 framework for defining and maintaining register maps for IC design and
embedded software development. A user builds a map out of `Module` → `Register` → `Field` objects in
Python (or loads one from YAML); the library automatically derives addresses and sizes from the
*relationships* between elements (order, size, constraints), and an `export-map` CLI can render the
final map to C, C++ or Rust source via Jinja2 templates, or to a CMSIS-SVD XML file.

## Commands

Local dev install (editable, with dev dependency group — requires pip>=25.1 for `--group`):
```bash
pip install -e . --group dev
```

Always invoke `pytest`, `ruff` and `mypy` through `uv run` (as the commands below do); the project's
permission allow-list covers only the `uv run` forms.

Run unit tests:
```bash
uv run pytest tests/ci/unit
```

Run a single test:
```bash
uv run pytest tests/ci/unit/core/elements/register/test_register.py::SomeClass::test_something
```

Run integration tests (whole-map load/save, exporter, constraint round-trips):
```bash
uv run pytest tests/ci/integration
```

Run with coverage (project enforces a 90% floor via `[tool.coverage.report] fail_under` in
`pyproject.toml`, the sole coverage config source — also checked by the `unit-test-check` hook in
`.pre-commit-config.yaml` and the `python-coverage-report` job in `.gitlab-ci.yml`):
```bash
uv run pytest --cov=registermap --cov-report=term-missing tests/ci/unit
```

Formatting / static analysis (ruff at `line-length = 80`, replacing black + isort + flake8 with
equivalent rules; mypy with the pydantic plugin — configured in `pyproject.toml`):
```bash
uv run ruff format registermap tests
uv run ruff check --fix registermap tests
uv run mypy registermap
```

Run the full local gate that CI/pre-commit run (formatting check, lint, mypy, unit tests, coverage
check):
```bash
pre-commit run --all-files
```
Note: `.pre-commit-config.yaml`'s `formatting`/`linting` hooks run `ruff` in check-only mode (no
`--fix`, unlike the plain commands above); `mypy`, `unit-test`, and `unit-test-check` match the plain
commands above exactly; `install-check` runs `uv sync --locked --group dev` to verify the environment
matches `uv.lock`.

Exercise the generated C/C++ output against the reference test harnesses (requires a C/C++ toolchain;
this is what CI's `cpp-exporter-tests`/`c-exporter-tests` stages do, run against a packaged wheel):
```bash
make -C tests/ci/export/c all
make -C tests/ci/export/cpp all
```

Exercise the generated Rust output against the reference Cargo harness (requires a Rust toolchain with
the `thumbv7em-none-eabihf` target installed via `rustup target add thumbv7em-none-eabihf`; this is
what CI's `rust-exporter-tests` stage does — on-target build plus `cargo test --features off-target`):
```bash
make -C tests/ci/export/rust all
```

Exercise the SVD output against its reference harness (requires `uv` and the installed `export-map` entry point,
see `tests/ci/export/svd/Makefile`; checks the generated `.svd` against the expected file):
```bash
make -C tests/ci/export/svd all
```

Exercise the YAML export against its reference harness:
```bash
make -C tests/ci/export/yaml all
```

**Always run all harnesses (C, C++, Rust, YAML and SVD) together** whenever verifying export output or a
final gate — never claim "exports green" on C/C++ alone.

CLI entry point for exporting a YAML register map to source code:
```bash
export-map ...   # registermap.exporter:entry, see registermap/export/arguments.py for options
```

## Development workflow

Bug fixes — behavior/runtime corrections, as opposed to type-annotation or other static-analysis-only
changes — must land with a regression test that fails before the fix and passes after, added in the
same change. This applies regardless of whether the fix came out of a formal TDD session or an ad hoc
investigation (e.g. a bug noticed while doing unrelated work).

### TDD agent/skill system

Feature/bugfix work is driven by a set of specialist agents. **`opencode` is the primary
runtime; Claude Code is a secondary consumer.** One source of truth, shaped differently per
runtime because opencode has no built-in "delegate, get a report, loop until clean" primitive
the way Claude Code's sub-agent model does, and an opencode conversation doesn't survive a
restart:

- `.agents/skills/<name>/SKILL.md` — the real instructions for every specialist, for both
  runtimes. Runtime-neutral prose ("run in the shell", "delegate a sub-agent"), no tool names
  hard-coded. Edit behaviour here first, always.
- `.claude/agents/<name>.md` — one thin wrapper per specialist (12 of them): frontmatter
  (`model`, restricted `tools:`) + one line pointing at the skill. `.claude/skills` is a
  symlink to `../.agents/skills` so Claude Code also sees them as skills. Claude Code's own
  sub-agent model handles delegation and the review/re-review loop natively, so these wrappers
  stay near-content-free.
- `.opencode/agent/` — only two agents are registered: `sdd-create-spec.md` and
  `sdd-implement-spec.md`. Each embodies its entire workflow end-to-end inline: it still reads
  and follows the matching skill (and, for `sdd-implement-spec`, the `tdd-orchestrator` skill
  too, since there is no separate `tdd-orchestrator` opencode agent to delegate to — it runs
  that loop itself), but the wrapper spells out, as literal steps, the spawn → review → fix →
  re-review loop and a disk-based resume procedure (reconstructing progress from `tasks.md`
  checkboxes, spec `Status:` lines, and git state, since the todo list and conversation don't
  persist across a restart). These two are the deliberate exception to "wrappers stay
  near-content-free" — the content they carry is runtime-loop mechanics, not a fork of the
  skills' workflow content. No other specialist (`unit-test-writer`, `implementer`,
  `change-reviewer`, `architecture-reviewer`, `cleanliness-reviewer`,
  `export-test-writer`, `integration-test-writer`, `doc-consistency-adversary`,
  `sdd-spec-reviewer`, `tdd-orchestrator`) is registered as an opencode agent; the two `sdd-*`
  agents spawn them as generic sub-agents pointed at `.agents/skills/<name>/SKILL.md` instead.
  opencode also auto-discovers skills directly from `.agents/skills/` as `skill`-tool entries.

Spec work is split into two entry points, creation and implementation, plus the specialists
each one delegates to:

- `sdd-create-spec` — spec **creation** entry point: decides `specs/system/` vs
  `specs/features/`, then turns a request into an agreed `requirements.md` → `design.md` →
  `tasks.md` under `<NNN>-<slug>/`, each gated by `sdd-spec-reviewer` + user approval. Writes
  no code.
- `sdd-implement-spec` — spec **implementation** entry point: works an approved `tasks.md` one
  task at a time — picks the next task, delegates its TDD work to `tdd-orchestrator`, audits
  doc/agent-reference consistency after each task via `doc-consistency-adversary`, and checks
  the task off. Writes no code itself either.
- `sdd-spec-reviewer` — prose review of one planning document against its template +
  `constitution.md`.
- `tdd-orchestrator` — TDD implementation entry point for one task or a standalone bugfix —
  plans, runs the red-green-review loop, delegates everything to `unit-test-writer`,
  `integration-test-writer`, `export-test-writer`, `implementer`, and the three per-step
  reviewers `change-reviewer`, `architecture-reviewer`, `cleanliness-reviewer`.
- `doc-consistency-adversary` audits prose-vs-code drift after a pass.

For anything more than a trivial change, start at `sdd-create-spec`; once `tasks.md` is
approved, run `sdd-implement-spec` to work through it task by task (each task's TDD work goes
to `tdd-orchestrator` in turn). A small bugfix or type-only change skips straight to
`tdd-orchestrator`. See `specs/README.md` for the spec workflow itself.

Adding/renaming a specialist = edit the `SKILL.md`, plus its `.claude/agents/<name>.md`
wrapper (stays near-content-free — push any runtime divergence into its "This runtime:" note,
never fork the skill). There is no matching opencode wrapper to update per specialist — instead
check both `.opencode/agent/sdd-{create,implement}-spec.md` for any inline step that names the
old specialist (a spawn instruction, a delegation target, a per-step description) and update it
to match.

## Architecture

### Domain model and the address/size propagation mechanism

The core hierarchy is `RegisterMap` (`registermap/core/_registermap.py`) → `Module`
(`core/elements/module/`) → `Register`/`RegisterInstance` (`core/elements/register/`) →
`Field` (`core/elements/field/`). Every element stores its named attributes in an internal
`Parameter`-object dict (`core/elements/base/_parameter.py`) accessed through `__getitem__`/
`__setitem__`. Only `RegisterMap` itself still has the `from_yaml_data` classmethod and
`to_yaml_data` method as its public load/save entry points (internal helpers such as
`ConstraintTable`, `BitRange` and `ElementsParameter` keep their own `to_yaml_data`). Those
entry points are now backed by `model_validate`/`model_dump` on the pydantic `io_model` tree
rather than hand-rolled parsing (see the migration note below).
`Module`, `Register`, `RegisterInstance`, and `Field` each used to have their own copies of
these methods; the io_model migration's RM7 slice deleted them outright once nothing called
them standalone any more.

The library's headline feature — that changing one element's size or a constraint automatically
shifts the address of everything after it — is implemented with an Observer/Observable pattern
(`core/_observable.py`, `core/observer/`). Every addressable/sizeable element exposes an
`address_change_notifier` and `size_change_notifier` (`Observable` instances). Elements register
`AddressChangeObserver`/`SizeChangeObserver` adapters on their neighbours (e.g. a module observes its
`previous_element` and the memory space) so that when a neighbour's address or size changes, the
observer calls back into `review_address_change()`/`review_size_change()` on the owning element, which
recomputes its own address/size and, in turn, notifies its own observers. This ripple propagates
through modules → registers → fields (and back up) without any global recalculation pass. When
tracing "why did this address change", follow the `add_observer` calls, not direct method calls.

Constraints (`registermap/core/constraints/_constraints.py`: `AlignmentMemoryUnits`, `FixedAddress`,
`FixedSizeMemoryUnits`) plug into the same mechanism — each attaches a `ConstraintObserver` to the
memory space's notifiers so it can re-validate itself whenever the value it constrains would change,
and elements call `apply_address_constraints`/`apply_size_constraints` (via `ConstraintTable`,
`registermap/core/constraints/_constraint_table.py`) as part of `review_address_change`/`review_size_change`.

`registermap/core/memory/` holds the low-level primitives every structural element is built on:
`MemoryConfiguration` (map-wide memory-unit-bits, address-bits, paging), `AddressableMemoryElement`,
`BitsMemoryElement`. `registermap/core/set/` (`ElementSet`, `FieldSet`, via `SetCollection`)
tracks name-uniqueness of modules/registers/fields across the whole map.

### Export pipeline

`export-map` (`registermap/exporter.py`) loads a YAML register map, then picks a language generator
from `export/exporters.py` (currently `c`, `c++`, `rust` and `svd`, via `CArgumentParser`/`CppArgumentParser`/`RustArgumentParser`/`SvdArgumentParser`). `export/svd/` renders a single CMSIS-SVD `<registermap-name>.svd` file (one peripheral per module instance) instead of templates.
The generator wraps the `RegisterMap`/`Module`/`Register`/`Field` objects in `export/base/*` view
classes (`RegisterMapBase`, etc.) that adapt the internal `__core_data` representation into what
the Jinja2 templates need, and renders per-language templates via `TemplateBase`
(`export/base/template.py`, a `jinja2.Environment` + `PackageLoader`). `export/c/` and `export/cpp/`
hold the C- and C++-specific element/output classes and templates; `export/common_cpp_c/` holds output
logic shared by both (macros, memory, module rendering) since C++ export is a superset of C export.

### Ongoing migration to pydantic (`core/io_model/`)

`registermap/core/io_model/` is the pydantic-based data model (`RegisterMap`,
`MemoryConfiguration`, `ModuleEncapsulation`, `Field` → `FieldData`, `Register` → `RegisterData`, `BitMap`, ...) that now serves as the authoritative storage for `core/elements/`. The migration is substantially complete (landed 2026-09-12 with RM7): all core element classes (`Field`, `Register`, `RegisterInstance`, `Module`, `RegisterMap`) now wrap a pydantic `*Data`/`*Base` model from `io_model` as their real source of truth while still exposing the legacy property-based API for backward compatibility — `core/elements/` callers see no change.

The reference implementation is `core/memory/_configuration.py`, where `MemoryConfiguration` wraps `io_model.MemoryConfiguration` (aliased `MemoryConfigurationBase`) as its real source of truth. Its legacy `from_yaml_data`/`to_yaml_data` methods were removed once RM7 confirmed they had no remaining callers.

`core/constraints/_constraint_table.py`'s `ConstraintTable` follows a narrower variant of the same pattern: its live constraint objects (`AlignmentMemoryUnits`, `FixedAddress`, `FixedSizeMemoryUnits`) carry Observer-based behavior that has no pydantic equivalent, so `io_model.ConstraintCollection` is used only at the YAML serialization boundary (its `to_yaml_data` method is still called live, for constraints mirror encoding), not as the constraints' internal storage. `ConstraintCollection`'s fields carry a legacy-key `pydantic.Field alias` (e.g. `fixed_address` ↔ `fixedAddress`) plus `populate_by_name=True`, so the on-disk YAML shape is unchanged — that aliasing technique is how to preserve an existing on-disk format when migrating to pydantic. Same approach is used throughout `io_model/` for all element types.

When adding or changing fields to a pydantic model in `core/io_model/`, ensure every field that legacy serialized under a camelCase key carries that alias and the `populate_by_name=True` config (so both old and new code loading the file works). When adding or changing any core element's stored attributes, check whether `core/io_model/` already has (or should get) the corresponding pydantic model before extending via the legacy `Parameter`-dict path, and follow the wrapping pattern documented in `design.md` rather than adding new hand-rolled YAML parsing.

### Mixed naming/style conventions

As of `specs/features/completed/013-structure-to-core-elements-migration/`, the `structure/` package no
longer exists — `Module`/`Register`/`RegisterInstance`/`Field` now live under
`core/elements/{module,register,field}/`, each as a private, underscore-prefixed module
(`_module.py`, `_register.py`, `_instance.py`, `_field.py`, `_parameters.py`, `_interface.py`,
public name re-exported from that package's `__init__.py`) matching every other `core/`
subpackage's shape (`core/bits/_bitmap.py`, `core/memory/_configuration.py`, ...). Their
internals — locals, private methods/attributes, constructor and method parameter names — are
now snake_case with full type annotations, same as the rest of `core/`; the old camelCase/
sparse-annotation style that used to live there (and, before that, under `constraints/`, which
is likewise now fully snake_case) is gone.

Since `016`'s PEP-8 cleanup, both `core/` and `export/` are uniformly snake_case with full type
annotations. The main camelCase holdouts are gone (two small pockets, listed below, remain):
`Module.addRegister`/`Register.addField`/
`RegisterInstance.addField` became `add_register`/`add_field`, `RegisterInstance.moduleOffset`
became `module_offset`, and `export/`'s once-camelCase locals, parameters, and private methods
(`sizeType`, `acquireOptions`, `parseArguments`, `outputDirectory`/`createDirectory`,
`licenseTextLines`, ...) were all renamed. A few spellings remain deliberately non-snake_case,
and are not to be "fixed" wholesale:
- `RegisterType`/`FieldType`/`ModuleType` constructor parameters and attributes hold class
  references (types, not values), so they stay PascalCase.
- The `.render(...)` kwargs in `export/common_cpp_c/output/*.py` (`registermapName=`,
  `licenseText=`, `prefixPath=`, `registermapMemoryAlignment=`) and their read sites in the
  Jinja2 templates under `export/c/output/templates/`/`export/cpp/output/templates/` are
  template-context *variable* names, part of the generated-output contract — rename only
  together with the templates, never alone.
- `export/arguments.py`'s positional keeps `metavar="registermapFile"` so the user-facing CLI
  text (`--help`, argparse error messages) stays byte-identical even though the dest is
  `registermap_file`.
- Two small pre-`016` pockets retain camelCase locals untouched: `export/io/yaml/abstract.py`
  (`yamlData` parameter) and `export/io/yaml/stream.py` (`yamlFile` locals) — outside `016`'s
  scope, fine to normalize when next edited.

Match the snake_case style of the file you're editing; new code should not add camelCase.

### Tests

`tests/ci/unit/` mirrors the `registermap/` package layout. Note that
`tests/ci/unit/core/elements/register/common/*.py` (e.g. `fields.py`, `mode.py`, `name.py`) are
shared mixin test classes reused by multiple register-related test suites (`test_register.py`,
`test_register_instance.py`, ...), not directly-collected test modules on their own.
`tests/ci/integration/` covers whole-register-map behaviour: YAML load/save round-trips, the exporter
end-to-end, and cross-element constraint interactions. `tests/manual/` is currently a placeholder.

`tests/ci/export/` test the functioning of register exports to the relevant export languages. For 
now the support export languages are C, C++, Rust & SVD (CMSIS-SVD XML). The YAML registermap export is also tests here.
