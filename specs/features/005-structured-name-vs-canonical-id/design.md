# Design: Structured Name vs. Canonical Id

Status: Draft
Implements: `requirements.md` in this directory

## Summary

Add a `structured_name: StructuredName` identity field to `core/io_model`'s `ModuleData`,
`RegisterData`, and `FieldData`, assigned by per-scope monotonic counters at creation time.
The counters themselves are **persisted explicitly** (not derived by scanning the file on
load) — this is the one genuinely subtle correctness decision in this design, explained below.
`FieldData.parent` and `BitMapData.destination_id` are wired to be populated from the
referenced element's real `structured_name`. `canonical_id` (legacy `structure/elements/`
layer) is untouched — the two identities coexist: `canonical_id` is derived and renameable,
`structured_name` is assigned once and permanent.

## Affected components

| Component | Change |
|---|---|
| `registermap/core/io_model/_names.py` | **Done**: component patterns tightened from the old generic free-text `NAME_PATTERN` to strict `m\d+`/`r\d+`/`f\d+` (`MODULE_GLOBAL_FIELD_PATTERN`/`REGISTER_PATTERN`/`FIELD_PATTERN`), parsing switched from `re.match` to `re.fullmatch`, `StructuredName.from_indices(module_global_field, register=None, field=None)` added, and three stateless staticmethods added — `next_module_global_field(next_index)`, `next_register(module_global_field, next_index)`, `next_field(register, next_index)` — each taking the caller's *current* persisted counter value and returning `(new_structured_name, incremented_counter)`. No hidden state: the persisted `int` field on the owning pydantic model (see the `registermap.py`/`module.py`/`register.py` rows below) remains the sole source of truth: the staticmethods are pure functions over it, not a stateful generator/iterator object, per the correctness reasoning in "Why counter state must be persisted explicitly" below — an in-object generator can't be what's actually persisted to YAML either way. Nothing left to do in this file for the counter-assignment work (tasks 4–7) to build on. |
| `registermap/core/io_model/registermap.py` | **Done**: `RegisterMap` gains `next_module_global_field_index: int = 0` (the shared module/global-field counter), and `RegisterMap.load(data: dict) -> RegisterMap` — backfills `structured_name` for legacy documents (FR-8), walking `modules` → `registers` → `bit_fields` on a deep copy, writing consumed counter values back onto the owning dict at each level so a freshly loaded map's counters correctly reflect indices already in use. See `tasks.md` task 12 for the scoping notes (what did and didn't need backfill logic, and why). |
| `registermap/core/io_model/module.py` | **Done**: `ModuleData` gains required `structured_name: StructuredName`, `next_register_index: int = 0` (this module's own register counter), and a `ModuleData.create(next_module_global_field_index, **kwargs)` factory. |
| `registermap/core/io_model/register.py` | **Done**: `RegisterData` gains required `structured_name: StructuredName`, `next_field_index: int = 0` (this register's own local-field counter, added alongside `structured_name` though its consumer — local-field creation — is task 8), and a `RegisterData.create(module_global_field, next_register_index, **kwargs)` factory wrapping `StructuredName.next_register` (FR-3). |
| `registermap/core/io_model/field.py` | **Done**: `FieldData` gains required `structured_name: StructuredName`. `FieldData.create_global(next_module_global_field_index, **kwargs)` draws from the shared `RegisterMap` counter (FR-2), hard-coding `parent=None`. `FieldData.create_local(register, next_field_index, **kwargs)` draws from the parent register's counter (FR-4), hard-coding `parent=str(register)` — since the register argument is already required for `StructuredName.next_field`, this satisfies FR-7's parent-wiring directly. Confirmed via `tasks.md` task 10 that `create_global`/`create_local` are the *only* places `parent=` is set for `core.io_model.FieldData` anywhere in production code — FR-7 is fully covered, not just covered for one path among several. `field_parent`'s validator was changed to allow `None` (previously always rejected it — see `tasks.md` task 6 for why that was a correctness fix, not a design choice made here). |
| `registermap/core/io_model/bitmap.py` | **Done**: `BitMapData.create(target, destination, source) -> BitMapData` wraps `destination_id=str(target)`, avoiding the same string-input gotcha `ModuleData`/`RegisterData`/`FieldData`'s factories already work around. No counter involved — `target` only ever references an existing element's `structured_name` (Non-goal 6), so `create` returns a plain `BitMapData`, not a `(BitMapData, int)` pair. |
| `tests/ci/unit/core/io_model/` | new tests for counter assignment, retirement-on-delete (including the highest-index case), resume-on-load, legacy-file migration |
| `tests/ci/unit/core/io_model/test_registermap.py` | **Done**: rename round-trip test (`TestRegisterMapRenameRoundTrip`) — save → rename → save → reload → confirm references intact. Placed under `tests/ci/unit/core/io_model/` rather than `tests/ci/integration/` (the location this table originally named) because it exercises only the `core/io_model` pydantic layer, with no real file I/O and no legacy `structure/elements/` involvement — the same shape as the existing `TestRegisterMapLoad` class in that same file. See `tasks.md` task 13 for the full scoping note, including why `name` stands in for `canonical_id` here. |
| `registermap/structure/elements/{module,register,field}/*.py` | not touched by this spec's implementation scope (see Non-goal 3) — a future spec wires the legacy layer through, following `specs/system/004-io-model-migration/`'s per-class wrapping pattern |

## Domain model changes

This spec *is* the domain model change described above.

## Counter mechanism

Three counter scopes, each a plain persisted integer, each only ever incremented:

1. **Module/global-field counter** — one per `RegisterMap`, shared by `addModule` and
   global-field creation (FR-1, FR-2).
2. **Register counter** — one per `Module`, incremented by that module's `addRegister` (FR-3).
   Two different modules can each have an `r0` — they're disambiguated by the module prefix
   (`m0.r0` vs. `m1.r0`), matching `STRUCTURED_NAME_PATTERN`'s nested-dot structure.
3. **Local-field counter** — one per `Register`, incremented by that register's local
   `addField` (FR-4). Global fields never touch this counter — they go through the shared
   module/global-field counter instead, since a global field's `structured_name` is a bare
   `m<N>` token (no `.r<N>.f<N>` suffix), matching `STRUCTURED_NAME_PATTERN`'s
   `module_global_field`-only form.

## Why counter state must be persisted explicitly, not derived by scanning

The obvious-looking alternative — don't persist a counter at all, just scan every
`structured_name` present in a loaded file and resume each scope's counter at
`(max index seen) + 1` — **does not satisfy FR-6/FR-8** and was seriously considered before
being rejected. Concrete failure case:

```
create m0, m1, m2                  # module counter now at 3
delete m2                          # file now contains only m0, m1
save, then reload later
"scan and resume" sees max=1 -> counter resumes at 2
create a new module -> assigned m2  # BUG: reissues the exact index just retired
```

If `m2` had been referenced anywhere that reference was itself later removed too (the normal
case when you delete an element and everything that pointed at it), this looks harmless in
isolation. But it silently defeats the actual guarantee FR-6 promises — "permanently retired,
monotonic, never reused" — the moment *any* external state (a person's memory, a cached
export, a half-finished edit, another branch) still refers to the old `m2` and a *new,
unrelated* `m2` now exists to be silently resolved instead. This is exactly the class of bug
`structured_name` exists to prevent one level up (stale name-based references silently
resolving wrong); a derived-counter implementation would just move the same bug into the
counter itself. Scanning-based resume is only safe if deletions are guaranteed to never remove
the current maximum — which is not a guarantee this feature can make.

**Chosen approach**: persist the next-available index explicitly at each scope
(`next_module_global_field_index` on `RegisterMap`, `next_register_index` on each `ModuleData`,
`next_field_index` on each `RegisterData`). These fields are monotonic by construction — they
only ever increment, deletion never touches them, and reload simply restores whatever value
was last saved. This trades a small amount of extra persisted state for an actual correctness
guarantee instead of one that merely holds in the common case.

## Backward compatibility (legacy YAML without structured_name)

**Done** (`tasks.md` task 12). A YAML document that predates this feature has no
`structured_name` or counter fields at all. `RegisterMap.load(data)` treats their absence as
"start every counter at 0" and assigns each missing `structured_name` in file-encounter order.

One correction to how this was originally described here: the plan below said load should
"go through the same assignment path as creation" (i.e. literally call
`ModuleData.create`/`RegisterData.create`/`FieldData.create_local`/`create_global`). The actual
implementation doesn't do that — it walks the raw dict directly, calling the same underlying
`StructuredName.next_*` staticmethods those factories wrap, then does one `model_validate` over
the whole tree at the end, rather than constructing and re-assembling model instances one
factory call at a time. This still gives every index the identical assignment logic creation
uses (same primitives, same ordering rules), it just doesn't route through the `create*`
methods themselves — a cleaner fit for "backfill fields in an existing nested structure" than
forcing it through APIs shaped for "construct one new element at a time."

## API surface

No new public Python API (Non-goal 1). Internally, `core/io_model/_names.py`'s
`StructuredName.from_indices(module_global_field: int, register: int | None = None, field: int
| None = None) -> StructuredName` is the construction path from integer indices, used by the
counter-assignment code in tasks 3–6 (module/register/field creation never hand-formats a
`structured_name` string directly).

## Alternatives considered

1. **Scan-and-resume counters instead of persisting them** — rejected; see the correctness
   analysis above. This is the central decision of this design, not a minor implementation
   detail.
2. **UUID-based identity instead of index-based `m<N>.r<N>.f<N>`** — rejected: the user
   explicitly specified the index-based scheme, and UUIDs would be far less readable in YAML
   diffs/reviews for a project whose files are hand-edited and reviewed by IC/firmware
   engineers.
3. **Reusing freed indices (compaction)** — rejected per an explicit requirement (FR-6): index
   reuse risks a stale reference silently resolving to a different, later element, which is
   precisely the failure mode this feature exists to prevent.
4. **Separate prefix/counter per element kind** (e.g. `g<N>` for global fields instead of
   sharing `m<N>` with modules) — rejected per an explicit requirement (FR-2), to stay
   consistent with canonical-id's existing shared module/global-field namespace
   (constitution.md §5).

## Export impact

None directly — `structured_name` is purely a YAML/domain-model persistence concern.
`canonical_id` and user-given `name`s remain what's used anywhere user-facing, including
generated C/C++/Rust symbol names. Worth an explicit guardrail: exporter output
(`export/base/*`, `export/c`, `export/cpp`, and the proposed Rust exporter) must never surface
a raw `structured_name` token (`m0.r1.f2`) as part of a generated symbol — those need to stay
human-meaningful. Tracked as a verification task, not expected to require any exporter code
change since exporters currently have no reason to touch `structured_name` at all.

## Test plan

- Unit tests per counter scope: module counter, global field sharing the module counter
  (interleaved sequence), register counter scoped per-module, local-field counter scoped
  per-register.
- **Done** — the specific regression case from "Why counter state must be persisted
  explicitly" above: delete the highest-indexed element in a scope, create a new element,
  assert its index is strictly greater than the deleted one. Present for all three scopes
  plus the cross-class module/global-field case (`tasks.md` task 9); all four passed with no
  production code change, confirming retirement-on-delete holds by construction. **Not yet
  covered**: the reload variant of this same case (delete, save, reload, create) — that
  needs task 12's YAML load/save wiring to exist first, and is a natural addition to task 13's
  integration test once it does.
- Backward-compatibility test: a hand-written legacy-shaped YAML fixture (no
  `structured_name`/counter fields) loads successfully and every element receives a valid,
  non-colliding `structured_name`.
- **Done** (`tasks.md` task 13) — save → rename an element → save → reload → confirm
  `structured_name`-based references (a bitmap's `destination_id`, a field's `parent`) are
  unchanged. One wording correction versus how this bullet originally read: not quite
  "`canonical_id`-based lookups reflect the rename," since `core/io_model` has no
  `canonical_id` of its own (that's a legacy `structure/elements/` concept, Non-goal 3) — the
  test instead checks that `name` (what `canonical_id` is derived from in the legacy layer)
  reflects the rename, stating that substitution explicitly in a code comment. Lives in
  `tests/ci/unit/core/io_model/test_registermap.py`, not `tests/ci/integration/` as originally
  sketched above — see the Affected-components table and `tasks.md` task 13.

## Open questions / risks

- **Resolved** (`tasks.md` task 16): legacy `structure/elements/` layer wiring is deferred to
  a follow-up spec, `specs/features/006-legacy-layer-structured-name-wiring/`, rather than
  pulled into this spec's implementation. This confirms the leaning already stated above,
  reinforced by a concrete finding from this spec's own task 14: the legacy layer and
  `core/io_model/` are not connected for this purpose today at all (`registermap.load`/`save`
  never calls `core.io_model.RegisterMap.load`), so wiring them together is a real migration
  in its own right — matching `specs/system/004-io-model-migration/`'s incremental
  per-class-wrapper philosophy, not a small addition to bolt onto this spec.
