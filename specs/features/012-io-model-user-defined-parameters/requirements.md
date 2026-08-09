# Requirements: `io_model` User-Defined Parameter Support

Status: Draft
Author:
Date:
Related spec(s): `specs/system/004-io-model-migration/` (the wrapping pattern this gap blocks
the completion of), `specs/features/006-legacy-layer-structured-name-wiring/` (where this gap
was found, in `design.md`'s Alternative 1 — the eventual full-`io_model`-wrap end state for
`Module`/`Register`/`Field`), `docs/user-defined-parameters.rst` (the user-facing feature this
gap affects)

## Problem statement

`structure/elements/{module,register,field}` (and `register/register.py`'s `Register`) each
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

(To be filled in when this spec is picked up. Expected shape: `core/io_model/`'s
`ModuleData`/`RegisterData`/`FieldData` — and possibly `RegisterMap`/`MemoryConfiguration`,
which have no `__userData` equivalent today either and should be checked — gain the ability to
accept, hold, and re-emit arbitrary extra YAML keys not part of their declared schema, without
requiring every possible user key to be enumerated ahead of time, so a class fully wrapping one
of these models (per `004`'s pattern) doesn't regress `docs/user-defined-parameters.rst`'s
guarantee.)

1. ...

## Non-goals

(To be filled in — likely includes: not itself performing the `Module`/`Register`/`Field` full
wrap `006`'s Alternative 1 describes, only unblocking it; not changing
`docs/user-defined-parameters.rst`'s user-facing rules, e.g. the `_`-prefix reservation.)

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

(To be filled in.)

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
