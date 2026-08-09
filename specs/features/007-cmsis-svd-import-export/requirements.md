# Requirements: CMSIS-SVD Import/Export

Status: Draft
Author: Russell Smiley
Date: 2026-08-08
Related spec(s): `specs/system/003-export-pipeline/` (existing render pipeline this feature's
export side should follow the pattern of), `specs/system/004-io-model-migration/` (new
persistent data should be modeled in `core/io_model/` first, per constitution.md §4),
`specs/constitution.md` §1, §4, §6, §9

## Problem statement

`registermap` can only get a register map into or out of two forms today: its own YAML format
(read/write) and generated C/C++ source (write only, via `export-map`). CMSIS-SVD is the
de facto standard XML format ARM Cortex-M vendors ship to describe a part's peripheral/
register/field layout, and it's what IDEs, debuggers, and other vendor tooling consume.

Two groups of users hit this gap today:

- Someone starting from a vendor-supplied `.svd` file (the common case for a real MCU) has no
  automated way to turn it into a `registermap` YAML map — they must hand-transcribe every
  peripheral, register, field, address, and reset value, which is slow and error-prone for
  parts with hundreds of registers.
- Someone who has built or maintains a register map in `registermap` (e.g. for a custom IP
  block or FPGA soft peripheral) has no way to produce an SVD file, so they can't get
  IDE/debugger register views or hand it to tooling that expects CMSIS-SVD, even though
  `registermap` already has the address/size/access information such a file needs.

## Goals

1. Import a CMSIS-SVD XML file and produce a `registermap` register map (in-memory
   `RegisterMap` and/or its YAML serialization) with an equivalent module/register/field
   structure, preserving addresses, sizes, access modes, reset values, and descriptions for
   the subset of SVD this feature supports (see Non-goals).
2. Export a `registermap` register map to a CMSIS-SVD XML file that correctly describes the
   map's already-resolved structure, suitable for consumption by ARM tooling.
3. Round-trip stability for the supported subset: SVD → `registermap` → SVD produces a
   structurally equivalent document (same peripherals/registers/fields/addresses/sizes/
   access/reset values), not necessarily byte-identical XML.
4. Surface, rather than silently discard, anything encountered on import that
   `registermap`'s domain model has no place for.
5. Validate an SVD file's structure before attempting to build a register map from it, and
   fail with a clear file/element-level error rather than a partially-built map.

## Non-goals

1. Full CMSIS-SVD fidelity for concepts `registermap` has no domain-model equivalent for:
   `<cpu>`, `<interrupt>`, `<enumeratedValues>`, `<cluster>`, `modifiedWriteValues`,
   `readAction`, `writeConstraint`. These are dropped on import and omitted on export, always
   with an explicit warning (Goal 4) — never invented or silently ignored.
2. Preserving SVD's exact XML formatting, attribute ordering, or comments across a round trip.
3. Supporting SVD schema versions other than the one version this feature targets (design.md
   to pick and record the target CMSIS-SVD schema version).
4. Live/watch two-way sync between an SVD file and a `registermap` YAML file.
5. Interactive conflict-resolution tooling for import errors — errors are reported, not
   fixed up automatically or via a prompt.
6. Expanding SVD `derivedFrom` peripheral/register/field inheritance or `dim`/`dimIncrement`
   arrays automatically (see Open questions — resolving this is deferred to design.md, but
   whatever is decided, "silently produce a plausible-looking but wrong map" is out of scope
   either way).

## User-facing behaviour

Exact CLI/API shape is an open question for design.md (see below), but the target shape from
the Python API is something like:

```python
from registermap.core._registermap import RegisterMap

registermap = RegisterMap.from_svd("stm32f4.svd")
registermap.save("stm32f4.yaml")
```

and, in the other direction, an addition alongside `export-map`'s existing `c`/`c++` targets,
e.g.:

```bash
export-map stm32f4.yaml svd -o stm32f4.svd
```

so producing an SVD file uses the same entry point and options users already have for
producing C/C++ output, rather than a wholly separate tool users have to discover.

## Functional requirements

- FR-1: An SVD `<peripheral>` imports to a `Module`: `name` → module name, `description` →
  module description, `baseAddress` → a `FixedAddress` constraint on the module (constitution
  §1 — SVD addresses are explicit, so they must come in as a constraint, not by reordering
  modules to fake the address via propagation).
