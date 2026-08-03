# Requirements: Structured Name vs. Canonical Id

Status: Draft
Author: Russell Smiley
Date: 2026-08-03
Related spec(s): `specs/system/001-domain-model-and-propagation/` (canonical id, name scoping
origin), `specs/system/004-io-model-migration/` (structured name lives in `core/io_model/`,
follows the pydantic-first wrapping pattern), `specs/constitution.md` §4, §5, §6

## Problem statement

`core/io_model/_names.py`'s `StructuredName` already exists as a parser/validator for an
`m<N>[.r<N>[.f<N>]]`-shaped token, and is already the declared type of two YAML-persisted
reference fields — `FieldData.parent` (the register a field belongs to) and
`BitMapData.destination_id` (the field a bitmap references). But nothing in the codebase
currently *generates* these tokens: no module, register, or field has its own
`structured_name` identity, and no counter/index-assignment mechanism exists. In practice,
today's only real stable identifier is `canonical_id` (legacy `structure/elements/` layer,
`docs/canonical-names.rst`), which is derived directly from each element's current
user-chosen `name` — so any YAML-persisted reference built from it would break, or need to be
hand-updated everywhere, whenever an element in the chain is renamed. That fragility is
exactly what `structured_name` is meant to prevent, but the mechanism to actually assign and
maintain it doesn't exist yet. `canonical_id` is also limited to modules, registers, and
fields — it does not extend to `BitMapData`, which has no `name` of its own at all (it's an
unnamed mapping record living in a register's `bit_map` list — see
`docs/getting-started-using-yaml.rst`). This does *not* mean bitmap needs a `structured_name`
identity of its own, though: `BitMapData.destination_id` only ever points *at* an existing
named element (a module, register, or field) by that element's `structured_name` — the same
role `FieldData.parent` already plays. Bitmap is a consumer of `structured_name`, never a
subject of one (see Non-goal 6).

## Goals

1. Every module, register, and field is assigned its own stable `structured_name` identity —
   an `m<N>[.r<N>[.f<N>]]`-shaped token — at creation time, drawn from a per-register-map,
   monotonically increasing counter that never reuses a retired index.
2. Modules and *global* fields draw from one shared counter/prefix (`m<N>`), matching
   canonical-id's existing shared namespace (constitution.md §5: global field names share a
   namespace with module names). Registers are numbered (`r<N>`) within their parent module;
   local fields are numbered (`f<N>`) within their parent register.
3. `structured_name` is generated once, at creation, and never changes for the element's
   lifetime — renaming an element (changing its `name`) never changes its `structured_name`.
4. Every YAML-persisted reference from one element to another (today: `FieldData.parent`,
   `BitMapData.destination_id`; any future cross-reference) is expressed via
   `structured_name`, not the element's user-chosen `name` — so renaming an element never
   requires updating any reference to it anywhere in the file.
5. `canonical_id` remains exactly what it is today: a derived, human-readable, renameable
   public identifier built from the current chain of user-given names, computed on demand,
   never stored in YAML, never used as a stable reference key, and never removed from the
   public API.
6. `structured_name` is internal, transitory plumbing — it exists to make YAML edits (renames)
   safe, not something a Python API user is expected to see, construct, or reason about.

## Non-goals

1. No user-facing API for `structured_name` — no `addModule(structured_name=...)` parameter,
   no documented public property akin to `canonicalId`.
2. No change to how `canonical_id` is computed or exposed
   (`structure/elements/base/identity.py`) — this spec adds a parallel identity in
   `core/io_model/`, it doesn't touch the existing one.
3. Not migrating the legacy `structure/elements/` layer's own hand-rolled YAML persistence to
   use `structured_name` as part of *this* spec — scope is the `core/io_model/` pydantic layer
   and its existing `StructuredName`-typed reference fields. Wiring the legacy layer through is
   implementation work tracked in `tasks.md`, following the incremental per-class wrapping
   pattern from `specs/system/004-io-model-migration/`, not a prerequisite here.
4. Not solving cross-register-map references (already out of scope per
   `specs/system/001-domain-model-and-propagation/requirements.md`).
5. Not implementing index reuse/compaction — indices are retired permanently on deletion (see
   FR-6); there is no "shrink the counter" operation.
6. `BitMapData` does not get a `structured_name` identity of its own — a bitmap entry is an
   unnamed, per-register mapping record (`RegisterData.bit_map`), never something else
   references. `BitMapData.destination_id` only ever holds the `structured_name` of the
   module/register/field it points *at* (same role as `FieldData.parent`), per FR-7.

## User-facing behaviour

Invisible to the Python API in the common case — `myMap.addModule("module1")` behaves exactly
as today. The observable difference is in the YAML file: a field's `parent` key and a
bitmap's `destination_id` key are `m0.r0`-style tokens instead of literal names. Renaming
`module1` to `renamed_module` (via the Python API followed by a save, or a direct YAML edit)
leaves every `structured_name`-based reference untouched, while everywhere `canonical_id`/name
is used (error messages, exporter output, `myMap['element']['renamed_module.someRegister']`
lookups) reflects the new name immediately.

## Functional requirements

