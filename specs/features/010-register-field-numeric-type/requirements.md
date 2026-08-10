# Requirements: Register/Field Numeric Type

Status: Draft
Author: Russell Smiley
Date: 2026-08-08
Related spec(s): [[011-register-value-assignment-block-write]] (consumes this feature's type
metadata to encode literal values into raw bit patterns), `specs/constitution.md`

## Problem statement

A `Field` today has a bit size and a `resetValue` (`registermap/core/elements/field/_field.py`),
but no notion of what kind of number those bits actually represent. Every field is implicitly an
unsigned integer occupying its raw bit pattern — there is no way to say "this 32-bit field is an
IEEE-754 float", "this 12-bit field is a signed Q7.4 fixed-point value", or even "this field is a
signed integer, not unsigned". A user modelling a calibration register, a sensor reading, or any
register holding a scaled/signed quantity has no way to record that in the register map itself;
the meaning lives only in a comment, datasheet, or the head of whoever wrote the YAML. Downstream
consumers (the exporter, and the value-assignment feature in
[[011-register-value-assignment-block-write]], which needs to turn a human-typed literal like
`-3.5` or `12.75` into the correct raw bits) have nothing in the domain model to read this from.

## Goals

1. A `Field` (and, since a `Register`'s value is defined by its fields, transitively a
   single-field `Register`) can optionally declare a numeric type: unsigned integer, signed
   integer, fixed-point (Qm.n, optionally signed), or IEEE-754 float (binary16/32/64).
2. A field with no declared numeric type behaves exactly as today: an unsigned integer over its
   raw bit pattern. This is not just the default value of the new attribute — it is the existing,
   unchanged behaviour, so every register map written before this feature exists continues to
   mean exactly what it already means.
3. Declaring a numeric type is validated against the field's bit size at the point it's set (and
   whenever the field's size subsequently changes) — e.g. a float type requires a size of exactly
   16, 32, or 64 bits; a fixed-point type's fraction bits (plus a sign bit, if signed) cannot
   exceed the field's size.
4. The numeric type is queryable from the domain model so other code (starting with
   [[011-register-value-assignment-block-write]]) can convert between a logical numeric value and
   the field's raw bit pattern without re-deriving type rules itself.

## Non-goals

1. No enum/named-value typing (a closed set of named bit patterns, SVD's `enumeratedValues`
   equivalent) in v1 — only numeric interpretation of the raw bits. A future feature can add
   enum typing on top of this one without conflicting with it.
2. No register-level numeric type distinct from its fields' — a numeric type is field-level only.
   A register that logically holds "one number" expresses that as a single field spanning the
   register's full width, exactly as it would today for any other single-field register.
3. No change to `export/c`/`export/cpp` generated types in v1. `export/c/elements/field.py`'s
   `Field.type` keeps inferring the smallest unsigned `uintN_t` container from bit size alone,
   regardless of a field's declared numeric type. Making generated C/C++ types (`float`, a signed
   type, a fixed-point representation) honour this metadata is a natural fast-follow, not part of
   this spec (constitution.md §9 is unaffected either way — no new computation is introduced,
   only the option to do so later).
4. No change to how `resetValue` is *stored* — it remains a plain non-negative integer raw bit
   pattern (`ResetValueParameter`, `registermap/core/elements/field/_parameters.py`), exactly
   as today. A numeric type changes how that stored bit pattern is *interpreted* (e.g. as two's
   complement for a signed type), not how it's stored. Whether `resetValue` itself should gain a
   type-aware, human-readable YAML representation (e.g. writing `-3.5` instead of the raw bits) is
   an open question below, not assumed in scope.
