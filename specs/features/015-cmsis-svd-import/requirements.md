# Requirements: CMSIS-SVD Import

Status: Draft
Author: Russell Smiley
Date: 2026-08-10
Related spec(s): `specs/features/completed/014-cmsis-svd-export/` (split out of the same original
combined spec, `specs/features/007-cmsis-svd-import-export/`, now retired; this spec inherits
`014`'s target CMSIS-SVD schema version and XML-library decision rather than re-deciding them,
and owns the cross-feature round-trip acceptance criterion, since it ships second and needs
`014` to already exist to test it — see Acceptance criteria), `specs/system/
004-io-model-migration/` (new persistent data should be modeled in `core/io_model/` first, per
constitution.md §4 — this spec's own SVD document model is transient input, not persistent
state, see Constitution compliance for why that distinction matters here),
`specs/features/008-pdf-datasheet-register-import/` (sibling import feature that reuses this
spec's address/size-to-constraint translation logic), `specs/features/
011-register-value-assignment-block-write/` (a different sibling feature that follows this
spec's "new standalone top-level package, own CLI entry point" precedent), `specs/constitution.md`
§1, §4, §5, §6, §9

## Problem statement

CMSIS-SVD is the de facto standard XML format ARM Cortex-M vendors ship to describe a part's
peripheral/register/field layout. Someone starting from a vendor-supplied `.svd` file (the
common case for a real MCU) has no automated way to turn it into a `registermap` YAML map today
— they must hand-transcribe every peripheral, register, field, address, and reset value, which
is slow and error-prone for parts with hundreds of registers.

This was originally scoped together with CMSIS-SVD *export* (`specs/features/
007-cmsis-svd-import-export/`, now retired) but is split out here as its own, lower-priority
feature relative to `014-cmsis-svd-export`: import needs to parse and structurally validate
untrusted external XML, resolve SVD's own default-inheritance rules, and introduce a new
top-level package with its own CLI entry point — meaningfully more work and more ways to get
wrong than export's "read an already-valid domain model, write XML" job. This spec assumes
`014` already exists (or ships first) and inherits its schema-version/XML-approach decisions
rather than re-deciding them.

## Goals

1. Import a CMSIS-SVD XML file and produce a `registermap` register map (in-memory
   `RegisterMap` and/or its YAML serialization) with an equivalent module/register/field
   structure, preserving addresses, sizes, access modes, reset values, and descriptions for
   the subset of SVD this feature supports (see Non-goals).
2. Surface, rather than silently discard, anything encountered on import that
   `registermap`'s domain model has no place for.
3. Validate an SVD file's structure before attempting to build a register map from it, and
   fail with a clear file/element-level error rather than a partially-built map.
4. Round-trip stability for the supported subset, now that `014-cmsis-svd-export` exists: SVD
   → `registermap` → SVD (via `014`) produces a structurally equivalent document (same
   peripherals/registers/fields/addresses/sizes/access/reset values), not necessarily
   byte-identical XML.

## Non-goals

1. Full CMSIS-SVD fidelity for concepts `registermap` has no domain-model equivalent for:
   `<cpu>`, `<interrupt>`, `<enumeratedValues>`, `<cluster>`, `modifiedWriteValues`,
   `readAction`, `writeConstraint`. These are dropped on import, always with an explicit
   warning (Goal 2) — never invented or silently ignored.
2. Supporting SVD schema versions other than the one `014-cmsis-svd-export` targets — this
   spec doesn't independently pick a version; whatever `014`'s design.md settles on is what
   this spec parses against.
3. Live/watch two-way sync between an SVD file and a `registermap` YAML file.
4. Interactive conflict-resolution tooling for import errors — errors are reported, not
   fixed up automatically or via a prompt.
5. Expanding SVD `derivedFrom` peripheral/register/field inheritance or `dim`/`dimIncrement`
   arrays automatically (see Open questions — resolving this is deferred to design.md, but
   whatever is decided, "silently produce a plausible-looking but wrong map" is out of scope
   either way).
6. Any change to `014-cmsis-svd-export`'s own scope or timeline — this spec depends on `014`'s
   decisions but must not require modifying `014`'s already-shipped code to proceed, beyond the
   ordinary give-and-take of two features sharing a target format.

## User-facing behaviour

```python
from registermap.core._registermap import RegisterMap

registermap = RegisterMap.from_svd("stm32f4.svd")
registermap.save("stm32f4.yaml")
```

and, via a new standalone CLI entry point (not an `export-map` subcommand — there's no register
map yet to select a language against; see design.md's API surface):

```bash
import-svd stm32f4.svd stm32f4.yaml
```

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
  "write-once" concept (Non-goal 1 territory, but common enough to call out specifically). Note
  this makes import intentionally *lossy* relative to `014-cmsis-svd-export`'s output for this
  one case: a file imported from a `writeOnce` register and immediately re-exported via `014`
  comes back as plain `write-only`, not `writeOnce` — an accepted, explicitly-warned asymmetry,
  not a round-trip bug (see Acceptance criteria).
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
- FR-8: Import validates the SVD document's structure before building anything from it (Goal
  3), and reports the offending file/element on failure rather than raising deep inside
  construction logic.
- FR-9: Every SVD construct import drops under Non-goal 1 is reported as an explicit, itemized
  warning (which element, which construct), not a silent no-op.
- FR-10: The address/size-to-constraint translation logic (FR-1/FR-2/FR-6) is exposed as a
  small, standalone function other importers can call — `specs/features/
  008-pdf-datasheet-register-import/` reuses it (FR-6 there) rather than reimplementing the
  same `FixedAddress`/`FixedSizeMemoryUnits`-setting logic a second time.

## Non-functional requirements

- Backward compatibility (constitution §6): this feature adds a new input format only; it must
  not require any new key in `registermap`'s own YAML schema to represent SVD-only concepts —
  if design.md finds it needs one, that's a compatibility-impacting decision to call out
  explicitly there.
- New runtime dependency: none anticipated for parsing itself (stdlib `xml.etree.ElementTree`,
  matching `014`'s choice for writing) plus `pydantic` (already a dependency) for structural
  validation — design.md must confirm this holds, per `014`'s own precedent of picking
  ElementTree specifically to avoid a new dependency.
- Coverage floor (constitution §8): unit tests under `tests/ci/unit/` for the SVD → domain
  model mapping, and integration tests under `tests/ci/integration/` for full-file import round
  trips (including the cross-feature round-trip through `014`'s export), maintaining the
  existing 90% floor.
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
- Given an SVD file that omits `<fields>` on a register, when imported, then the register gets
  exactly one field spanning its full width, not zero fields.
- Given an SVD file using a construct listed in Non-goal 1 (e.g. `<enumeratedValues>`), when
  imported, then an explicit warning names the dropped construct and the containing element,
  and import otherwise succeeds for the rest of the file.
- Given a register map produced by importing an SVD file and immediately exporting it again via
  `014-cmsis-svd-export`, when the two SVD documents are compared peripheral/register/field/
  address/size/access/reset by structure (not by raw XML text), then they are equivalent for
  every construct within this feature's supported subset — except a source file's `writeOnce`/
  `read-writeOnce` access, which is expected (not a bug) to come back as `write-only`/
  `read-write` per FR-4.
- Given an SVD file with a structural validation error (e.g. a `<register>` missing a required
  `addressOffset`), when imported, then a clear error identifies the offending element and no
  partial register map is returned.

## Constitution compliance

- §1 (order defines address): SVD addresses are explicit inputs, not derived from ordering.
  Import must express them via `FixedAddress` constraints (FR-1, FR-2) rather than relying on
  insertion order to reproduce them, and should order modules/registers by ascending address so
  the two don't visibly disagree.
- §4 (pydantic-first new data): the imported SVD document is first parsed into an intermediate
  pydantic representation (`svd/model.py`) before being turned into the observer-driven
  `core/elements/` domain model — but this model is *not* new persistent state `registermap`
  itself remembers (constitution §4 governs `registermap`'s own data model), so it does not go
  in `core/io_model/`; it's a transient, validate-then-discard shape for a third-party wire
  format, the same relationship a future `registermap/datasheet/model.py`
  ([[008-pdf-datasheet-register-import]]) has to its own extraction input.
- §5 (names unique/scoped/hierarchical): FR-7 exists specifically to enforce this during
  construction, reporting the colliding SVD elements rather than building an invalid map.
- §6 (YAML compatibility): no change to `registermap`'s own YAML schema is anticipated;
  design.md must confirm this holds for whatever mapping it settles on.
- §9 (exporter is a consumer): not directly engaged by import itself (constitution §9 is about
  the *export* pipeline never recomputing domain-model values) — satisfied by construction,
  since import only ever calls the existing public API (`add_module`, `addRegister`,
  `addField`, constraint assignment) the same way any other `RegisterMap` caller does.

## Open questions

- CMSIS-SVD schema version and XML library: inherited from `014-cmsis-svd-export`'s design.md
  decision (Related spec(s)) rather than re-decided here — but the *validation* approach (stdlib
  `ElementTree` + hand-rolled pydantic structural checks, vs. a schema-validating library like
  `lxml` + the official CMSIS-SVD XSD) is import-specific, since export never needs to validate
  untrusted input the way import does; this needs its own explicit sign-off in this spec's
  design.md even once the schema version itself is settled by `014`.
- Resolution rule when SVD gives conflicting access at the field and register level (SVD
  allows both; `registermap` only models `mode` at the register level per FR-4/FR-2) — narrow
  to the more restrictive, take the register's, take the field's, or reject?
- How to handle `dim`/`dimIncrement` peripheral/register arrays: expand into N distinct named
  `registermap` elements, attempt to use `Module.instances` (which already exists in
  `core/elements/module/_instance.py` for a different purpose — needs checking whether it's
  actually a fit, and whether `014`'s own Open question about exporting multi-instance modules
  as numbered peripherals resolves compatibly), or reject arrayed SVD as out of scope for v1.
- How to handle `derivedFrom` peripheral/register/field inheritance: fully copy-expand at
  import time, or require pre-flattened source SVD and reject `derivedFrom` otherwise.
- Whether losing SVD metadata this feature doesn't model (Non-goal 1) on import is fully
  acceptable, or whether some elements need a side-channel to preserve it for re-export
  (current leaning: acceptable loss, per Non-goal 1 — but flagging since it directly affects
  the round-trip acceptance criterion above).
- Exact shape of FR-10's shared translation function (signature, return type, module location)
  — `specs/features/008-pdf-datasheet-register-import/`'s design.md already assumes a specific
  shape (`set_fixed_placement(element, address_memory_units, size_memory_units)` in
  `registermap/svd/importer.py`); confirm or revise that assumption when this spec's own
  design.md is written, since `008` currently depends on it.
