# Requirements: Register Value Assignment and Block-Write Export

Status: Draft
Author: Russell Smiley
Date: 2026-08-08
Related spec(s): [[010-register-field-data-type]] (a value's raw-bit encoding for a typed
field uses that feature's rules), [[003-export-pipeline]] (this feature is a new, separate
consumer of the resolved domain model, not a change to the existing `c`/`c++`/`svd` export
pipeline), [[015-cmsis-svd-import]] (still `Status: Draft`; this spec's CLI shape follows the
same standalone-script reasoning proposed there, not an already-built precedent),
`specs/constitution.md`

## Problem statement

`registermap` derives *where* every register and field lives (address, size, bit layout) but has
no way to record *what value* should be programmed into them, and no way to turn such values into
bytes a device can actually be sent. Today, getting a specific configuration onto a device (a
factory calibration image, a known-good test configuration, a set of "safe defaults" different
from each field's design-time `resetValue`) means hand-assembling a byte blob out-of-band, with
no connection to the register map that defines what those bytes mean or where they belong —
error-prone, and it drifts out of sync with the map exactly the way hand-written C headers used to
before `export-map` existed.

## Goals

1. A human-readable, hand-editable YAML file (separate from the register map file itself) can
   assign a concrete value to any subset of a register map's registers and/or fields, addressed
   by their existing canonical name (`docs/canonical-names.rst`).
2. That value-assignment file can be compiled, together with the register map it targets, into a
   single contiguous binary blob suitable for sending to a device as one block write.
3. A register/field not given an explicit value falls back to its declared `resetValue`, so the
   blob is always a complete, contiguous image over its span — partial customization never
   produces gaps the caller has to reason about.
4. A value assigned to a field with a declared numeric type
   ([[010-register-field-data-type]]) is written in the file as a natural literal for that type
   (a signed integer, a decimal for fixed-point/float) and encoded into the correct raw bit
   pattern automatically; a field with no declared numeric type is assigned a plain non-negative
   integer raw bit pattern, exactly matching how `resetValue` already works today.
5. The blob-building step validates that every assigned value actually fits its target (bit width,
   signedness, fixed-point range) before producing output, so a bad value is caught at build time,
   not discovered on the device.

## Non-goals

1. No generated C/C++ (or Rust) code to *perform* the block write on-target — this feature
   produces the bytes; sending them over whatever bus/tool the user already has (I2C, SPI, JTAG, a
   vendor programmer) is out of scope. A generated on-target "apply this block" primitive is
   possible future work, not part of this spec.
2. No sparse/multi-chunk output — the blob is always one contiguous span. A user wanting to write
   only a non-contiguous subset of a device's memory is out of scope for v1 (see design.md's
   Alternatives considered for why a single contiguous span was chosen over Intel-HEX-style
   chunking).
3. No change to the register map YAML format itself — the value-assignment file is a new, separate
   file format that references a register map, not a new section inside `RegisterMap`'s own YAML
   (constitution.md §6 is therefore not engaged for the register map format; the new file format
   is its own compatibility surface going forward, see Non-functional requirements).
4. No write-protection/mode enforcement in v1 — a value can be assigned to a register/field
   regardless of its declared `mode` (`Modes.RO`/`RW`/`WO`/`W1C`/`W0C`,
   `core/io_model/_register.py`). Whether assigning a value to a read-only register should warn
   or fail is an open question below, not decided here.
5. Not a device-communication layer — this feature stops at producing bytes on disk (or returning
   them from a Python API call); no serial/network transport code is introduced.

## User-facing behaviour

New value-assignment YAML file, referencing a register map by path and assigning values by
canonical name:

```yaml
# calibration.yaml
registermap: mymap.yaml

values:
  myModule.gainRegister.gain: -3.5        # float-typed field (010) -- natural literal
  myModule.offsetRegister.offset: 12.75   # fixed-point-typed field (010)
  myModule.controlRegister: 0x0000_0001   # whole register, untyped -- raw bits
  myModule.statusRegister.readyMask: 1    # untyped field -- raw bits
# every other register/field in mymap.yaml falls back to its resetValue
```