- FR-2: An SVD `<register>` imports to a `Register`: `name` → register name, `description` →
  register description, `addressOffset` (relative to its peripheral's `baseAddress`) → a
  `FixedAddress` constraint on the register, `size` → a `FixedSizeMemoryUnits` constraint
  (converted from bits to the map's `memory_unit_bits`), `access` → `Modes` (FR-4).
- FR-3: An SVD `<field>` imports to a `Field`: `name` → field name, `description` → field
  description, `bitWidth` → field `size`, `bitOffset`/`bitWidth` (or the equivalent
  `bitRange`/`lsb`+`msb` forms SVD allows) → the field's `BitMap` `source` range within its
  register. A register with no `<fields>` at all imports as a single field spanning the whole
  register, named/sized from the register itself.
- FR-4: SVD `access` (`read-only`, `write-only`, `read-write`, `writeOnce`,
  `read-writeOnce`) maps to `registermap`'s `Modes` (`r`, `w`, `rw`); `writeOnce` and
  `read-writeOnce` collapse to `w`/`rw` with an explicit warning, since `registermap` has no
  "write-once" concept (Non-goal 1 territory, but common enough to call out specifically).
- FR-5: SVD's per-level default inheritance (`device` → `peripheral` → `register` → `field`
  each may omit `size`/`access`/`resetValue`/`resetMask`, inheriting the nearest ancestor's
  value) is fully resolved to concrete values during import — `registermap`'s domain model has
  no defaulting/inheritance mechanism of its own.
- FR-6: SVD addresses are byte-based (`addressUnitBits`, almost always 8). Import must convert
  between SVD's byte-based `addressOffset`/`baseAddress`/`size` and the target map's configured
  `memory_unit_bits`, and must error clearly if a requested conversion would be lossy (e.g.
  importing into a map whose `memory_unit_bits` doesn't evenly divide SVD's addressing unit).
- FR-7: Import enforces `registermap`'s name-uniqueness scoping (constitution §5) as it
  constructs modules/registers/fields, and reports a clear error identifying the colliding SVD
  elements rather than constructing an invalid map.
- FR-8: Export reads only the domain model's already-resolved addresses/sizes (constitution
  §9) — the SVD generator computes nothing itself.
- FR-9: Export emits `<peripheral baseAddress=...>` from each module's resolved absolute
  address, and `<register addressOffset=...>` as each register's resolved address minus its
  owning module's, both converted from the map's `memory_unit_bits` to SVD's byte-based
  addressing.
- FR-10: Export emits `<field bitOffset=... bitWidth=...>` from the field's `BitMap` `source`
  range (its position within its own register), not its `destination` range.
- FR-11: Import validates the SVD document's structure before building anything from it (Goal
  5), and reports the offending file/element on failure rather than raising deep inside
  construction logic.
- FR-12: Every SVD construct import drops or export omits under Non-goal 1 is reported as an
  explicit, itemized warning (which element, which construct), not a silent no-op.

## Non-functional requirements

- Backward compatibility (constitution §6): this feature adds a new input/output format: it
  must not require any new key in `registermap`'s own YAML schema to represent SVD-only
  concepts — if design.md finds it needs one, that's a compatibility-impacting decision to
  call out explicitly there.
- New runtime dependency: `registermap` currently has no XML dependency (`pyproject.toml`
  lists only `jinja2`, `pydantic`, `pyyaml`). This feature needs one for parsing (and,
  per Goal 5, ideally schema-validating) SVD; design.md must pick one and justify it.
- Coverage floor (constitution §8): unit tests under `tests/ci/unit/` for the SVD ↔ domain
  model mapping in both directions, and integration tests under `tests/ci/integration/` for
  full-file import/export round trips, maintaining the existing 90% floor.
- Import must handle real vendor SVD files (some run to hundreds of peripherals/thousands of
  registers, e.g. STM32H7 series) without pathological runtime; no specific bound is set here,
  but design.md should note if the chosen approach (e.g. schema validation strategy) has known
  scaling concerns.

## Acceptance criteria

- Given a minimal SVD file with one peripheral (`baseAddress=0x40000000`) containing one
  register (`addressOffset=0x0`, `size=32`, `access=read-write`) with one field
  (`bitOffset=0`, `bitWidth=1`), when imported, then the resulting map has one module with a
  `FixedAddress` constraint of `0x40000000`, one register with `mode="rw"` and a
  `FixedSizeMemoryUnits` constraint matching 32 bits in the map's memory units, and one field
  of size 1.
