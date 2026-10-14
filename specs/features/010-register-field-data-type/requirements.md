# Requirements: Register/Field Data Type

Status: Draft
Author: Russell Smiley
Date: 2026-09-18
Related spec(s): [[011-register-value-assignment-block-write]] (consumes this feature's type
metadata to encode literal values into raw bit patterns), [[018-register-field-bfloat16-type]]
(extracted from an earlier draft of this spec — `bfloat16` is deliberately out of scope here, see
design.md's Alternatives considered), `specs/constitution.md`

## Problem statement

A `Field` today has a bit size and a `resetValue` (`registermap/core/elements/field/_field.py`),
but no notion of what those bits actually represent. Every field is implicitly an unsigned integer
occupying its raw bit pattern — there is no way to say "this 32-bit field is an IEEE-754 float",
"this 12-bit field is a signed Q7.4 fixed-point value", "this field is a signed integer, not
unsigned", or even "this field isn't a number at all — it's an ASCII character" or "a
binary-coded-decimal digit, the way an RTC chip's seconds register works". A user modelling a
calibration register, a sensor reading, a device-ID string, or a real-time-clock register has no
way to record that in the register map itself; the meaning lives only in a comment, datasheet, or
the head of whoever wrote the YAML. Downstream consumers (the exporter, and the value-assignment
feature in [[011-register-value-assignment-block-write]], which needs to turn a human-typed
literal like `-3.5` or `12.75` into the correct raw bits) have nothing in the domain model to read
this from.

## Goals

1. A `Field` (and, since a `Register`'s value is defined by its fields, transitively a
   single-field `Register`) can optionally declare a data type: unsigned integer, signed
   integer, fixed-point (Qm.n, optionally signed), IEEE-754 float (binary16/32/64), a
   single-bit boolean flag, binary-coded decimal, a single ASCII/Latin-1 character, or a
   fixed-length run of packed characters. Every kind beyond `uint`/`int`/`fixed`/`float`
   reinterprets the field's existing raw bits — none of them change how a field stores its
   value.
2. A field with no declared data type behaves exactly as today: an unsigned integer over its
   raw bit pattern. This is not just the default value of the new attribute — it is the existing,
   unchanged behaviour, so every register map written before this feature exists continues to
   mean exactly what it already means.
3. Declaring a data type is validated against the field's bit size at the point it's set (and
   whenever the field's size subsequently changes) — e.g. a float type requires a size of exactly
   16, 32, or 64 bits; a fixed-point type's fraction bits (plus a sign bit, if signed) cannot
   exceed the field's size; a boolean requires exactly 1 bit; a character requires exactly 8
   bits; binary-coded-decimal and packed-character-string types require a size that's a positive
   whole multiple of, respectively, 4 bits (one decimal digit per nibble) and 8 bits (one
   character per byte).
4. The data type is queryable from the domain model so other code (starting with
   [[011-register-value-assignment-block-write]]) can convert between a logical value and
   the field's raw bit pattern without re-deriving type rules itself.

## Non-goals

1. No enum/named-value typing (a closed set of named bit patterns, SVD's `enumeratedValues`
   equivalent) in v1 — only the fixed, built-in interpretations of the raw bits listed in Goal 1.
   A future feature can add enum typing on top of this one without conflicting with it: unlike
   every kind this spec does add, an enum needs a name→value mapping, not just a type tag, so it
   doesn't fit as "one more kind" without its own design pass regardless.
2. No register-level data type distinct from its fields' — a data type is field-level only.
   A register that logically holds "one value" expresses that as a single field spanning the
   register's full width, exactly as it would today for any other single-field register.
3. No change to `export/c`/`export/cpp` generated types in v1. `export/c/elements/field.py`'s
   `Field.type` keeps inferring the smallest unsigned `uintN_t` container from bit size alone,
   regardless of a field's declared data type. Making generated C/C++ types (`float`, a signed
   type, a fixed-point representation, `bool`, `char`, a `char[N]` array) honour this metadata is
   a natural fast-follow, not part of this spec (constitution.md §9 is unaffected either way — no
   new computation is introduced, only the option to do so later).
4. No change to how `resetValue` is *stored* — it remains a plain non-negative integer raw bit
   pattern (`ResetValueParameter`, `registermap/core/elements/field/_parameters.py`), exactly
   as today. A data type changes how that stored bit pattern is *interpreted* (e.g. as two's
   complement for a signed integer, or as packed ASCII bytes for a string), not how it's stored —
   this applies equally to the non-numeric kinds (`bcd`/`char`/`str`): their `resetValue` isn't
   validated against the interpretation they declare (e.g. a `bcd` field's nibbles aren't checked
   as valid decimal digits). Whether `resetValue` itself should gain a type-aware, human-readable
   YAML representation (e.g. writing `-3.5` instead of the raw bits) is an open question below,
   not assumed in scope.
5. Not a general-purpose unit-conversion or scaling system (e.g. "this field is in millivolts,
   multiply by 3.3/4096") — data type describes bit-pattern *encoding*, not physical-unit
   *scaling*. Out of scope entirely for this feature.
6. No dedicated "address"/"pointer" kind — it would imply no different bit-level encoding or
   validation than `uint` already provides, so it's pure label noise; a `description`/`summary`
   string already covers "this uint happens to be an address" today.

## User-facing behaviour

Python API (mirroring how `resetValue`/`size` are already set via `__setitem__`,
`docs/getting-started-using-python.rst`'s style):

```python
calibration = register.addField("gain", [0, 31])
calibration["dataType"] = "float"  # binary32 — size must already be 32

offset = register.addField("offset", [0, 11])
offset["dataType"] = "fixed"
offset["fractionBits"] = 4
offset["signed"] = True  # Q7.4 signed fixed-point over 12 bits

seconds = register.addField("seconds", [0, 7])
seconds["dataType"] = "bcd"  # e.g. a real-time-clock seconds register

# unspecified dataType: unchanged today's behaviour (unsigned raw bits)
raw = register.addField("raw_counter", [0, 15])
```

YAML (new, optional keys alongside existing flat `field:` keys —
`docs/getting-started-using-yaml.rst`'s style):

```yaml
field:
  name: gain
  size: 32
  resetValue: 0x00000000
  dataType: float
---
field:
  name: offset
  size: 12
  resetValue: 0x000
  dataType: fixed
  fractionBits: 4
  signed: true
---
field:
  name: seconds
  size: 8
  resetValue: 0x00
  dataType: bcd
```

A field with no `dataType` key loads and behaves exactly as it does today.

## Functional requirements

- FR-1: A field's data type is one of `uint` (default when unspecified), `int` (signed
  two's-complement), `fixed` (Qm.n, with a separate `signed` flag), `float` (IEEE-754
  binary16/32/64), `bool` (a single-bit flag), `bcd` (binary-coded decimal, one decimal digit per
  nibble), `char` (one ASCII/Latin-1 byte), or `str` (a fixed-length run of packed
  bytes-as-characters).
- FR-2: Setting `dataType = 'fixed'` requires `fractionBits` (a non-negative integer); it
  accepts an optional `signed` flag (default `False`). The implied integer bit width is derived
  as `field.size - fractionBits - (1 if signed else 0)`, not stored redundantly, and must be
  `>= 0`.
- FR-3: Each size-constrained kind is validated against the field's current size at the point
  `dataType` is set, raising immediately (not deferred to a later size change) if it doesn't
  hold: `float` requires exactly 16, 32, or 64 bits; `bool` requires exactly 1 bit; `char`
  requires exactly 8 bits; `bcd` and `str` each require a positive size that's a whole multiple
  of, respectively, 4 bits and 8 bits. `uint`/`int`/`fixed` impose no size requirement of their
  own (`fixed`'s own bound is FR-2's, not a fixed/aligned width).
- FR-4: `fractionBits`/`signed` are meaningless for every kind except `fixed` and must be left at
  their defaults for those kinds. This is enforced symmetrically in both directions: setting
  `fractionBits`/`signed` to a non-default value together with an incompatible `dataType` raises a
  validation error, and so does setting `dataType` away from `fixed` while `fractionBits`/`signed`
  are still non-default from a prior assignment — neither direction is silently ignored or
  silently auto-corrected, so a typo never produces a quietly-wrong interpretation or a surprise
  state change the caller didn't ask for.
- FR-5: If a field's size changes after a data type was set, the existing data type is
  re-validated against the new size using the same rule as FR-2/FR-3, raising if it's no longer
  valid — mirroring how `ResetValueParameter`/`SizeParameter` are already coupled
  (`registermap/core/elements/field/_parameters.py`) so a data type can't silently go
  inconsistent with its field's actual width.
- FR-6: A field's data type round-trips through YAML save/load; a document with no `dataType` key
  loads with the field defaulting to `uint` (constitution.md §6 — old documents keep meaning
  exactly what they meant). See `design.md` for where this actually happens in the current
  `RegisterMap`-level whole-tree encode/decode mechanism — no per-field `to_yaml_data`/
  `from_yaml_data` exists any more for this to hook into directly.
- FR-7: The data type is readable from the live `Field` object (e.g.
  `field['dataType']`, `field['fractionBits']`, `field['signed']`) so other code — starting
  with [[011-register-value-assignment-block-write]] — can convert a logical value to/from the
  field's raw bit pattern without re-implementing these rules.
- FR-8: `bcd`/`char`/`str` do not validate `resetValue` against the interpretation they declare
  (e.g. a `bcd` field's nibbles are not checked as valid decimal digits 0-9, a `char`/`str`
  field's bytes are not checked as printable ASCII) — consistent with Non-goal 4 and the existing
  precedent that `float`/`fixed` don't validate `resetValue`'s bits as a legal IEEE-754/fixed-point
  pattern either.

## Non-functional requirements

- Backward compatibility (constitution.md §6): the new YAML keys are optional/additive; every
  register map written before this feature exists is unaffected, both in what it loads as and in
  what `resetValue`'s stored raw bits mean.
- Coverage floor (constitution.md §8) applies as usual; validation edge cases (fraction bits
  overflowing available width, wrong float width, incompatible key combinations, size changing
  after the type was set) need explicit unit test coverage, not just the happy path.

## Acceptance criteria

1. Given a field of size 32, when `dataType` is set to `float`, then it's accepted; given a
   field of size 10, when `dataType` is set to `float`, then a `ConfigurationError` is raised.
2. Given a field of size 1, when `dataType` is set to `bool`, then it's accepted; given a field of
   size 2, when `dataType` is set to `bool`, then a `ConfigurationError` is raised.
3. Given a field of size 8, when `dataType` is set to `bcd`, then it's accepted; given a field of
   size 6, when `dataType` is set to `bcd`, then a `ConfigurationError` is raised (not a whole
   multiple of 4).
4. Given a field of size 12, when `dataType = 'fixed'`, `fractionBits = 4`, `signed = True` are
   set, then it's accepted (implied integer bits = 7); given `fractionBits = 12` on the same field
   with `signed = True`, then a `ConfigurationError` is raised (no room left for a sign bit).
5. Given a field with no `dataType` set, when its `resetValue`/`size` are read or written, then
   behaviour is identical to the field's behaviour before this feature existed.
6. Given a field with `dataType = 'fixed'`, `fractionBits = 4` over a 12-bit field, when the
   field's size is later reduced to 8 bits, then re-validation raises rather than silently leaving
   an inconsistent (`fractionBits > size`) data type in place.
7. Given a YAML document with no `dataType` key on any field, when loaded, then every field's
   data type reads as `uint` and the document round-trips (`to_yaml_data` after `from_yaml_data`)
   byte-for-byte equivalent to today's output (no new keys appear for fields that didn't specify
   one — see Open questions on whether `to_yaml_data` writes `dataType: uint` explicitly or
   omits it for the default case).

## Constitution compliance

- §4 (new persistent data models are pydantic, wrapped for compatibility): three corresponding
  fields (`data_type`, `fraction_bits`, `signed`) are added to `core/io_model/_field.py`'s
  `FieldData` (note: this requirements doc was originally written before
  `specs/system/004-io-model-migration/` landed and referred to `core/io_model/field.py` without
  the leading underscore, and assumed `Field` didn't yet wrap `FieldData` at all — that migration
  is now complete, `Field` genuinely wraps `FieldData` via `__base`, and `design.md`'s "Domain
  model changes" section builds on that directly rather than the two-independent-representations
  precedent this bullet originally described).
- §6 (YAML compatibility): covered above — additive, optional keys only.
- §7 (match surrounding convention) — **updated per `specs/features/completed/013-structure-to-core-
  elements-migration/`**, which landed after this requirements doc was first written and
  changed what "surrounding convention" means here: `core/elements/field/`'s *internal* Python
  style (locals, private methods, class/attribute naming) is no longer legacy camelCase — `013`
  tasks 3/9/15 modernized it to snake_case/full-type-annotations, matching every other `core/`
  subpackage. `design.md` settles on adding `data_type`/`fraction_bits`/`signed` as three flat
  fields directly on `FieldData` (no dedicated `DataTypeParameter`-style class — see its
  "Alternatives considered"), so this bullet's only remaining obligation is that the new
  cross-field validator and any supporting code follow that same snake_case convention,
  matching `ResetValueParameter`'s *current* shape (not its pre-`013` shape). This does **not**
  change the YAML key spelling —
  `dataType`/`fractionBits`/`signed` stay camelCase in the YAML document regardless of
  internal Python style, since YAML key casing is an on-disk-format decision (constitution.md
  §6), orthogonal to internal code style and untouched by `013`. `core/io_model/_field.py`
  itself is already snake_case/pydantic and stays that way for the fields added there.
- §8 (tests not optional): see Non-functional requirements above.
- §9 (exporter reads, never recomputes): not engaged in v1 per Non-goal 3 — no exporter changes.

## Open questions

- Should the encode path write `dataType: uint` explicitly for every field once this feature
  ships, or omit the key entirely when it's the (default) `uint` case, to keep the emitted YAML
  for unchanged maps byte-identical to today's output? Leaning omit, confirmed in `design.md`
  (which also documents where this omission actually happens now — the shared
  `_encode_register_entry` whole-map post-processing step, not a per-field method).
- Should `resetValue` gain a type-aware human-readable YAML form (e.g. a `float`-typed field's
  `resetValue` written as `-3.5` instead of its raw `uint32` bit pattern) as a fast-follow, or
  stay a raw-bits integer forever with type-aware literals only entering through
  [[011-register-value-assignment-block-write]]'s separate value-assignment file? Flagged as
  Non-goal 4 above; needs a decision before or alongside that spec, not blocking this one.
- Exact Python/YAML key spelling (`dataType`/`fractionBits`/`signed` vs. alternatives) is a
  judgment call for `design.md` to lock in — the above is illustrative, matching the existing
  flat-key, camelCase-in-YAML convention (`resetValue`, `fixedAddress`), not fixed by this
  requirements document.
- `char`/`str` byte order (which byte is the first character in a multi-byte field) has no
  existing precedent in this codebase to follow — flagged in `design.md`'s own Open questions,
  needs a decision in `tasks.md`.
