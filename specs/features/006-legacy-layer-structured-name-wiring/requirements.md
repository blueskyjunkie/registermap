# Requirements: Legacy Layer `structured_name` Wiring

Status: Draft
Author:
Date:
Related spec(s): `specs/features/005-structured-name-vs-canonical-id/` (introduces
`structured_name` in `core/io_model/`; this spec is its named follow-up, per that spec's
`design.md` "Open questions / risks" and `tasks.md` task 16), `specs/system/004-io-model-migration/`
(the incremental per-class wrapping pattern this spec's design should follow)

## Problem statement

`specs/features/005-structured-name-vs-canonical-id/` gives every module, register, and field
a permanent `structured_name` identity in `core/io_model/`, and wires internal references
(`FieldData.parent`, `BitMapData.destination_id`) to use it instead of a renameable name. But
that spec deliberately scoped its implementation to `core/io_model/` only (Non-goal 3) — the
legacy `structure/elements/` layer, which is what the public Python API
(`RegisterMap()`, `.addModule()`, ...) and `registermap.load`/`save` actually run today, was
left untouched.

Confirmed while verifying `005`'s task 14 (exporter leak-check): the two layers are currently
not connected at all for this purpose. `registermap.exporter.acquireRegisterMap` and the
public `registermap.load`/`save` go through `structure/elements/`'s hand-rolled
`from_yamlData`/`to_yamlData`, which never calls `core.io_model.RegisterMap.load` (`005` task
12's backfill/entry point). So today, no module/register/field a user actually creates via the
public API or loads from a real YAML file gets a `structured_name` at all — the identity
`005` built exists, but nothing outside `core/io_model/`'s own tests can reach it. Renaming an
element via the legacy layer still risks exactly the stale-reference problem `structured_name`
was designed to prevent (`FieldData.parent`/`BitMapData.destination_id`-equivalent legacy
fields are still name-derived, per `docs/getting-started-using-yaml.rst`).

## Goals

(To be filled in when this spec is picked up. Expected shape, per `005`'s own leaning and
`specs/system/004-io-model-migration/`'s established incremental philosophy: migrate
`structure/elements/{module,register,field}/*.py` to wrap `core/io_model`'s
`structured_name`-bearing models class-by-class, reference example
`core/memory/_configuration.py`, so each class's migration can be reviewed/shipped
independently rather than as one large rewrite.)

1. ...

## Non-goals

(To be filled in — likely includes: not changing the on-disk legacy YAML schema as a side
effect per `specs/system/004-io-model-migration/` Non-goal 2, unless a schema change is
separately justified; not revisiting `005`'s counter-persistence design, which this spec
would consume as-is.)

## User-facing behaviour

(To be filled in when design work starts.)

## Functional requirements

(To be filled in. Will need to restate `005`'s FR-5/FR-6/FR-7 in terms of the legacy layer's
actual rename/delete operations — e.g. `Module.setName`, `RegisterMap.__delitem__`-style
paths — once those are inventoried.)

## Non-functional requirements

Per `specs/constitution.md` §6: any legacy YAML format change must remain backward compatible
with files that predate this spec, following the same backfill approach `005` task 12 used for
`core/io_model.RegisterMap.load`.

## Acceptance criteria

(To be filled in.)

## Constitution compliance

Relevant: §4 (pydantic-first — this spec is exactly the "wire the legacy layer per-class
later" step §4/`specs/system/004-io-model-migration/` anticipates), §6 (YAML backward
compatibility).

## Open questions

- Migration order: which of `Module`/`Register`/`Field` goes first, and whether `BitMap`
  (which has no `structured_name` of its own — `005` Non-goal 6 — but does hold a
  `destination_id`) needs to move in lockstep with whichever element type it references.
- Whether the legacy layer's own YAML format should start emitting `structured_name`
  immediately on migration, or only once every consuming class is migrated (avoiding a
  half-migrated file shape in between).
- Whether `005`'s exporter guardrail (`tasks.md` task 14 — currently "no leak path exists,
  confirmed by zero `structured_name` hits under `registermap/export/`") needs its regression
  test added as part of *this* spec's work, since this is the point at which that grep-based
  guarantee stops holding automatically. `005` task 14 already flags this explicitly as
  forward-looking work for whoever picks up this spec.
