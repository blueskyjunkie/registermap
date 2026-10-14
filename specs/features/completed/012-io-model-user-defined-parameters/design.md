# Design: `io_model` User-Defined Parameter Support (minimal slice)

Status: **SUPERSEDED 2026-09-10** by `specs/system/004-io-model-migration/` Group UD — `004`
now owns this. The `extra="allow"` approach designed here is reversed by `004`'s UD0 in favour
of a declared `userDefined:` sub-member. Retained as background; see `requirements.md`'s Status
line.
Implements: `requirements.md` Goal 1 in this directory (as shipped in commit `7e616a7`)

## Scope of this design

Only Goal 1: make `ModuleData`/`RegisterData`/`FieldData` preserve arbitrary extra YAML keys
through `model_validate`/`model_dump`. This was pulled out of `012`'s full (still-draft) scope
as a standalone prerequisite by `specs/features/completed/006-legacy-layer-structured-name-wiring/`'s task
14 revision, which needed it to safely attempt full `io_model` field aliasing without risking
the data-loss regression `012`'s requirements.md's Problem statement describes. Goal 2
(verifying a real full wrap of `Module`/`Register`/`Field` doesn't regress the guarantee) is
deferred until a spec actually attempts that wrap.

## Approach

`pydantic.ConfigDict(extra="allow")` on all three models — the "obvious starting candidate"
requirements.md's Open Questions section already named. No custom `extra: dict[str, Any]` field
or other structured representation was needed: pydantic v2's built-in `extra="allow"` already
stores unrecognized input keys as ordinary instance attributes (accessible via `model_extra`)
and re-emits them from `model_dump()` in their original position relative to other fields,
which is exactly what `docs/user-defined-parameters.rst`'s round-trip guarantee needs. No
evaluation against a more structured representation was necessary once this was confirmed
sufficient by direct test.

## Verification

One round-trip test per class (`model_validate` with an extra key, then `model_dump`, assert
the key/value survived unchanged) — `tests/ci/unit/core/io_model/test_module.py`,
`test_register.py`, `test_field.py`, each a new `Test*DataUserDefinedParameters` class. Written
test-first (confirmed `KeyError` before the `model_config` change, confirmed passing after).

## Non-goals reaffirmed

This does not make any legacy `Module`/`Register`/`Field` class actually wrap `ModuleData`/
`RegisterData`/`FieldData` — `__core_data`/`__user_data` are untouched. It only proves the
`io_model` layer itself no longer has the silent-data-loss gap requirements.md describes, so a
future full-wrap spec (or `006`'s revised task-14 full-aliasing approach) can build on it
without reintroducing that regression.
