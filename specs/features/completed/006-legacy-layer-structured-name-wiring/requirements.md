# Requirements: Legacy Layer `structured_name` Wiring

Status: Complete
Author:
Date:
Related spec(s): `specs/features/completed/005-structured-name-vs-canonical-id/` (introduces
`structured_name` in `core/io_model/`; this spec is its named follow-up, per that spec's
`design.md` "Open questions / risks" and `tasks.md` task 16), `specs/system/004-io-model-migration/`
(the incremental per-class wrapping pattern this spec's design should follow)

**Correction (post-implementation, spec-reviewer audit, 2026-09-13):** this document predates
both `specs/features/completed/013-structure-to-core-elements-migration/` and RM7 of
`specs/system/004-io-model-migration/`. Every `addModule`/`addRegister`/`addField` (camelCase)
below is `013`'s later `add_module`/`add_register`/`add_field` in current code, and every
`structure/elements/` reference already updated above was itself a `013`-era rename (from
`structure/elements/` to `core/elements/`) applied by this audit — the file:line citations at the
old camelCase filenames could not be preserved and were removed rather than guessed at. See
`design.md`'s own correction note for the deeper mechanism drift (RM7 replaced the
`to_yaml_data`/`from_yaml_data`-based plan this spec assumed).

## Problem statement

`specs/features/completed/005-structured-name-vs-canonical-id/` gives every module, register, and field
a permanent `structured_name` identity in `core/io_model/`, and wires internal references
(`FieldData.parent`, `BitMapData.destination_id`) to use it instead of a renameable name. But
that spec deliberately scoped its implementation to `core/io_model/` only (Non-goal 3) — the
legacy `core/elements/` layer, which is what the public Python API
(`RegisterMap()`, `.addModule()`, ...) and `registermap.load`/`save` actually run today, was
left untouched.

Confirmed while verifying `005`'s task 14 (exporter leak-check): the two layers are currently
not connected at all for this purpose. `registermap.exporter.acquireRegisterMap` and the
public `registermap.load`/`save` go through `core/elements/`'s hand-rolled
`from_yamlData`/`to_yamlData`, which never calls `core.io_model.RegisterMap.load` (`005` task
12's backfill/entry point). So today, no module/register/field a user actually creates via the
public API or loads from a real YAML file gets a `structured_name` at all — the identity
`005` built exists, but nothing outside `core/io_model/`'s own tests can reach it. Renaming an
element via the legacy layer still risks exactly the stale-reference problem `structured_name`
was designed to prevent (`FieldData.parent`/`BitMapData.destination_id`-equivalent legacy
fields are still name-derived, per `docs/getting-started-using-yaml.rst`).

**Inventory of the legacy layer's actual mutating operations** (grepped across `registermap/`
and `tests/` for `setName`/`rename`/`__delitem__`/`removeModule`/`removeRegister`/
`removeField`/`discard`/`pop` on module/register/field paths): rename does not exist anywhere
in the public API or its tests — the only rename-related hits at all are in `005`'s own new
`core/io_model` tests, not `core/elements/`. Delete/remove does not exist either: `core/
set/_element_set.py`'s `OrderedSet`/`ElementSet` has `discard`/`remove`/`pop`, but nothing in
`core/elements/` or `core/_registermap.py`/`core/_parameters.py` calls them for module/
register/field removal — they're unused for that purpose today. The only mutating operations
that exist are creation: `RegisterMap.add_module` (`core/_registermap.py:190`),
`Module.add_register` (`core/elements/module/_module.py`), and `Register.add_field`/
`RegisterInstance.add_field` (`core/elements/register/_register.py`,
`core/elements/register/_instance.py`) — line numbers omitted here (spec-reviewer audit,
2026-09-13): `addRegister`/`addField` were also renamed to `add_register`/`add_field` by `013`'s
PEP-8 cleanup, so the specific line numbers this requirements doc originally cited no longer
correspond to the same code. This means the stale-reference risk named
above isn't actually exercisable through the public API yet either — there is no rename to
trigger it. It also means `005`'s FR-5 (rename doesn't change `structured_name`) and FR-6
(delete retires an index permanently) have no legacy-layer operation to attach to right now;
restating them for the legacy layer is deferred, not merely rephrased (see Non-goals, Open
questions).

## Goals

Per `005`'s own leaning and `specs/system/004-io-model-migration/`'s established incremental
philosophy: migrate `core/elements/{module,register,field}/*.py` to wrap `core/io_model`'s
`structured_name`-bearing models class-by-class, reference example
`core/memory/_configuration.py`, so each class's migration can be reviewed/shipped
independently rather than as one large rewrite. Scoped to what the inventory above shows is
actually reachable today: creation-time assignment.

1. Every module, register, and field created through the legacy public API
   (`RegisterMap.add_module`, `Module.addRegister`, `Register.addField`/
   `RegisterInstance.addField`) is assigned a `structured_name` at creation time, by
   constructing (or delegating to) the corresponding `core/io_model` model
   (`ModuleData.create`/`RegisterData.create`/`FieldData.create_local`/`create_global`) rather
   than continuing to exist purely as a `Parameter`-dict element with no `io_model` backing.
