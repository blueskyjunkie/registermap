# Requirements: CMSIS-SVD Export

Status: Draft
Author: Russell Smiley
Date: 2026-08-10
Related spec(s): `specs/system/003-export-pipeline/` (this feature is a third `export-map`
language, following the existing `c`/`c++` pattern exactly), `specs/features/
015-cmsis-svd-import/` (split out of the same original combined spec,
`specs/features/007-cmsis-svd-import-export/` — that spec is retired in favour of this one and
`015`; import depends on export's decisions here — target schema version, XML approach — and
owns the cross-feature round-trip acceptance criterion, since it ships second and needs both
directions to exist to test it), `specs/constitution.md` §1, §6, §9

## Problem statement

`registermap` can generate C/C++ source from a register map (`export-map`) but has no way to
produce a CMSIS-SVD file — the de facto standard XML format ARM Cortex-M vendors ship to
describe a part's peripheral/register/field layout, and what IDEs, debuggers, and other vendor
tooling consume. Someone who has built or maintains a register map in `registermap` (e.g. for a
custom IP block or FPGA soft peripheral) has no way to hand it to that tooling, even though
`registermap` already has the address/size/access information such a file needs — all of it
already resolved by the existing propagation mechanism.

This was originally scoped together with CMSIS-SVD *import* (`specs/features/
007-cmsis-svd-import-export/`, now retired) but is split out here as its own, higher-priority
feature: export only needs to *read* the already-resolved domain model through a new `export-map`
language target — it doesn't need to parse or validate untrusted external input, resolve SVD's
default-inheritance rules, or introduce a new top-level package, all of which import does need.
That makes export meaningfully smaller in scope and lower-risk to implement than import, and it
delivers real value on its own (SVD output for IDE/debugger tooling) without waiting on import to
exist.

## Goals

1. Export a `registermap` register map to a CMSIS-SVD XML file that correctly describes the
   map's already-resolved structure, suitable for consumption by ARM tooling.
2. Fit the existing `export-map` pipeline exactly as `c`/`c++` do — same CLI shape, same
   `LanguageParser`/`OutputInterface` contract, same "read the domain model, never recompute it"
   discipline (constitution §9) — rather than a bespoke parallel code path.
3. Produce well-formed XML for arbitrary register/field descriptions and names, including ones
   containing characters that need XML escaping (`&`, `<`, `>`, `"` in free-text `description`
   fields especially).

## Non-goals

1. Full CMSIS-SVD fidelity for concepts `registermap` has no domain-model equivalent for:
   `<cpu>`, `<interrupt>`, `<enumeratedValues>`, `<cluster>`, `modifiedWriteValues`,
   `readAction`, `writeConstraint`. There is nothing in `registermap`'s domain model to source
   these from, so export simply never emits them — this is not data loss requiring a warning
   (contrast `015`'s import direction, which *does* need to warn when it drops something an SVD
   file actually contained).
2. Preserving any particular SVD file's exact XML formatting, attribute ordering, or comments —
   there is no "round trip the same file" concept for export alone; it always generates a fresh
   document from the domain model.
3. CMSIS-SVD schema versions beyond the one this feature targets (see Open questions — a
   decision `015`'s import side inherits from whatever this spec's design.md settles on, so it
   doesn't need to be re-litigated there).
4. `dim`/`dimIncrement` array-peripheral emission from `Module.instances` — flagged as a
   plausible future extension (`Module.instances` already exists for a different purpose, per
   `core/elements/module/_instance.py`), not attempted in v1. A module with multiple instances
   exports each instance as its own `<peripheral>` for now, not a `dim`-arrayed one.
5. SVD *import* in any form — that's `015`'s entire scope. This spec's design must not require
   `015` to exist or land first.

## User-facing behaviour

An addition alongside `export-map`'s existing `c`/`c++` targets, using the same CLI shape:

```bash
export-map mymap.yaml svd output_dir/
# writes output_dir/mymap.svd (registermap-name.svd)
```

No new Python API beyond what driving `export-map`'s existing machinery already provides
(`docs/getting-started-using-python.rst` doesn't currently document a Python-level export
entry point separate from the CLI, and this feature doesn't add one either — consistent with
`c`/`c++`).

## Functional requirements

- FR-1: Export emits one `<peripheral>` per `Module`, with `name` from the module's name,
  `description` from the module's description (when non-empty), and `baseAddress` from the
  module's resolved `base_address`, converted from the map's `memory_unit_bits` to SVD's
  byte-based addressing.
- FR-2: Export emits one `<register>` per `Register` within its owning `<peripheral>`, with
  `name`/`description` from the register, `addressOffset` as the register's resolved address
  minus its owning module's base address (both converted to bytes), and `size` as the
  register's resolved size converted from memory units to bits.
- FR-3: Export emits `access` on each `<register>`, derived from the register's `Modes`
  (`r` → `read-only`, `w` → `write-only`, `rw` → `read-write`) — **new relative to the original
  combined spec's functional requirements**, added here because an SVD file with no `access`
  information at all is missing something any real IDE/debugger consumer expects; `registermap`
  has no "write-once" `Modes` value to round-trip the other direction, so `writeOnce`/
  `read-writeOnce` are never emitted by this feature (only ever consumed on import, per `015`'s
  FR-4-equivalent).
- FR-4: Export emits one `<field>` per `Field` within its owning `<register>`, with
  `name`/`description` from the field, and `bitOffset`/`bitWidth` from the field's `BitMap`
  *source* range (its position within its own register) — not its destination range, which
  describes a different field's perspective when the field is shared/global.
- FR-5: A register with exactly one field spanning its full declared width still emits that
  field explicitly (no special-casing to omit trivial single-field registers) — keeps the
  exported structure a direct, predictable reflection of the domain model rather than an
  inferred simplification.
- FR-6: Export reads only the domain model's already-resolved addresses/sizes (constitution
  §9) — the SVD generator computes nothing itself; every value it writes is read directly off
  an `export/base/*` view class property that already exists for `c`/`c++`.