New CLI, following the same standalone-script shape proposed in [[015-cmsis-svd-import]]'s
`import-svd` (also still `Status: Draft`, not yet implemented) rather than joining `export-map`'s
per-language subcommands (this doesn't render the register map itself; it compiles a value file
against one):

```bash
build-block-write calibration.yaml calibration.bin
```

```bash
$ xxd calibration.bin | head -1
00000000: 0000 0001 c0 60 00 00 33 33 ...              ......3.
```

Python API:

```python
from registermap.blockwrite import assignment, build

values = assignment.parse("calibration.yaml")  # -> assignment.ValueAssignment
blob = build.build_blob(values)  # -> bytes, one contiguous span
```

## Functional requirements

- FR-1: A value-assignment file names the register map it applies to (a path, resolved relative
  to the value-assignment file's own location) and a flat mapping of canonical name → value.
- FR-2: A canonical name may identify a whole register (value applies across all its fields'
  combined bit range) or a single field (value applies to that field's bits only within its
  parent register).
- FR-3: A field with a declared numeric type ([[010-register-field-data-type]] FR-1) accepts a
  literal of the matching Python/YAML type (`int` for `uint`/`int`, a decimal for `fixed`/`float`)
  and is encoded to its raw bit pattern using that feature's type rules (two's complement for
  signed, Qm.n scaling for fixed-point, IEEE-754 for float). A field with no declared numeric type
  (or a whole-register assignment) accepts a plain non-negative integer, interpreted as the raw
  bit pattern directly — identical to how `resetValue` is specified today.