5. Not a general-purpose unit-conversion or scaling system (e.g. "this field is in millivolts,
   multiply by 3.3/4096") — numeric type describes bit-pattern *encoding*, not physical-unit
   *scaling*. Out of scope entirely for this feature.

## User-facing behaviour

Python API (mirroring how `resetValue`/`size` are already set via `__setitem__`,
`docs/getting-started-using-python.rst`'s style):

```python
calibration = register.addField("gain", [0, 31])
calibration["numericType"] = "float"  # binary32 — size must already be 32

offset = register.addField("offset", [0, 11])
offset["numericType"] = "fixed"
offset["fractionBits"] = 4
offset["signed"] = True  # Q7.4 signed fixed-point over 12 bits

# unspecified numericType: unchanged today's behaviour (unsigned raw bits)
raw = register.addField("raw_counter", [0, 15])
```

YAML (new, optional keys alongside existing flat `field:` keys —
`docs/getting-started-using-yaml.rst`'s style):

```yaml
field:
  name: gain
  size: 32
  resetValue: 0x00000000
  numericType: float
---
field:
  name: offset
  size: 12
  resetValue: 0x000
  numericType: fixed
  fractionBits: 4
  signed: true
```

A field with no `numericType` key loads and behaves exactly as it does today.

## Functional requirements

- FR-1: A field's numeric type is one of `uint` (default when unspecified), `int` (signed
  two's-complement), `fixed` (Qm.n, with a separate `signed` flag), or `float` (IEEE-754
  binary16/32/64).
- FR-2: Setting `numericType = 'fixed'` requires `fractionBits` (a non-negative integer); it
  accepts an optional `signed` flag (default `False`). The implied integer bit width is derived
  as `field.size - fractionBits - (1 if signed else 0)`, not stored redundantly, and must be
  `>= 0`.
- FR-3: Setting `numericType = 'float'` requires the field's current size to be exactly 16, 32,
  or 64 bits; setting it on a field of any other size raises a validation error immediately
  (not deferred to a later size change).
- FR-4: `fractionBits`/`signed` are meaningless for `uint`/`int`/`float` and must be left at their
  defaults for those kinds — setting them together with an incompatible `numericType` raises a
  validation error rather than being silently ignored, so a typo doesn't produce a
  quietly-wrong interpretation.
- FR-5: If a field's size changes after a numeric type was set (`fixed`'s bit budget or `float`'s
  exact-width requirement), the existing numeric type is re-validated against the new size using
  the same rule as FR-2/FR-3, raising if it's no longer valid — mirroring how
  `ResetValueParameter`/`SizeParameter` are already coupled
  (`registermap/core/elements/field/_parameters.py`) so a numeric type can't silently go
  inconsistent with its field's actual width.
- FR-6: A field's numeric type round-trips through YAML save/load
  (`registermap/core/elements/field/_field.py`'s `to_yaml_data`/`from_yaml_data`); a document
  with no `numericType` key loads with the field defaulting to `uint` (constitution.md §6 — old
  documents keep meaning exactly what they meant).
- FR-7: The numeric type is readable from the live `Field` object (e.g.
  `field['numericType']`, `field['fractionBits']`, `field['signed']`) so other code — starting
  with [[011-register-value-assignment-block-write]] — can convert a logical value to/from the
  field's raw bit pattern without re-implementing these rules.

## Non-functional requirements

- Backward compatibility (constitution.md §6): the new YAML keys are optional/additive; every
  register map written before this feature exists is unaffected, both in what it loads as and in
  what `resetValue`'s stored raw bits mean.
- Coverage floor (constitution.md §8) applies as usual; validation edge cases (fraction bits
  overflowing available width, wrong float width, incompatible key combinations, size changing
  after the type was set) need explicit unit test coverage, not just the happy path.

## Acceptance criteria

- Given a field of size 32, when `numericType` is set to `float`, then it's accepted; given a
  field of size 10, when `numericType` is set to `float`, then a `ConfigurationError` is raised.
- Given a field of size 12, when `numericType = 'fixed'`, `fractionBits = 4`, `signed = True` are
  set, then it's accepted (implied integer bits = 7); given `fractionBits = 12` on the same field
  with `signed = True`, then a `ConfigurationError` is raised (no room left for a sign bit).
- Given a field with no `numericType` set, when its `resetValue`/`size` are read or written, then
  behaviour is identical to the field's behaviour before this feature existed.
- Given a field with `numericType = 'fixed'`, `fractionBits = 4` over a 12-bit field, when the
  field's size is later reduced to 8 bits, then re-validation raises rather than silently leaving
  an inconsistent (`fractionBits > size`) numeric type in place.
- Given a YAML document with no `numericType` key on any field, when loaded, then every field's
  numeric type reads as `uint` and the document round-trips (`to_yaml_data` after `from_yaml_data`)
  byte-for-byte equivalent to today's output (no new keys appear for fields that didn't specify
  one — see Open questions on whether `to_yaml_data` writes `numericType: uint` explicitly or
  omits it for the default case).

## Constitution compliance

- §4 (new persistent data models are pydantic, wrapped for compatibility): a corresponding
  `NumericType` pydantic model is added to `core/io_model/field.py`'s `FieldData`. However,
  unlike `MemoryConfiguration` (which legacy `core/memory/_configuration.py` genuinely wraps),
  `core/elements/field/_field.py`'s `Field` does **not** currently wrap `io_model.FieldData`
  at all — it's a fully independent, hand-rolled `Parameter`-dict implementation, the same
  situation `reset_value` is already in today (it exists in both `FieldData.reset_value` and
  `Field`'s `ResetValueParameter`, unconnected). This feature follows that same existing
  precedent rather than inventing a new pattern or taking on an unrelated "wrap `Field` in
  `io_model`" migration; see `design.md`'s Alternatives considered for why finishing that wrap is
  out of scope here.
- §6 (YAML compatibility): covered above — additive, optional keys only.
- §7 (match surrounding convention) — **updated per `specs/features/013-structure-to-core-
  elements-migration/`**, which landed after this requirements doc was first written and
  changed what "surrounding convention" means here: `core/elements/field/`'s *internal* Python
  style (locals, private methods, class/attribute naming) is no longer legacy camelCase — `013`
  tasks 3/9/15 modernized it to snake_case/full-type-annotations, matching every other `core/`
  subpackage. The new `NumericTypeParameter` class and its internals (validation methods,
  locals) should follow that snake_case convention, matching `ResetValueParameter`'s *current*
  shape (not its pre-`013` shape). This does **not** change the YAML key spelling —
  `numericType`/`fractionBits`/`signed` stay camelCase in the YAML document regardless of
  internal Python style, since YAML key casing is an on-disk-format decision (constitution.md
  §6), orthogonal to internal code style and untouched by `013`. `core/io_model/field.py`
  itself is already snake_case/pydantic and stays that way for the model added there.
- §8 (tests not optional): see Non-functional requirements above.
- §9 (exporter reads, never recomputes): not engaged in v1 per Non-goal 3 — no exporter changes.

## Open questions

- Should `to_yaml_data` write `numericType: uint` explicitly for every field once this feature
  ships, or omit the key entirely when it's the (default) `uint` case, to keep the emitted YAML
  for unchanged maps byte-identical to today's output? Leaning omit, to be confirmed in
  `design.md`.
- Should `resetValue` gain a type-aware human-readable YAML form (e.g. a `float`-typed field's
  `resetValue` written as `-3.5` instead of its raw `uint32` bit pattern) as a fast-follow, or
  stay a raw-bits integer forever with type-aware literals only entering through
  [[011-register-value-assignment-block-write]]'s separate value-assignment file? Flagged as
  Non-goal 4 above; needs a decision before or alongside that spec, not blocking this one.
- Exact Python/YAML key spelling (`numericType`/`fractionBits`/`signed` vs. alternatives) is a
  judgment call for `design.md` to lock in — the above is illustrative, matching the existing
  flat-key, camelCase-in-YAML convention (`resetValue`, `fixedAddress`), not fixed by this
  requirements document.