- FR-1: On creation, each `Module` is assigned the next available index from its
  `RegisterMap`'s shared module/global-field counter, formatted `m<N>`.
- FR-2: On creation, each *global* `Field` is assigned the next available index from that same
  shared counter (not a separate one) — i.e. modules and global fields draw from one
  interleaved sequence, per constitution.md §5's existing shared canonical-id namespace.
- FR-3: On creation, each `Register` is assigned the next available index from a counter
  scoped to its parent `Module`, formatted `r<N>`; its full `structured_name` is
  `<parent module's m<N>>.r<N>`.
- FR-4: On creation, each *local* `Field` is assigned the next available index from a counter
  scoped to its parent `Register`, formatted `f<N>`; its full `structured_name` is
  `<parent register's m<N>.r<N>>.f<N>`.
- FR-5: An element's `structured_name` is immutable for its lifetime — renaming the element
  never changes it, and there is no public operation that reassigns it.
- FR-6: Deleting an element retires its index permanently — the counter it was drawn from
  never reissues that value, even across a YAML save/reload round-trip, and even if the
  deleted element held the current highest index in its scope.
- FR-7: `FieldData.parent` and `BitMapData.destination_id` are populated from the referenced
  element's actual assigned `structured_name` at the point a reference is created, not
  reconstructed independently from names.
- FR-8: Loading a YAML file must correctly resume every counter above whatever it would need
  to be to satisfy FR-6, so elements created after a load never collide with — or reuse — any
  index ever assigned within that file's history, including one belonging to a since-deleted
  element that held the highest index in its scope. (See `design.md` for why "scan the file
  for the current max and resume from there" does *not* satisfy this on its own.)
- FR-9: `canonical_id` continues to be computed exactly as today and remains available and
  unremoved from the public API.
- FR-10: A `structured_name` value is validated strictly against its component shape
  (`m<digits>`, optionally `.r<digits>`, optionally `.f<digits>`) — free-text names are never
  accepted as a `structured_name`, and a value with valid content followed by anything
  unrecognized (e.g. `m0.r0.f0garbage`) is rejected rather than silently truncated to its
  valid prefix. **Implemented**: `core/io_model/_names.py`'s `StructuredName` already enforces
  this (component patterns tightened from a generic free-text `NAME_PATTERN` to strict
  `m\d+`/`r\d+`/`f\d+`, and parsing uses `re.fullmatch` rather than `re.match`) — done ahead of
  the rest of this feature since it's a small, self-contained foundation the counter-assignment
  work (FR-1–FR-4) builds on. See `tasks.md` task 1.

## Non-functional requirements

- Per constitution.md §6 (YAML backward compatibility): existing YAML files that predate this
  feature (no `structured_name`/counter data at all) must still load successfully. A
  migration/backfill path — assigning fresh indices to legacy elements on first load — is
  required, not a hard error on old files.
- Per constitution.md §4 (pydantic-first): `structured_name` as an element's own identity is
  added directly to `core/io_model/` models (`ModuleData`, `RegisterData`, `FieldData`); it has
  no legacy `structure/elements/` equivalent to preserve compatibility with.
- Counter state must be durably part of what's persisted with the register map — see FR-8 and
  `design.md` for why a derived-on-load approach is insufficient by itself.

## Acceptance criteria

- Given a fresh `RegisterMap`, when a module is added, then it's assigned `m0`; a second
  module is assigned `m1`.
- Given module `m0` and a global field added after it, when the global field is created, then
  it's assigned `m1` (shares the module counter per FR-2), and a *subsequent* module is
  assigned `m2`.
- Given a register added to module `m0`, then its `structured_name` is `m0.r0`; given a local
  field added to that register, then its `structured_name` is `m0.r0.f0`.
- Given an element is deleted and a new element of the same kind/scope is created afterward,
  then the new element's index is strictly greater than the deleted element's index — even
  when the deleted element held the highest index in that scope.
- Given a register map is saved to YAML and reloaded, when a new element is then added, then
  its assigned index does not collide with, or reuse, any index ever present in that scope's
  history, regardless of gaps left by prior deletions.
- Given a field is renamed (Python API or YAML edit) and the register map is saved, then every
  `structured_name`-based reference to that field is unchanged, while `canonical_id`-based
  lookups reflect the new name.
- Given a YAML file with no existing `structured_name` values (a pre-feature file), when it's
  loaded, then it loads successfully and every element receives a freshly assigned
  `structured_name` consistent with FR-1 through FR-4.

## Constitution compliance

- §4 (pydantic-first): new identity fields land in `core/io_model/`, not hand-rolled in
  `structure/elements/`.
- §5 (name scoping): the shared module/global-field structured-name counter directly mirrors
  the existing shared canonical-id namespace rule.
- §6 (YAML backward compatibility): explicitly the subject of the migration requirement above.

## Open questions

- Exact persisted representation of counter state — resolved in `design.md` (a real
  correctness subtlety, not a minor implementation detail — see that document's Alternatives
  Considered).
- Whether `structured_name` needs any surface at all beyond internal plumbing (e.g. for
  debugging/tooling) — leaning fully internal per Non-goal 1, to be confirmed if a concrete
  need surfaces during implementation.
