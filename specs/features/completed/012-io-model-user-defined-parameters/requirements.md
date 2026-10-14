# Requirements: `io_model` User-Defined Parameter Support

Status: **SUPERSEDED 2026-09-10 by `specs/system/004-io-model-migration/` Group UD (slices
UD0–UD3).** `004` now owns user-defined-parameter handling end to end: UD0 reverses this
spec's `extra="allow"` minimal slice in favour of a declared `userDefined:` sub-member +
`load()` upgrade sweep, and UD1–UD3 add the per-class encode mirrors that were this spec's
Goal 2. See the `004` "## Remaining migration slices" Group UD bullets and its
`requirements.md` Non-goal 2 carve-out. The rest of this file is retained as background and as
the record of the `extra="allow"` slice (`006` task 14 / commit `7e616a7`); do not implement
against it.

**Completed via 004 (2026-10-14):** Goal 1 shipped here (then reversed by UD0); Goal 2 was delivered by `specs/system/004-io-model-migration/` UD1–UD3 (`tasks.md` §26b–26d, all checked). Nothing remains open in this spec.

Historical status: Partially implemented — minimal slice (extra="allow" on `ModuleData`/
`RegisterData`/`FieldData`) landed via `006` task 14's revision.
Author:
Date:
Related spec(s): `specs/system/004-io-model-migration/` (the wrapping pattern this gap blocks
the completion of), `specs/features/completed/006-legacy-layer-structured-name-wiring/` (where this gap
was found, in `design.md`'s Alternative 1 — the eventual full-`io_model`-wrap end state for
`Module`/`Register`/`Field`), `docs/user-defined-parameters.rst` (the user-facing feature this
gap affects)

## Problem statement

`core/elements/{module,register,field}` (and `core/elements/register/_register.py`'s `Register`) each
support arbitrary user-defined YAML parameters: any key present in a module/register/field's
YAML block that isn't one of that class's recognized core keys, and doesn't start with `_`
(reserved for computed/derived values, e.g. `_address`), is preserved verbatim as a generic
`Parameter` in that instance's `__userData` dict and re-emitted on save
(`module.py:477-485`/`521-532`, `register.py` and `field.py` have the equivalent). This is a
documented, user-facing feature (`docs/user-defined-parameters.rst`), not incidental internal
plumbing — a register map author can attach arbitrary metadata to any module/register/field and
expect it to survive a load/save round-trip.

None of `core/io_model/`'s pydantic models (`ModuleData`, `RegisterData`, `FieldData`,
`RegisterMap`, `MemoryConfiguration`, `BitMapData`, `ConstraintCollection`) declare
`model_config = {"extra": "allow"}` (or any other mechanism to accept/hold/re-emit fields
outside their declared schema). Pydantic v2's default `extra="ignore"` behaviour means any
unrecognized YAML key is silently dropped during `model_validate` and never reappears in
`model_dump()` — there is no error, no warning, just data loss.

This was found while writing `006`'s `design.md`, evaluating "give `Module`/`Register`/`Field`
a private `__base: ModuleData`/`RegisterData`/`FieldData` instance and retire `__coreData`
entirely" (that design's Alternative 1 — the actual intended end state `004` is working
towards, deferred out of `006`'s own narrow scope for unrelated reasons). That full wrap cannot
happen as things stand without silently discarding every register map's user-defined parameters
on the next load/save round-trip once it lands — a real backward-compatibility break per
constitution.md §6, not merely a code-quality regression. `006` itself does not touch
`__coreData`/`__userData` (its `structured_name` field lives outside both, per that spec's
`design.md` "Domain model changes"), so this gap does not block `006`, but it does block
whichever future spec attempts the full wrap `006`'s Alternative 1 describes.

## Goals

1. `core/io_model/`'s `ModuleData`, `RegisterData`, and `FieldData` accept, hold, and re-emit
   arbitrary extra keys not part of their declared schema, via `model_validate`/`model_dump`,
   without requiring every possible user key to be enumerated ahead of time. **Landed** (`006`
   task 14's revision) using `pydantic.ConfigDict(extra="allow")` on all three models — the
   "obvious starting candidate" this file's own Open Questions section already flagged,
   confirmed sufficient by a round-trip test on each class (`tests/ci/unit/core/io_model/
   test_module.py::TestModuleDataUserDefinedParameters`, and the equivalent in
   `test_register.py`/`test_field.py`).
2. A future spec doing `006`'s Alternative-1 full wrap of `Module`/`Register`/`Field` around
   these `io_model` classes doesn't regress `docs/user-defined-parameters.rst`'s round-trip
   guarantee. **Not yet verified** — this slice only proves the `io_model` layer itself
   preserves extras; no legacy class has been switched to wrap `ModuleData`/`RegisterData`/
   `FieldData` yet, so the end-to-end guarantee through a real `Module`/`Register`/`Field` is
   still open.

## Non-goals

- Not itself performing the `Module`/`Register`/`Field` full wrap `006`'s Alternative 1
  describes — this slice only unblocks it.
- Not changing `docs/user-defined-parameters.rst`'s user-facing rules (e.g. the `_`-prefix
  reservation) — `extra="allow"` accepts any non-declared key, including one that would
  collide with a `_`-prefixed legacy convention; enforcing that reservation at the `io_model`
  layer, if ever needed, is left to whichever spec does the full wrap.
- Not addressing `RegisterMap`/`MemoryConfiguration` — confirmed out of scope (see Open
  Questions below, already resolved: neither has a `__userData` equivalent, so neither has
  this gap).

## User-facing behaviour

(To be filled in when design work starts.)

## Functional requirements

(To be filled in.)

## Non-functional requirements

Per `specs/constitution.md` §6: any `io_model` change here must not alter what
`docs/user-defined-parameters.rst` promises today (arbitrary non-`_`-prefixed keys round-trip
unchanged) — this spec exists specifically to prevent a *future* regression of that guarantee,
not to loosen or tighten it.

## Acceptance criteria

For this slice (Goal 1): `ModuleData.model_validate(data)` where `data` contains a key not in
the declared schema, followed by `.model_dump()`, reproduces that key/value unchanged. Verified
for all three classes — see `tasks.md`.

## Constitution compliance

Relevant: §4 (pydantic-first / wrapping pattern — this is a prerequisite gap for completing
that pattern on `Module`/`Register`/`Field`), §6 (YAML backward compatibility — the core risk
this spec exists to close).

## Open questions

- Representation: a single catch-all `extra: dict[str, Any]`-style field (pydantic v2's
  `model_config = {"extra": "allow"}`, surfaced via `model_extra`) versus something more
  structured. Needs to account for value types `Parameter` currently accepts generically
  (`export/io/yaml/parameters/encode.py`) and for round-tripping key order.
  `pydantic.ConfigDict(extra="allow")` is the obvious starting candidate but hasn't been
  evaluated against this codebase's actual `Parameter`/YAML encode-decode helpers.
- Whether `RegisterMap`/`MemoryConfiguration` (the two `io_model` models `004` has already fully
  wrapped, per that spec's migration-status table) have the same gap in practice — checked:
  neither `core/_registermap.py` nor `core/memory/_configuration.py` has a `__userData` (or
  equivalent) attribute at all, so those two classes never supported user-defined parameters in
  the first place and their existing full wrap doesn't regress anything. This gap is confirmed
  scoped to `Module`/`Register`/`Field` only.
- Whether this needs to land before or can land independently of whichever future spec performs
  `006`'s Alternative-1 full wrap — leaning "before" (it's a correctness prerequisite, not an
  optional enhancement), but not yet confirmed against that spec's own scoping once it exists.
