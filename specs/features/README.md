# Feature Specs

New feature work gets a directory here, named `<NNN>-<kebab-case-slug>/`, where `<NNN>` is
the next unused three-digit number across `system/` and `features/` combined (check both
before picking one — the numbering is a single sequence, not per-directory). E.g. the first
new feature spec after this structure was created is `features/005-<slug>/` (system specs
`001`-`004` already exist).

Each feature directory contains, in this order:

1. `requirements.md` — copy from `../../templates/requirements-template.md`
2. `design.md` — copy from `../../templates/design-template.md`
3. `tasks.md` — copy from `../../templates/tasks-template.md`

See `specs/README.md` for the workflow (agree requirements → agree design → break into
tasks) and `specs/constitution.md` for the principles every design must respect or explicitly
justify deviating from.

Once a feature ships, move its spec directory to `completed/` (keep it whole) — completed `tasks.md` checklists and
the `design.md` they implement are the historical record of what was built and why, which is
more durable and more precise than a commit message.