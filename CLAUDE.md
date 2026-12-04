@AGENTS.md


## tiny-brain - start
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
## tiny-brain - end
