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


<!-- agents:tiny-brain:start -->
<!-- content-hash:167fcfd5d3d5fdf4 -->
# Project

## Architecture

Read [`ARCHITECTURE.md`](ARCHITECTURE.md) first — it is the canonical statement of
*how code is written here*: the clean / hexagonal shape (pure-function core, thinnest
adapters, ports) and the coding principles. The **reasoning** behind structural
decisions lives in `docs/adr/`; the **stack** in `.tiny-brain/analysis.json`. Prefer
the principle; deviate only with an ADR.

## Working on tasks

Before starting work on any tracked task (PRD feature or fix), run
`tiny-brain task start` with the task identifiers, then follow the
instructions the post-commit hook prints after each commit. Git is the
source of truth for phase transitions; the hook derives the next step and
review reminders from the commits you land.

```bash
# RED-first (write a failing test before any implementation):
tiny-brain task start --task 'Exact task description' --fix my-fix-id
tiny-brain task start --task 'Exact task description' --prd my-prd --feature my-feature

# Skip RED for non-testable tasks (see "Manual task types" below):
tiny-brain task start --task 'Exact task description' --fix my-fix-id --phase green
```

After you start a task, commit your work with the conventional prefix
(`test:` for RED, `feat:`/`fix:` for GREEN, `refactor:` for review
fixes). The post-commit hook records each commit and prints the next-step
instruction and review reminders to stdout.

## Manual task types

Two task shapes break out of the standard RED→GREEN→REFACTOR cycle.
Pick deliberately — they answer different questions.

### Shape 1: `--phase green` on a `standard` pipeline (skip-RED)

For tasks where the artifact is real code but has no executable
behaviour to assert on — config files, shell scripts, markdown
and other docs, templates, generated output, infra-as-code.

- Still produces a `feat:` / `fix:` / `chore:` commit.
- Still runs through the standard pipeline (reviews, etc.).
- The skipped phase is **RED only**, not the whole pipeline.

Invocation:

```bash
tiny-brain task start --task 'Exact task description' --fix my-fix-id --phase green
```

### Shape 2: `pipelineType: manual` (external-system gates)

For tasks with no code artifact, where completion is a human
acknowledgement of something outside the repo — "verify staging
deploy works", "acknowledge upstream package release".

**PRDs only — must not be used on a fix.** It lives on a PRD
feature's task block, as its own dispatchable unit. A fix is one
unit, so the gate could only sit *inside* its code work — the
mid-stream human gate rule 6 of `docs/deliverability-rubric.md`
fails a fix for. Split instead, and name where the gate goes
before removing it.

**No code artifact — but a commit IS produced.** The `manual:`
commit recording the nod is the whole terminal signal (status is
git-derived, ADR-0006). No review agents fire. Complete with:

```bash
tiny-brain work task complete <uuid> --reason 'optional completionNote'
```

The uuid is the task block's `id:`. `--reason` is optional, and
must be one line — it rides a `CompletionNote:` commit trailer.

Do **not** instead hand-edit the markdown and `task sync`:
`syncPlanFromMarkdown` keeps the snapshot's entry for a task it
knows, so the edit is discarded and nothing completes. The
dashboard button shares that defect (fix
`manual-complete-writes-markdown-nothing-reads`).

### Anti-patterns — NOT manual tasks

