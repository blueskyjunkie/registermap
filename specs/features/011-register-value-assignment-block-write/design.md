# Design: Register Value Assignment and Block-Write Export

Status: Draft
Implements: `requirements.md` in this directory

## Summary

Add a new top-level `registermap/blockwrite/` package, a peer of `export/` and the (still-draft,
not yet built — see [[015-cmsis-svd-import]]) proposed `svd/`. It parses a
new, standalone value-assignment YAML file (validated via a small pydantic model), resolves each
named canonical name against a loaded `RegisterMap`, encodes each assigned value to its raw bit
pattern (via [[010-register-field-data-type]]'s rules where a numeric type is declared, or
directly as today's raw `resetValue`-style integer otherwise), fills every unassigned
register/field from its own `resetValue`, and packs the result — one register at a time, using a
new `core/bits/` bit-interval-packing helper (see "Affected components" — this is new code, not a
reuse of anything `export/` already has; see Alternatives considered for why an earlier draft's
"reuse `export/base/register.py`" framing was wrong) — into one contiguous little-endian byte blob
spanning the whole register map. A new `build-block-write` console script drives this end to end;
a small Python API (`blockwrite.assignment`, `blockwrite.build`) exposes the same steps for
programmatic use.

This is not a language added to `export/exporters.py` — it doesn't render the register map's
*structure*, it compiles a *value file* against it, so it gets its own CLI entry point, following
the same standalone-script reasoning [[015-cmsis-svd-import]] proposes for `import-svd` (that spec
is still `Status: Draft`, not yet implemented — this design follows its reasoning, not an
already-built precedent) rather than `export-map`'s per-language subcommand shape.

## Affected components

| Component | Change |
|---|---|
| `registermap/core/bits/_pack.py` (new) | `pack_bit_intervals(register_size: int, field_values: Iterable[tuple[BitMap, int]]) -> int`: for each `(field_bit_map, raw_value)` pair, reads the field's register-relative bit position from `field_bit_map.destination_intervals` (not `source_intervals`, which is the field's own *local* numbering — `destination_intervals` is what `export/base/register.py:159` and `export/rust/elements/field.py:50-54` already read for exactly this purpose), shifts `raw_value` into that position within a register-sized integer, and ORs all fields together. New code — nothing in the codebase does this today (see Alternatives considered); sits under `core/bits` alongside `_bitmap.py`/`_bitrange.py` since it operates purely on `BitMap`/interval data, so both `export/` and `blockwrite/` can depend on it downward rather than `blockwrite/` reaching sideways into `export/base`. Re-exported from `core/bits/__init__.py`. |
| `registermap/blockwrite/model.py` (new) | Pydantic model for the value-assignment file shape: `ValueAssignmentFile` (`registermap: str`, `values: dict[str, int \| float]`). |
| `registermap/blockwrite/assignment.py` (new) | `parse(path) -> ValueAssignment`: loads the YAML, resolves `registermap:` relative to the file's own directory, loads that `RegisterMap`, and validates every `values` key resolves to a real canonical name (FR-6). |
| `registermap/blockwrite/encode.py` (new) | Per-numeric-type-kind encode functions: `encode_uint`/`encode_int`/`encode_fixed`/`encode_float(value, field_or_register) -> int` (raw bit pattern as a plain Python int), consuming [[010-register-field-data-type]]'s `field['dataType']`/`fractionBits`/`signed`. |
| `registermap/blockwrite/build.py` (new) | `build_blob(value_assignment: ValueAssignment, byte_order: str = "little") -> bytes`: walks the register map in address order, fills each register's raw integer (assigned or `resetValue`-derived, combined via `core/bits/_pack.py:pack_bit_intervals`), packs it to bytes at its resolved offset within the span. |
| `registermap/blockwrite/cli.py` (new) | `entry()` for the new `build-block-write` console script: parses args (value-assignment path, output path, optional `--byte-order`), calls `assignment.parse` + `build.build_blob`, writes the result. |
| `pyproject.toml` | New `[project.scripts]` entry: `build-block-write = "registermap.blockwrite.cli:entry"`. |
| `tests/ci/unit/core/bits/` | New unit tests for `pack_bit_intervals` (empty register, single field, multiple non-overlapping fields, gap bits left zero). |
| `tests/ci/unit/blockwrite/` (new) | Unit tests for `model.py`, `assignment.py`, `encode.py`, `build.py`. |
| `tests/ci/integration/blockwrite/` (new) | Full value-file → blob round-trip tests against a small hand-built register map. |