- FR-4: Any register/field in the target register map not named in the value-assignment file uses
  its declared `resetValue` (Goal 3) — the blob always covers one contiguous span from the memory
  space's base address to its last used address (`RegisterMap.span_memory_units`,
  `registermap/core/_registermap.py:182`), reusing that existing resolved value rather than
  recomputing a span independently (constitution.md §9's "don't recompute" principle applies here
  even though this isn't the `export/` pipeline itself).
- FR-5: Building the blob validates every assigned value against its target before producing any
  output: bit-width/range fit for raw/untyped assignments, and type-specific range/precision fit
  for typed assignments (e.g. a fixed-point value that doesn't losslessly fit its fraction bits,
  a float literal on a field whose declared width doesn't match, an out-of-range signed/unsigned
  integer). A single validation failure fails the whole build (no partial output).
- FR-6: A canonical name in the value-assignment file that doesn't exist in the target register
  map is a build-time error naming the offending entry, not a silently ignored key.
- FR-7: The resulting blob's byte layout is fully determined by the register map's already-resolved
  addresses/sizes and the memory space's `memory_unit_bits` — no independent address/size
  computation (constitution.md §9). Byte order (how a multi-byte memory unit's bits map to
  sequential output bytes) is a new concept this feature introduces (nothing in `export/` today
  serializes memory-unit values into a byte sequence — see design.md's Open questions for the
  concrete default).
- FR-8: A `build-block-write` CLI entry point (new `[project.scripts]` entry, following the same
  shape proposed for `import-svd` in [[015-cmsis-svd-import]]) takes a value-assignment file and
  an output path, and writes the blob.
- FR-9: A Python API (`registermap.blockwrite.assignment.parse`,
  `registermap.blockwrite.build.build_blob`) exposes the same functionality for programmatic use
  without going through the CLI.

## Non-functional requirements

- The value-assignment file format is a new compatibility surface once shipped, the same
  discipline constitution.md §6 applies to the register map YAML format — a later change to its
  shape should call out compatibility impact explicitly, even though §6 itself only names the
  register map format directly.
- Per constitution.md §8: coverage floor applies; unit tests for parsing/validation/encoding
  per numeric-type kind, and integration tests for full value-file → blob round trips against a
  real (small, hand-built) register map, since this touches whole-map resolution
  (constitution.md's integration-test trigger).
- Determinism: building the same value-assignment file against the same register map twice
  produces byte-identical output — no reliance on dict-ordering or other non-deterministic
  iteration (registers/fields are already visited in their resolved address order, per the
  existing domain model's ordering guarantees).

## Acceptance criteria

- Given a register map with three registers and a value-assignment file assigning only the
  middle one, when the blob is built, then it spans all three registers' combined address range,
  with the unassigned two rendered as their `resetValue`.
- Given a field with `dataType: float` (size 32) and an assigned value of `-3.5`, when the blob
  is built, then the corresponding 4 bytes equal the IEEE-754 binary32 encoding of `-3.5` in the
  configured byte order.
- Given a field with `dataType: fixed`, `fractionBits: 4`, `signed: true` over 12 bits, and an
  assigned value that requires more precision than 4 fraction bits provide (e.g. `12.7333`), when
  the blob is built, then a validation error is raised identifying the offending canonical name —
  no silently-rounded output.
- Given a value-assignment file naming a canonical name absent from the target register map, when
  the blob is built, then a build-time error names that entry (FR-6) and no output file is
  written.
- Given the same value-assignment file and register map built twice, then the two output blobs are
  byte-identical.

## Constitution compliance

- §4 (new persistent data models are pydantic): the value-assignment file's own shape gets a
  pydantic model in a new `registermap/core/io_model/`-adjacent or `blockwrite`-local module — to
  be placed precisely in `design.md`. It is a new, standalone file format (like SVD in
  [[015-cmsis-svd-import]]), not a change to `RegisterMap`'s own `io_model`.
- §5 (names are unique/scoped/hierarchical): value assignment addresses elements purely by their
  existing canonical name, so it inherits uniqueness/scoping for free — no new naming concept is
  introduced.
- §6 (YAML compatibility): the register map format is untouched (Non-goal 3); the new
  value-assignment format's own compatibility is called out in Non-functional requirements above.
- §7 (match surrounding convention): a brand-new package has no existing sibling convention to
  match — unlike [[009-rust-export]]'s `export/rust/`, which *did* have one to match (`export/c/`
  and `export/cpp/` were already snake_case post-`016`, so Rust export followed that established
  `export/` convention directly, not a fallback) — so per §7's closing note `blockwrite/` defaults
  to `core/`'s modern convention (snake_case, full type annotations, Google-style docstrings)
  instead.
- §8 (tests not optional): see Non-functional requirements.
- §9 (exporter reads, never recomputes): directly FR-4/FR-7 — address/size/span come from the
  already-resolved domain model, and byte-order is the one genuinely new piece of derivation this
  feature adds (flagged explicitly, not hidden as if it were already-resolved domain state).

## Open questions

- Byte order: nothing in the existing codebase defines how a `memory_unit_bits`-wide value
  becomes sequential output bytes (no `endian` concept exists anywhere in `registermap` today).
  This spec needs `design.md` to pick a default (little-endian, the common embedded/Cortex-M
  convention, is the likely candidate) and decide whether it's configurable (a CLI flag / a key in
  the value-assignment file) or fixed for v1.
- Mode enforcement (Non-goal 4): should assigning a value to a `Modes.RO` (read-only) register
  warn, fail, or be silently allowed? Needs a decision before implementation, not blocking this
  requirements document.
- Whether multiple value-assignment files should be composable (e.g. a "defaults" file plus an
  "overrides" file, later entries winning) is not addressed — v1 assumes one self-contained file
  per build. Worth a design.md note on whether that's a real near-term need or genuine future work.
- Whether the value-assignment file should be able to target only *part* of the register map's
  span (e.g. "just this one module") and produce a blob with a documented non-zero start address
  instead of always starting at the memory space's base address — currently assumed to always be
  the full map span (Goal 3/FR-4); worth confirming this is the common case before locking it in.