2. `registermap.load`/`save` (the public YAML entry points, `export/io/yaml/stream.py`) produce
   and consume a `structured_name` for every module/register/field, sourced from the same
   `core.io_model.RegisterMap.load` backfill path `005` task 12 built — closing the gap task 14
   found (`from_yamlData` never calling it).
3. A legacy-layer element's `structured_name`, once assigned (at creation or via backfill on
   load), is exposed as a read-only property on the wrapping class (mirroring `canonical_id`'s
   existing read-only exposure), so it becomes inspectable without becoming part of the
   `Parameter`-dict/`__getitem__` surface.
4. `FieldData.parent`/`BitMapData.destination_id`-equivalent references produced by the legacy
   layer's YAML output are populated from the referenced element's real `structured_name`,
   matching `005` FR-7, for every reference the legacy layer currently serializes by name.
5. Migration proceeds class-by-class per `004`'s pattern (Module, then Register, then Field —
   see Open questions for `BitMap` sequencing), each shipped and reviewed independently, with
   `core/elements/`'s existing property API (including `canonical_id`) unchanged for
   existing callers.

## Non-goals

1. Not adding rename or delete operations to the legacy public API. None exist today (see
   inventory above) — building them is a prerequisite feature in its own right (its own
   `core/elements/` mutation semantics, `ElementList`/`ElementSet` re-keying, etc.), not
   something to bundle into a wiring spec. `005`'s FR-5/FR-6 (rename/delete stability) therefore
   have no legacy-layer counterpart to implement in this spec; they remain aspirational until a
   future spec adds rename/delete, at which point *that* spec is responsible for preserving
   `structured_name` across the operation it introduces.
2. Not changing the on-disk legacy YAML schema's existing fields or their meaning, per
   `specs/system/004-io-model-migration/` Non-goal 2 — `structured_name` is an additive field,
   never a replacement for the existing name-derived `parent`/`destinationId`-style keys, unless
   a schema change is separately justified.
3. Not revisiting `005`'s counter-persistence design (explicit persisted counters, no
   scan-and-resume) — this spec consumes that design as-is.
4. Not migrating `BitMap` unconditionally in lockstep with `Module`/`Register`/`Field` — see
   Open questions for why its sequencing is undecided rather than assumed.
5. Not adding the exporter regression test `005` task 14 flagged as forward-looking work,
   except for whichever class's migration actually first gives `export/base/*` a reachable path
   to a `structured_name`-bearing model — see Open questions.

## User-facing behaviour

Invisible to the Python API in the common case — `myMap.addModule("module1")` behaves exactly
as today, and continues to return an object with all of its existing properties. The only new
observable surface is a new read-only `structuredName` (or equivalent) property on `Module`/
`Register`/`Field`/`RegisterInstance` (Goal 3), and the legacy YAML output itself: a freshly
created or freshly loaded-and-resaved register map gains `structured_name` values on its
modules/registers/fields, and a field's `parent`/a bitmap's `destinationId` are populated from
`structured_name` rather than (or possibly alongside — see Open questions) the name-derived
values used today. Since rename/delete don't exist in the legacy API (Non-goal 1), there is no
before/after rename example to show yet — that motivating scenario from `005` remains
aspirational until a future spec adds those operations.

## Functional requirements

- FR-1: `RegisterMap.add_module` assigns the newly created `Module` a `structured_name` by
  constructing an `io_model.ModuleData` via `ModuleData.create`, drawing from the `RegisterMap`'s
  shared module/global-field counter (mirrors `005` FR-1).
- FR-2: A global field created through the legacy API draws from that same shared counter via
  `FieldData.create_global` (mirrors `005` FR-2).
- FR-3: `Module.addRegister` assigns the newly created `Register`/`RegisterInstance` a
  `structured_name` via `RegisterData.create`, drawing from a counter scoped to the parent
  `Module` (mirrors `005` FR-3).
- FR-4: `Register.addField`/`RegisterInstance.addField` assigns a local field a `structured_name`
  via `FieldData.create_local`, drawing from a counter scoped to the parent `Register` (mirrors
  `005` FR-4).
- FR-5: `registermap.load` backfills `structured_name` for any module/register/field loaded from
  a pre-`006` YAML file (no `structured_name`/counter data present), by routing through
  `core.io_model.RegisterMap.load` (closing the gap `005` task 14 found) rather than continuing
  to rely solely on `core/elements/`'s hand-rolled `from_yamlData`.
- FR-6: `registermap.save` emits each element's `structured_name` and the counter state needed
  to resume it correctly on a later load (mirrors `005` FR-8's round-trip guarantee, now
  reachable from the public API).
- FR-7: A field's `parent` and a bitmap's `destinationId` in legacy YAML output are populated
  from the referenced element's actual `structured_name`, not reconstructed from its name
  (mirrors `005` FR-7, now wired to the legacy serialization path).
- FR-8: `canonical_id` continues to be computed exactly as today (`core/elements/base/
  _identity.py`) and remains available, unremoved, and unchanged by this migration (mirrors
  `005` FR-9).