Things that look manual but are not. None of these are
`pipelineType: manual` — they're part of finishing a `standard`
task (or they're not really tasks at all):

- **"Visually verify the UI looks right"** after writing UI
  code. Visual checks are part of finishing the standard task,
  not a separate gate. If the change is reachable in code,
  the gate is automatable — write a test.
- **"Run the test suite" / "Run the linter"** — tooling
  concerns, not gates. The pipeline's review steps already do
  this.
- **"Check the dashboard looks correct"** — same as visual
  verify; either write an assertion or treat it as part of
  the parent task.
- **Any task that changes code.** The test is the diff, not the
  commit — a manual task still lands a `manual:` commit.

### Rule of thumb

If you would commit changed code for this task, it's `standard`
(RED-first for testable behaviour, `--phase green` for non-testable
code). If the work is entirely external to the repo and the only
artifact is a human acknowledgement, it's `pipelineType: manual` —
on a PRD, never a fix. Anything in between is `standard`.

## Listing work

For tracked-work status ("what PRDs are in progress?", "what fixes
are open?") call `tiny-brain work` rather than grepping
`.tiny-brain/progress/`, `docs/fixes/*.md` frontmatter, or `docs/prd/`.
The CLI aggregates exactly those sources and applies the canonical
status rules — manual grep drifts out of sync with completed /
superseded handling.

Common invocations:

```bash
tiny-brain work                                  # everything in progress
tiny-brain work --kind fix --status in_progress  # just open fixes
tiny-brain work --kind prd --status in_progress  # just open PRDs
tiny-brain work --kind fix --status completed    # recently completed fixes
tiny-brain work --kind prd --format detailed     # open PRDs with task detail
```

## CLI surface

The tiny-brain CLI (`tiny-brain`), grouped by area — the commands a human or agent runs
directly. `_`-internal plumbing (git hooks, the pipeline, review agents) is
omitted on purpose; never invoke those by hand. This map is generated from the
command registry, so it always reflects the live CLI.

**Work & tracking**

- `tiny-brain go` — Create a typed worktree for a work item and launch Claude (remote HEAD by default; --local for local HEAD)
- `tiny-brain progress` — Operate on per-clone progress state under <git-common-dir>/tiny-brain/
- `tiny-brain run` — Manage runs: start, list, show, cancel, accept, reject, open, teleport
- `tiny-brain task` — Manage TDD tasks
- `tiny-brain work` — List PRDs and fixes by status (replaces the work MCP tool)
- `tiny-brain worker` — Manage workers: create, list, show, update, delete, probe

**Setup & health**

- `tiny-brain analyse` — Analyse repository tech stack and suggest AI agents
- `tiny-brain config` — Manage tiny-brain credentials (set, show, unset)
- `tiny-brain doctor` — Run toolchain health checks (or --migrate to run source-of-truth migrations)
- `tiny-brain help` — Show help for a command
- `tiny-brain hooks` — Manage TDD git hooks
- `tiny-brain init` — Bootstrap this repo for tiny-brain (preflight, hooks, context, pipeline)
- `tiny-brain mcp` — Start the stdio MCP server (used by MCP clients via tiny-brain mcp)
- `tiny-brain migrate` — Upgrade this repo to the current tiny-brain storage layout
- `tiny-brain repos` — Manage the repo registry (scan)

**Worktrees**

- `tiny-brain worktree` — Manage Claude worktrees

**Dashboard**

- `tiny-brain dashboard` — Manage the dashboard server

**Planning & quality**

- `tiny-brain capability` — Manage installed capabilities
- `tiny-brain quality` — Quality runs (save | history | details | compare | plan | plan-details | implement-plan | detect-analysers | run-analysers | merge-results | assemble-run)
- `tiny-brain spike` — Spike lifecycle commands

**Personas & config**

- `tiny-brain as` — Show current persona, or switch / rename / create a persona
- `tiny-brain personas` — Manage personas (list | create | update | archive | show)
- `tiny-brain recommendations` — Manage recommendations (list | accept | dismiss | restore | graduated)
- `tiny-brain rules` — Manage golden rules (add | list | show | remove)

**Other**

- `tiny-brain agents` — Manage tiny-brain plugin agents
- `tiny-brain complete` — Run the completion pipeline for a fix/feature and mark it complete on all-pass
- `tiny-brain configure` — Detect compatible Claude Code and Codex clients for tiny-brain
- `tiny-brain land` — Land a completed work item onto the target branch (resolve frontier, reconcile, merge, reap)
- `tiny-brain reconcile-branch` — Reconcile a worktree branch onto its base (rebase + recipes + verify), printing the ready-to-land / conflicts / failed outcome

## Identity: slugs and UUIDs

Every tracked item — PRD, feature, fix, spike, and each task — has two names:

- A **slug**: a human-facing kebab-case `id` (e.g. `stable-uuid-identity`,
  `dashboard-sse-fix`). Tasks are referred to by their **description** text.
- A **UUIDv7**: the opaque, stable join key the tooling uses internally
  (`uuid:` in the markdown frontmatter and each task block).

**You never type a UUID.** `tiny-brain work add` generates it and stamps it into the
markdown; `.tiny-brain/` state and the telemetry `events.jsonl` carry it
internally; the commit-msg and post-commit hooks resolve slugs / task
descriptions to it at hook time. Humans and commit messages speak in slugs and
descriptions; the machine speaks in UUIDs.

Consequences for how you work:

- **Create all tracked work through `tiny-brain work add`** (`prd` / `feature` / `fix` /
  `spike` / `task`). It renders the frontmatter — `id`, the generated `uuid`,
  ordering — so you never hand-author `id:` / `uuid:` / `number:` lines.
- The old position-derived `task-{feature}-{n}` / `task-N` ids are **obsolete** —
  they were a derivation-from-shape convention the UUID join replaces.
- In commit `Task:` headers, write the **task description as it appears in the
  markdown**; the hook resolves it to the task's UUID.

The markdown under `docs/` is the source of truth for these UUIDs; the projected
state under `.tiny-brain/` is derived from it.

## Commit Message Format

### CRITICAL: Commit Header Requirements

**BEFORE EVERY COMMIT**, check if you are working on tracked work by running
`tiny-brain work` — do **not** grep `.tiny-brain/progress/` or
`docs/fixes/` for status.

1. **Active PRDs?** `tiny-brain work --kind prd --status in_progress`
2. **Open Fixes?** `tiny-brain work --kind fix --status in_progress`

**If anything matches, you MUST include tracking headers or the commit will be REJECTED.**

### For PRD-tracked work:
```
feat(scope): description

PRD: {prd-id}
Feature: {feature-id}
Task: {task description as it appears in the markdown}

Description of changes...
```

### For Fix-tracked work:
```
feat(scope): description

Fix: {fix-id}
Task: {task description as it appears in the markdown}

Description of changes...
```

The `Task:` value is the **task description as it appears in the markdown** — the
commit-msg hook resolves it to the task's UUID at hook time (see "Identity:
slugs and UUIDs" above). It is no longer a position-derived `task-N` id. Use one
`Task:` header per task; multiple headers in one commit are all tracked against
that SHA. The description must be the **exact** task heading text from the
markdown — the hook trims surrounding whitespace and tolerates escaped
backticks, but does NOT fuzzy-match, so an inexact or reworded header fails to
resolve (the commit is rejected). Copy the heading verbatim.

### Commit Types
| Type | Headers Required? |
|------|-------------------|
| `test:` | Yes |
| `feat:` | Yes |
| `fix:` | Yes |
| `refactor:` | Yes |
| `spike:` | Yes |
| `chore:` | No |
| `untracked:` | No |

**WARNING:** The commit-msg hook will reject commits missing required headers.

Per-commit markdown updates (status, commitSha, fix-resolution YAML) are
emitted by the post-commit hook and the fix skill at the moments they apply —
do not pre-empt them from this file.

## Operational Tracking Directory (.tiny-brain/)

`.tiny-brain/` (working tree) holds the **committed** config every clone and remote
sandbox shares — distinct from per-clone runtime state under `<git-common-dir>/tiny-brain/`
(see below). The split follows **ADR-0020**.

```
.tiny-brain/
├── config.json      # repo config (committed)
├── workers.yaml     # team-shared worker defaults (committed; ADR-0004)
├── analysis.json    # detected tech stack — committed "stack lockfile" (ADR-0020)
└── tech/            # per-technology context files (committed)
```

**Boundary (ADR-0020) — one test:** can it be regenerated from a more primitive source
(git commits, `events.jsonl`, `docs/` markdown)?
- **Committed** (`.tiny-brain/`) — authored / shared / sandbox-required: `config.json`,
  `workers.yaml`, `analysis.json` + `tech/` (the stack lockfile). Checked in.
- **Runtime** (`<git-common-dir>/tiny-brain/`) — regenerable or per-clone: telemetry,
  progress, review records, runs. Never committed (see below).

**UUIDs live in the markdown.** The `docs/` markdown is the source of truth for
every item's `uuid:` — `tiny-brain work add` writes it there. The projected state under
`.tiny-brain/` and the events in `events.jsonl` carry those same UUIDs internally
as the join key, derived from the markdown. You never type a UUID by hand; query
and reference work by slug / task description and let the tooling resolve it (see
"Identity: slugs and UUIDs" above).

### Where runtime state actually lives

Runtime state is rooted at **`<git-common-dir>/tiny-brain/`**, where
`<git-common-dir>` is the output of `git rev-parse --git-common-dir`. In a
normal checkout that resolves to `.git/tiny-brain/`. **In a git worktree it
resolves to the _main_ repo's `.git/tiny-brain/`, not the worktree's**
(overridable via `TB_OPERATIONAL_STATE_DIR`). Canonical layout:

- `<git-common-dir>/tiny-brain/telemetry/events.jsonl` — append-only event log (source of truth for runtime state)
- `<git-common-dir>/tiny-brain/progress/<prd>.json`, `fixes/progress.json`, `spikes/<id>.json` — projected snapshots
- `<git-common-dir>/tiny-brain/reviews/{pending.json,decided/<agent>/<sha>.json}` — review records

**Do not read or write these by hand.** Query state through `tiny-brain`
(`tiny-brain work`, `tiny-brain progress project`, `tiny-brain progress diff`); record reviews via
`tiny-brain _review persist adversarial`, then advance the gate **with `--sha`**.
Guessing the path is how state drifts — looking for `events.jsonl` one
directory too shallow (`.git/tiny-brain/` instead of
`.git/tiny-brain/telemetry/`) reads as "the telemetry chain is dead" when it
is in fact live.

## Worktrees

When you need a git worktree for in-session work, create it under
`.claude/worktrees/` — the gitignored location `tiny-brain go` and the run/worker
machinery already use. `tiny-brain go` creates the worktree for a tracked work
item and launches Claude on it: `tiny-brain go --fix <slug>`, `tiny-brain go
--prd <slug> --feature <slug>`, or `tiny-brain go --spike <slug>`. For an ad-hoc
worktree with no tracked work item, use `tiny-brain worktree create <type>
<slug>`.

**Naming (ADR-0018).** Worktree creation is being standardised on a typed
scheme — branch `<type>/[<runid>/]<slug>`, directory
`.claude/worktrees/<type>/[<runid>-]<slug>`, `<type>` ∈ `{fix, plan, spike}` —
derived by the shared `ensureWorktree` primitive from a `{type, id, runId?}`
descriptor (its `id` field is the work item's slug). The creation paths are
migrating onto it one at a time, so not every path emits typed names yet. See
ADR-0018 for the full convention (run-id semantics, git-derived worktree-ness).

**Migration stance.** Worktrees created under the **old** scheme
(`worktree-<name>` branches, flat `.claude/worktrees/<name>` directories, and
sibling `../<repo>-spike-<slug>` spike dirs) are **left as-is — no live rename.**
Renaming a checked-out worktree's branch orphans it, so existing worktrees keep
their real (old-scheme) names and continue to render under them; only newly
created worktrees adopt the typed scheme, as each creation path migrates.

Never create sibling worktrees parallel to the repo (e.g.
`../<repo-name>-<branch>`). That legacy layout sits outside `.gitignore`,
clutters the parent directory, and shows up as untracked noise. Keeping every
worktree under `.claude/worktrees/` puts them in one ignored, tool-discoverable
place.

## Quality gates

Three rules for every TDD session — workers and interactive sessions alike:

### 1. Trust the pipeline between stages

Between TDD stages, trust the pipeline — don't run `npm test`, `tsc`,
`eslint`, mutation runs, coverage, or any other quality tool between commits.
The pre-commit and commit-msg hooks run them at the right scope and moment.
Running them yourself duplicates work, slows iteration, and produces results
the pipeline may disagree with at edge cases.

### 2. After every RED commit: verify the red is genuine

The commit-msg hook intentionally skips test execution for `test:` commits
(RED tests should fail — gating on failure would make TDD impossible). This
means **nothing in the pipeline verifies that the new assertions actually
fail**. That verification is the agent's job.

After every `test:` (RED) commit:

1. Identify the test files changed by the commit:
   `git diff --name-only HEAD~1..HEAD -- '**/*.test.*'`
2. Run those files as a **single** vitest invocation (never in parallel — OOM
   risk on this repo):
   `npx vitest run path/to/file.test.ts`
3. Confirm at least one new assertion fails, and that pre-existing assertions
   in the same files still pass.

If every new assertion passes, **stop and investigate** before writing GREEN.
Either the test asserts something trivially true, the behaviour already exists,
or the model misread the bug. Don't proceed until the red is explained.

If a pre-existing assertion now fails, the RED commit broke something on the
side — fix it before GREEN.

### 3. At completion: the lanes own the testing

`tiny-brain complete` gates completion on the **work-item lane**: changed
tests + mutation over the item's commits. The **post-land lane** runs the
full regression after landing, holding the item unvalidated until green —
don't duplicate it with a manual run; cross-package reds surface post-land,
fix-forward. Only if no post-land lane is configured, run the full suite
(`npm test`) once before landing.

## Repo data

For the test/lint/build commands, source directories, monorepo packages,
CI platform, runtime version, env files, and detected tooling, read
`.tiny-brain/analysis.json` — the canonical structured analysis the AI assistant
generates on each run. Do not paraphrase fields from there into this file.
<!-- agents:tiny-brain:end -->
