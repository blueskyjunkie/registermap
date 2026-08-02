# Spec-Driven Development for `registermap`

This directory is the home for `registermap`'s specifications. It has two jobs:

1. **Capture what the system already does.** `system/` holds retroactive specs for the
   major subsystems that exist today (domain model + address/size propagation, constraints,
   the export pipeline, the ongoing `io_model` migration). These are a snapshot of *what is*,
   written down so a design decision doesn't only live in code and commit history.
2. **Give new work a spec-first path.** `templates/` holds the requirements/design/tasks
   templates used to plan new features *before* writing code. `features/` is where those
   specs live, one directory per feature.

`constitution.md` holds the non-negotiable project principles a spec (and its implementation)
must respect — most of it is a distillation of `/CLAUDE.md`, kept here so specs can be
checked against it directly.

## Workflow for new work

For anything more than a trivial change, work through three documents in order, in a new
directory under `features/` (see `features/README.md` for naming):

1. **`requirements.md`** — what problem is being solved and for whom, expressed as
   testable acceptance criteria. No implementation detail. Copy from
   `templates/requirements-template.md`.
2. **`design.md`** — how the requirements will be met: which existing classes/modules are
   touched, new types introduced, how the change fits the observer/observable propagation
   mechanism or the `io_model` pydantic layer where relevant, and alternatives considered.
   Copy from `templates/design-template.md`.
3. **`tasks.md`** — the design broken into a checklist of small, independently testable
   steps, roughly in implementation order. Copy from `templates/tasks-template.md`.

Get requirements agreed before writing design; get design agreed before writing tasks. Each
document should be reviewable on its own — a reviewer shouldn't need the code to understand
*why*, only to confirm *how*.

Specs are living documents while a feature is in progress and historical record once it
ships — update them if the implementation diverges from the plan, don't let them silently
go stale.

## Directory layout

```
specs/
├── README.md               this file
├── constitution.md         non-negotiable project principles
├── templates/               templates for new feature specs
│   ├── requirements-template.md
│   ├── design-template.md
│   └── tasks-template.md
├── system/                  retroactive specs for existing subsystems
│   ├── 001-domain-model-and-propagation/
│   ├── 002-constraints/
│   ├── 003-export-pipeline/
│   └── 004-io-model-migration/
└── features/                 specs for new/in-progress feature work
    └── README.md
```

## Relationship to `/CLAUDE.md`

`/CLAUDE.md` is operational guidance for an agent working in this repo (commands, where
things live, which conventions apply where). `specs/` is about *decisions*: what a
subsystem or feature is required to do, and why it's built the way it's built. When the two
would conflict, `/CLAUDE.md` wins for "how do I work in this repo today"; a spec wins for
"what was this feature actually supposed to do."