- FR-9: Each migrated class (`Module`, `Register`/`RegisterInstance`, `Field`) keeps its
  existing public property API working unmodified for existing callers, per `004`'s wrapping
  pattern — internal storage moves to a wrapped `io_model` instance, but no caller-visible
  method signature changes.

`005`'s FR-5 (rename immutability) and FR-6 (delete retires an index) are intentionally absent
from this list — see Non-goal 1.

## Non-functional requirements

Per `specs/constitution.md` §6: any legacy YAML format change must remain backward compatible
with files that predate this spec, following the same backfill approach `005` task 12 used for
`core/io_model.RegisterMap.load` (FR-5 above).

Per `specs/constitution.md` §4: each migrated class follows the wrapping pattern in `core/
memory/_configuration.py` — holds a private `io_model`-derived instance as its real source of
truth, keeps its own `from_yamlData`/`to_yamlData` in place but marked obsolete once the
pydantic model's serialization covers the same shape, per `004`'s established pattern (not
deleted immediately, since other code/tests may still call them during the transition).

## Non-functional requirements

Per `specs/constitution.md` §6: any legacy YAML format change must remain backward compatible
with files that predate this spec, following the same backfill approach `005` task 12 used for
`core/io_model.RegisterMap.load`.

## Acceptance criteria

- Given a fresh `RegisterMap`, when `add_module("module1")` is called, then the returned
  `Module` has a `structured_name` of `m0`; a second `add_module` call assigns `m1`.
- Given module `m0`, when `addRegister("reg1")` is called on it, then the returned register's
  `structured_name` is `m0.r0`.
- Given register `m0.r0`, when a local field is added via `addField`, then its `structured_name`
  is `m0.r0.f0`.
- Given a global field added after module `m0`, when it's created, then it's assigned `m1`
  (shares the module counter, per FR-2), and a subsequent `add_module` call is assigned `m2`.
- Given a register map built entirely through the legacy public API and saved via
  `registermap.save`, when the resulting YAML is inspected, then every module/register/field
  has a `structured_name`, and every field's `parent`/bitmap's `destinationId` is a
  `structured_name` token rather than a literal name.
- Given a pre-`006` YAML file (no `structured_name`/counter fields at all), when it's loaded via
  `registermap.load`, then it loads successfully and every element receives a freshly assigned,
  non-colliding `structured_name` (FR-5).
- Given a register map loaded from a pre-`006` file, saved, and reloaded again, when a new
  module/register/field is then added, then its assigned index does not collide with any index
  already present in that scope's history (FR-6, round-trip of `005`'s FR-8 guarantee).
- Given each migrated class's existing `tests/ci/unit/core/elements/...` suite, when it's
  re-run after that class's migration, then it passes unchanged (FR-9 — proves the property API
  is unaffected).

## Constitution compliance

Relevant: §4 (pydantic-first — this spec is exactly the "wire the legacy layer per-class
later" step §4/`specs/system/004-io-model-migration/` anticipates), §5 (name scoping — the
shared module/global-field `structured_name` counter this spec wires through must keep
matching the existing shared canonical-id namespace rule it mirrors), §6 (YAML backward
compatibility — FR-5/FR-6 and the non-functional requirement above).

## Open questions

- Migration order: which of `Module`/`Register`/`Field` goes first, and whether `BitMap`
  (which has no `structured_name` of its own — `005` Non-goal 6 — but does hold a
  `destination_id`) needs to move in lockstep with whichever element type it references.
  Leaning `Module` first per Goal 5 (top of the hierarchy, single entry point
  `RegisterMap.add_module`, mirrors `004`'s own reference wrapper `MemoryConfiguration` being
  something `RegisterMap` owns directly) — to be confirmed in `design.md`. `BitMap`'s
  `destination_id` can't be populated correctly until whatever it points at already has a real
  `structured_name`, so `BitMap` likely can't move first regardless of the other three's order.
- Whether the legacy layer's own YAML format should start emitting `structured_name`
  immediately on migration, or only once every consuming class is migrated (avoiding a
  half-migrated file shape in between). Given Non-goal 1 (no rename/delete yet), there's no
  correctness hazard from a half-migrated shape today — nothing consumes `structured_name` for
  anything but round-trip fidelity yet — so incremental emission per migrated class looks safe,
  but this should still be confirmed in `design.md` rather than assumed.
- Whether `005`'s exporter guardrail (`tasks.md` task 14 — currently "no leak path exists,
  confirmed by zero `structured_name` hits under `registermap/export/`") needs its regression
  test added as part of *this* spec's work, since this is the point at which that grep-based
  guarantee stops holding automatically. `005` task 14 already flags this explicitly as
  forward-looking work for whoever picks up this spec. Concretely: the test becomes meaningful
  as soon as `export/base/*`'s view classes gain any reachable path to a `structured_name`-
  bearing `io_model` instance — i.e. as soon as the first class (per the migration-order
  question above) is wrapped — not necessarily only once all of `Module`/`Register`/`Field` are
  migrated.