## Domain model changes

None to `core/io_model/` or `core/elements/` — this feature only *reads* the existing
register map domain model (constitution.md §9) and introduces its own, separate pydantic model
for the new file format (constitution.md §4), the same kind of relationship
[[015-cmsis-svd-import]]'s (still-draft) `svd/model.py` proposes to have to the register map's own
model. `registermap/core/bits/_pack.py` (see "Affected components") is a small addition to an
existing `core/` package, not a new domain-model concept — it operates on `BitMap` data that
already exists, producing no new persistent state.

## Constraint interactions

None directly — constraints are already applied and resolved by the time a `RegisterMap` is
loaded (`assignment.parse` loads it through the ordinary domain model, same as `export-map`); this
feature never sets or reads a constraint itself.

## Rendering pipeline (value → bytes)

1. `assignment.parse(path)`: `yaml.safe_load` the value-assignment file, validate its shape via
   `model.ValueAssignmentFile`, resolve `registermap:` relative to the value-assignment file's own
   directory (mirroring how a register map's own YAML resolves nothing relative — this is new
   path-resolution behaviour specific to this format), and load that path via the existing
   `registermap.core._registermap.load()` module-level function (which wraps
   `RegisterMap.from_yaml_data()` — the sanctioned module-level loader; note `export-map`'s own
   `exporter.py:acquire_registermap()` doesn't call it, and does its own separate
   `yaml.safe_load`/`from_yaml_data` with its own empty-file handling, so this isn't a claim of
   sharing `export-map`'s exact code path, just of using the same underlying `from_yaml_data`
   entry point). For each key in `values`, resolve it
   against `RegisterMap`'s existing canonical-name indexing (`myMap['element'][canonicalName]`,
   `docs/canonical-names.rst`) — raising a build-time error naming the offending key if it doesn't
   resolve (FR-6). Returns a `ValueAssignment` (register map + a `dict[Register | Field, int |
   float]` of *resolved* target → literal value, still unencoded).