- FR-7: `<peripheral>` and `<register>` elements are emitted in ascending resolved-address
  order, matching how the domain model itself already orders modules/registers (constitution
  §1) — not required by the SVD schema itself, but keeps generated output stable and readable.
- FR-8: XML-unsafe characters in any emitted text (`name`, `description`) are correctly escaped
  — verified directly (Goal 3), not assumed from using a standard XML writer.

## Non-functional requirements

- Backward compatibility (constitution §6): this feature adds a new *output* format only; it
  requires no new key in `registermap`'s own YAML schema.
- New runtime dependency: none. `registermap` currently depends on `jinja2`, `pydantic`,
  `pyyaml` (`pyproject.toml`); this feature uses the stdlib's `xml.etree.ElementTree` for
  writing, so it adds nothing new (design.md to confirm this holds once implementation specifics
  are pinned down).
- Coverage floor (constitution §8): unit tests under `tests/ci/unit/export/svd/` for the
  domain-model-to-XML-element mapping, and integration tests under `tests/ci/integration/` for
  full-map-to-file generation, maintaining the existing 90% floor.

## Acceptance criteria

- Given a `registermap` register map with a module and register whose addresses have already
  been resolved by the normal propagation mechanism, when exported to SVD, then the emitted
  `<peripheral baseAddress>` and `<register addressOffset>` values match the domain model's
  resolved addresses exactly (converted to bytes).
- Given a register with `mode="rw"`, when exported, then its `<register>` element has
  `access="read-write"`; given `mode="r"`/`mode="w"`, then `access="read-only"`/
  `access="write-only"` respectively.
- Given a field's description contains characters like `&`, `<`, or `"`, when exported, then
  the emitted XML is well-formed and a standard XML parser recovers the original text exactly.
- Given a register map with modules/registers not already stored in address order internally,
  when exported, then the emitted `<peripheral>`/`<register>` elements appear in ascending
  resolved-address order regardless of construction order.

## Constitution compliance

- §1 (order defines address): addressed by FR-7 — emission order follows resolved address, not
  construction order, so exported output never visibly disagrees with the domain model's own
  address-defines-order principle.
- §6 (YAML compatibility): no change to `registermap`'s own YAML schema — this is a new output
  format only.
- §9 (exporter is a consumer): FR-6 is this principle applied directly — export reads
  already-resolved values off existing `export/base/*` view classes, following the same
  discipline `c`/`c++` already follow, and computes nothing new.

## Open questions

- Target CMSIS-SVD schema version — needs an explicit decision in design.md (inherited by
  `015`'s import side once decided here, per this spec's own Related spec(s) note). The original
  combined spec (`007`) left this open and never actually resolved it even in its own design.md;
  resolving it here is this spec's job, not a carry-over assumption.
- Whether SVD export should live under `export/svd/` as a peer of `export/c/`/`export/cpp/`
  (matching how those two are organized directly under `export/`, not a shared top-level
  `registermap/` package) — this is the leaning (see design.md), a deliberate simplification
  versus the original combined spec's single shared `registermap/svd/` package, since export
  alone has no need for SVD's own parsing/validation model at all.