- Given a `registermap` register map with a module and register whose addresses have already
  been resolved by the normal propagation mechanism, when exported to SVD, then the emitted
  `<peripheral baseAddress>` and `<register addressOffset>` values match the domain model's
  resolved addresses exactly (converted to bytes).
- Given an SVD file that omits `<fields>` on a register, when imported, then the register gets
  exactly one field spanning its full width, not zero fields.
- Given an SVD file using a construct listed in Non-goal 1 (e.g. `<enumeratedValues>`), when
  imported, then an explicit warning names the dropped construct and the containing element,
  and import otherwise succeeds for the rest of the file.
- Given a register map produced by importing an SVD file and immediately exporting it again,
  when the two SVD documents are compared peripheral/register/field/address/size/access/reset
  by structure (not by raw XML text), then they are equivalent for every construct within this
  feature's supported subset.
- Given an SVD file with a structural validation error (e.g. a `<register>` missing a required
  `addressOffset`), when imported, then a clear error identifies the offending element and no
  partial register map is returned.

## Constitution compliance

- §1 (order defines address): SVD addresses are explicit inputs, not derived from ordering.
  Import must express them via `FixedAddress` constraints (FR-1, FR-2) rather than relying on
  insertion order to reproduce them, and should order modules/registers by ascending address so
  the two don't visibly disagree.
- §4 (pydantic-first new data): design.md should state whether the imported SVD document is
  first parsed into an intermediate `core/io_model/`-style pydantic representation before being
  turned into the observer-driven `structure/elements/` domain model (matching how
  `core/io_model/` is meant to be the pydantic-first landing spot for new persistent data), or
  whether SVD parsing is transient enough that this doesn't apply — this needs an explicit
  answer, not silence.
- §6 (YAML compatibility): no change to `registermap`'s own YAML schema is anticipated (see
  Non-functional requirements); design.md must confirm this holds for whatever mapping it
  settles on.
- §9 (exporter is a consumer): SVD export must be read-only with respect to the domain model
  (FR-8) and should follow the existing `export/` pipeline's view-class pattern
  ([[003-export-pipeline]]) rather than a parallel bespoke code path, unless design.md finds
  and justifies a concrete reason SVD export can't fit that shape.

## Open questions

- Target CMSIS-SVD schema version, and which XML library to depend on (stdlib
  `xml.etree.ElementTree` with hand-rolled structural checks vs. a schema-validating library
  like `lxml` + the official CMSIS-SVD XSD) — a new dependency needs explicit sign-off in
  design.md.
- CLI shape: an `svd` target added to `export-map`'s existing language subcommands (like `c`/
  `c++`) plus a new `import-svd` entry point, vs. some other split — needs to be decided
  against `export/arguments.py`'s existing structure.
- Resolution rule when SVD gives conflicting access at the field and register level (SVD
  allows both; `registermap` only models `mode` at the register level per FR-4/FR-2) — narrow
  to the more restrictive, take the register's, take the field's, or reject?
- How to handle `dim`/`dimIncrement` peripheral/register arrays: expand into N distinct named
  `registermap` elements, attempt to use `ModuleData.instances` (which already exists in
  `core/io_model/` for a different purpose — needs checking whether it's actually a fit), or
  reject arrayed SVD as out of scope for v1.
- How to handle `derivedFrom` peripheral/register/field inheritance: fully copy-expand at
  import time, or require pre-flattened source SVD and reject `derivedFrom` otherwise.
- Whether losing SVD metadata this feature doesn't model (Non-goal 1) on import is fully
  acceptable, or whether some elements need a side-channel to preserve it for re-export
  (current leaning: acceptable loss, per Non-goal 1 — but flagging since it directly affects
  the round-trip acceptance criterion above).
- Where the new code should live: a new `registermap/svd/` package (peer of `export/`) is the
  leaning suggested by FR-9/FR-10's reuse of view-class-shaped logic, but should be confirmed
  in design.md against how much it can actually reuse from `export/base/*` vs. needing its own
  shape (SVD export needs a *reader* of resolved state, similar to but not the same job as the
  C/C++ template renderers).