2. `build.build_blob(value_assignment, byte_order="little")`:
   - For every `Register` in the loaded map (address order, following the same iteration the
     exporter's view classes already rely on): determine its raw integer value.
     - If the register itself was assigned a value directly, encode.py encodes it as a plain
       untyped raw bit pattern (FR-3) against the register's full width.
     - Otherwise, for each of the register's fields: if the field was assigned a value, encode it
       via `encode.py`'s per-kind function (using the field's `dataType`/`fractionBits`/
       `signed`, [[010-register-field-data-type]] FR-7's read API); otherwise use the field's
       `resetValue` directly (FR-4) — already a raw bit pattern, no encoding step needed. Field
       raw values are then combined into the register's raw integer via
       `core/bits/_pack.py:pack_bit_intervals` (see "Affected components" — new code, shifting
       each field's raw value into its `BitMap.destination_intervals` position (a field's own
       `source_intervals` is its *local* numbering, not its position within the register —
       `destination_intervals` is what the codebase's existing consumers,
       `export/base/register.py:159` and `export/rust/elements/field.py:50-54`, both read to get
       a field's register-relative offset) and ORing them together; this is *not* a reuse of
       `export/base/register.py:RegisterContiguousFieldIntervals`,
       which builds Jinja2 template objects for C bitfield declarations rather than computing a
       packed integer — see Alternatives considered for why an earlier draft's "reuse" framing
       was corrected).
   - Each register's raw integer is range-validated against its own width (FR-5) before being
     packed.
   - The register's raw integer is packed into `memory_unit_bits`-wide chunks, each chunk emitted
     as `memory_unit_bits // 8` bytes in `byte_order` (default little-endian — see Open questions
     for why), at the byte offset `(register.start_address - map.start_address) *
     (memory_unit_bits // 8)` within a `bytearray` pre-sized to
     `map.span_memory_units * (memory_unit_bits // 8)` (FR-4/FR-7 — span and addresses come
     directly from the already-resolved domain model, exactly as `export/c`'s off-target path
     already computes its own span from the same `span_memory_units` property).
   - Returns the finished `bytes`.
3. `cli.py:entry()` calls the above two functions and writes the result to the output path given
   on the command line.

## Numeric-type encoding (`encode.py`)

Each function takes a field (for its `size`/`fractionBits`/`signed`) and the assigned literal, and
returns a plain Python `int` raw bit pattern, raising on range/precision failure (FR-5):

- `encode_uint`: literal must be `int`, `0 <= value < 2**size`.
- `encode_int`: literal must be `int`, `-(2**(size-1)) <= value < 2**(size-1)`; two's-complement
  encoded via `value & ((1 << size) - 1)`.
- `encode_fixed`: literal is `int | float`; scaled by `2**fraction_bits`, requires the scaled
  result to be an exact integer (no silent rounding — a value needing more precision than
  `fraction_bits` provides is a validation failure per the Acceptance Criteria example), then
  encoded as `encode_int`/`encode_uint`'s range check over the field's signed/unsigned integer
  bit-budget (`size - fraction_bits - (1 if signed else 0)` integer bits, per
  [[010-register-field-data-type]] FR-2).
- `encode_float`: literal is `int | float`; encoded via `struct.pack` with a format character
  selected by `size` (`'e'`/`'f'`/`'d'` for 16/32/64 — Python's `struct` module already implements
  IEEE-754 binary16/32/64 packing, no need to hand-roll it), byte-order-neutral at this step (the
  resulting bytes are re-interpreted as an unsigned int via `int.from_bytes` in the *same*
  byte order requested for the overall blob, so a float field's encoding doesn't fight the
  register-level byte-order choice made when the surrounding chunk is packed).

## API surface

### Python

```python
from registermap.blockwrite import assignment, build

value_assignment = assignment.parse("calibration.yaml")
blob = build.build_blob(value_assignment)  # byte_order="little" default
blob_be = build.build_blob(value_assignment, byte_order="big")
```

### CLI

```bash
build-block-write calibration.yaml calibration.bin [--byte-order little|big]
```

### New file format

```yaml
registermap: mymap.yaml   # resolved relative to this file's own directory

values:
  myModule.gainRegister.gain: -3.5
  myModule.offsetRegister.offset: 12.75
  myModule.controlRegister: 0x00000001
```

No change to the register map YAML format (Non-goal 3, constitution.md §6 not engaged for that
format).

## Alternatives considered

**Sparse/multi-chunk output** (a list of `(address, bytes)` pairs covering only assigned
registers, closer to Intel HEX) instead of one contiguous span, was considered per Non-goal 2.
Rejected for v1: "block write" as the user described it implies one write operation over one
address range, which is exactly what a single contiguous span gives for free; a sparse format adds
real complexity (gap handling, multiple write transactions) for a use case (partial-memory
programming) not in the stated goals. Revisit if a concrete need for partial writes surfaces.

**Joining `export/exporters.py`'s `exporters` dict** (e.g. `export-map mymap.yaml
blockwrite output/ --values calibration.yaml`) instead of a standalone `build-block-write` script
was considered for consistency with `c`/`c++`/`rust`. Rejected: every existing entry in that dict
renders the register map's own *structure* to a target language/format; this feature's essential
input is a second file (the value assignment) the existing `LanguageParser`/`OutputInterface`
contract (`export/base/interface.py`) has no concept of, and forcing it into that shape would
distort the contract for every other language rather than cleanly fitting it. A standalone script
follows the same "new file format naming/consuming a register map" reasoning
[[015-cmsis-svd-import]] proposes for `import-svd` — that spec is still `Status: Draft` with no
code yet, so this is shared reasoning, not a precedent already proven out in this codebase.

**Reusing `export/base/register.py`'s `RegisterContiguousFieldIntervals` for the per-register
bit-packing step** (an earlier draft of this design's stated approach) was considered and is
**rejected as factually mistaken, not just architecturally undesirable**: that class does not
shift or OR field values into a packed integer at all — it builds an ordered list of
`FieldType`-wrapped (real-or-dummy-placeholder) objects for Jinja2 to render as literal C bitfield
declarations, with the C compiler doing the actual bit-packing at compile time. There is no
existing shift/OR bit-packing logic anywhere in this codebase to reuse. A new
`core/bits/_pack.py:pack_bit_intervals` (see "Affected components") is required regardless of
where it lives; putting it under `core/bits` rather than `export/base` also avoids `blockwrite/`
(a peer of `export/`) reaching sideways into `export/`'s own internals — both packages now depend
downward on `core/`, matching every other `core`/`export` dependency in this codebase.

**Encoding fixed-point/float values directly on `resetValue`** (extending
`ResetValueParameter` itself to accept typed literals) instead of a separate value-assignment
file's own encoding step was considered, since it would reuse `resetValue`'s existing storage.
Rejected here (tracked as [[010-register-field-data-type]]'s own open question, not decided by
this design): `resetValue` is part of the register map's own YAML compatibility surface
(constitution.md §6), and this feature's value-assignment file is deliberately a separate,
lower-stakes-to-change format layered on top — conflating the two would tie this feature's
encoding logic to a compatibility surface it doesn't need to touch.

## Export impact

N/A in the `export/` pipeline sense — this feature doesn't touch `export/exporters.py`,
`export/arguments.py`, or any `export/base/*` view class. It's a new, independent consumer of the
same underlying `RegisterMap` domain model, structured as a sibling package to `export/` rather
than an addition to it — the same shape [[015-cmsis-svd-import]] (still draft) proposes for
`svd/`. The new `core/bits/_pack.py` helper (see "Affected components") is a candidate for
`export/base/register.py` to adopt too in a future cleanup, so the same bit-packing logic isn't
duplicated between the two packages, but that refactor is not required by this design and is out
of scope here.

## Test plan

Unit tests (`tests/ci/unit/core/bits/`):

- `pack_bit_intervals`: single field fills its exact bit position; multiple non-overlapping
  fields OR together correctly; gap bits (no field covering them) stay zero; a field's raw value
  wider than its own interval is a caller error (defensive check, not expected to trigger given
  `encode.py`'s own range validation upstream).

Unit tests (`tests/ci/unit/blockwrite/`):

- `model.py`: valid/invalid value-assignment file shapes.
- `assignment.py`: `registermap:` path resolution (relative to the value file, not the CWD),
  canonical name resolution for both registers and fields, unknown canonical name raises naming
  the offending key (FR-6).
- `encode.py`: one behavior at a time per the project's `tdd` skill — `encode_uint`/`encode_int`
  range boundaries (including the two's-complement negative-value case), `encode_fixed` exact-fit
  vs. precision-loss rejection, `encode_float` at each of the three widths including a literal that
  isn't exactly representable in binary16 (documented as accepted with normal IEEE-754 rounding,
  not a validation failure — only fixed-point's exactness requirement is a hard reject).
- `build.py`: unassigned register falls back fully to field `resetValue`s (FR-4); a
  register assigned directly vs. via its individual fields; multi-field register packing bit
  positions match a hand-checked expected integer for a known field layout; byte-order little vs.
  big produces the expected byte sequence for a known multi-byte value; span/offset math matches
  `RegisterMap.span_memory_units`/`start_address` exactly for a hand-built map with a gap between
  two registers (constitution.md §9 — no independent recomputation).

Integration tests (`tests/ci/integration/blockwrite/`):

- End-to-end `build-block-write` on a small multi-module register map fixture with a mix of typed
  (fixed/float/int) and untyped fields, some explicitly assigned and some left to `resetValue`,
  asserting the produced blob byte-for-byte matches a hand-computed expected value.
- A fixture exercising the FR-6 unknown-canonical-name failure and the FR-5 out-of-range/
  precision-loss failure, asserting no output file is written in either case.
- Determinism: building the same inputs twice produces identical bytes (Non-functional
  requirements).

## Open questions / risks

- Byte order default: little-endian is proposed (common embedded/Cortex-M convention, and it's
  the `build_blob` default above) but this is a genuine judgment call with no existing precedent
  in the codebase to anchor it — confirm before implementation, since it's awkward to change once
  users have blobs built against a particular order.
- Mode enforcement (`requirements.md`'s Open questions): this design currently allows assigning a
  value to a `Modes.RO` register/field with no warning. If mode enforcement is wanted, the natural
  spot is a check in `assignment.parse` (it already has full access to each resolved target's
  `mode`) — flagged here as a small, contained addition if requirements.md's open question
  resolves toward warning/failing.
- Partial-span output (`requirements.md`'s last open question) is assumed out of scope; if
  resolved otherwise, `build_blob`'s span/offset computation (currently always the full map span)
  would need a `start`/`end` narrowing parameter.
