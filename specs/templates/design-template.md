# Design: <Feature Name>

Status: Draft | Reviewed | Approved
Implements: `requirements.md` in this directory

## Summary

One or two paragraphs: the approach, in plain language, before any detail.

## Affected components

List concrete modules/classes that will be added or changed, e.g.:

| Component | Change |
|---|---|
| `registermap/structure/elements/register/register.py` | ... |
| `registermap/core/io_model/register.py` | new field `...` |
| `tests/ci/unit/structure/elements/register/...` | new/updated tests |

## Domain model changes

If new state is introduced: what pydantic model in `core/io_model/` owns it, and (per
constitution.md §4) how it's wrapped for the legacy `structure/elements/` API if a legacy
class needs to keep working.

If addresses/sizes are affected: which `Observable`/`AddressChangeObserver`/
`SizeChangeObserver` relationships are added, and what triggers
`review_address_change()`/`review_size_change()`. Sketch the propagation path — e.g. "field
size change → register `review_size_change` → register's `size_change_notifier` →
observing module → module `review_size_change` → ...".

## Constraint interactions

If this feature is affected by, or introduces, a constraint: how does it register with
`ConstraintTable`, and how does it self-validate against the memory space's notifiers
(constitution.md §3)?

## API surface

New/changed Python API (method signatures, new `addX`/`get`/property access) and/or new/
changed YAML keys. For YAML changes, state old-format compatibility per constitution.md §6.

## Alternatives considered

At least one alternative approach and why it was rejected. If there's genuinely only one
reasonable approach, say so and why the alternatives don't apply.

## Export impact

Does this need to be visible in generated C/C++ output? If so, which `export/base/*` view
class exposes it and which template(s) under `export/c/`/`export/cpp/` consume it
(constitution.md §9 — the exporter must not compute anything new here, only render values the
domain model already produced).

## Test plan

Unit tests (`tests/ci/unit/...`, mirroring package layout) and, if this touches whole-map
load/save, the exporter, or cross-element constraint behaviour, integration tests
(`tests/ci/integration/...`). Note any edge cases the tests must cover (empty containers,
constraint conflicts, global vs. local field naming collisions, etc. as applicable).

## Open questions / risks