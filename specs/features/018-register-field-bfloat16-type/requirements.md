# Requirements: Register/Field bfloat16 Data Type

Status: Draft
Author: Russell Smiley
Date: 2026-09-18
Related spec(s): [[010-register-field-data-type]] (introduces `dataType`/`fractionBits`/`signed`
and the `float` kind this spec adds a sibling to; `bfloat16` was originally drafted as part of
that spec and extracted here once review found it needed its own `resetValue`/export-mapping
decisions rather than shipping as an unusable reserved stub), [[011-register-value-assignment-
block-write]] (the feature that will actually need to encode a Python float literal into a
`bfloat16` field's raw bits, the same way it already needs to for `float`), `specs/constitution.md`

## Problem statement

[[010-register-field-data-type]] lets a field declare its raw bits are interpreted as `float`
(IEEE-754 binary16/32/64) and several other kinds, but has no way to declare a field holds
`bfloat16` (Google Brain float: 1 sign bit, 8 exponent bits, 7 mantissa bits — the same exponent
range as IEEE-754 binary32, truncated to 16 bits total). `bfloat16` is a distinct, non-IEEE-754
format from `float`'s own 16-bit option (binary16: 1-5-10) — a field genuinely holding `bfloat16`
data today has no correct way to say so, and tagging it `dataType: float` at size 16 would
misdescribe its actual bit layout. `bfloat16` sees real use on ML/DSP accelerator silicon
(register maps for such devices are a stated use case of this project), so this is a real gap,
not a hypothetical one.

## Goals

1. A field can declare `dataType: bfloat16`, the same way it can declare `float`/`fixed`/etc.
   today ([[010-register-field-data-type]] FR-1), and have that declaration validated and
   round-trip through YAML the same way every other kind does.
2. `bfloat16` is recognized as a distinct kind from `float`, never conflated with or accepted as
   an alias for `float` at size 16.

## Non-goals

1. No change to how `resetValue` is stored or validated — a `bfloat16` field's `resetValue` stays
   a plain raw-bits integer, unchecked as a legal non-NaN pattern, identical to how `float`/`fixed`
   already behave today ([[010-register-field-data-type]] Non-goal 4).
2. No Python-level conversion between a `bfloat16` field's raw bits and a Python `float` (encoding
   a literal value into the correct 16-bit pattern, or decoding the reverse). That conversion work
   belongs to whichever feature actually assigns typed literal values to fields —
   [[011-register-value-assignment-block-write]]'s `encode.py` today handles `float` via Python's
   `struct` module, which has no `bfloat16` format character; extending it to cover `bfloat16` is
   that spec's own follow-on work, not this one's. This spec only adds the `dataType` tag and its
   validation, exactly matching [[010-register-field-data-type]]'s own scope boundary.
3. No generated C/C++/Rust export support. `export/c/elements/field.py`'s `Field.type` inference
   is unchanged — a future exporter spec can map `dataType: bfloat16` to a target-specific keyword
   (see Open questions).
4. No reserved/stub placeholder behaviour. Unlike the version of this feature originally drafted
   inside [[010-register-field-data-type]], `bfloat16` here is a fully working kind from the
   moment it ships — there is no `NotImplementedError`-rejecting intermediate state.

## User-facing behaviour

```yaml
field:
  name: temperatureGain
  size: 16
  resetValue: 0x3F80
  dataType: bfloat16
```

```python
field["dataType"] = "bfloat16"
field["dataType"]  # -> 'bfloat16'
```

Setting `dataType: bfloat16` on a field whose size isn't exactly 16 raises a `ConfigurationError`
at set time (Python API) or at load time (YAML), the same way every other size-constrained kind
in [[010-register-field-data-type]] already behaves.

## Functional requirements

- FR-1: `DataTypeKind` (`core/io_model/_field.py`) gains a `BFLOAT16 = "bfloat16"` member,
  alongside the 8 kinds [[010-register-field-data-type]] already defines.
- FR-2: A field's declared size must be exactly 16 when `dataType == 'bfloat16'`, validated the
  same way `float`'s per-kind width table entry already is ([[010-register-field-data-type]]
  FR-3) — added as one more row to that same table/validator, not a parallel mechanism.
- FR-3: `fractionBits`/`signed` must be left at their defaults when `dataType == 'bfloat16'`,
  the same constraint every non-`fixed` kind already has ([[010-register-field-data-type]] FR-4).
- FR-4: `dataType: bfloat16` round-trips through `RegisterMap.from_yaml_data`/`to_yaml_data`
  exactly like every other declared (non-default) kind — no default-collapse applies to it (that
  only applies to the `uint`/`0`/`False` default combination).
- FR-5: Re-validation on a later size change (a `bfloat16` field resized away from 16) raises,
  the same way [[010-register-field-data-type]] FR-5 already requires for every size-constrained
  kind.

## Non-functional requirements

- Per constitution.md §8: coverage floor applies; unit tests for the new kind's size validation
  and YAML round-trip, mirroring [[010-register-field-data-type]]'s own test shape exactly (same
  test files, one more kind added to each existing table-driven test where practical, rather than
  a parallel test file).
- Backward compatibility (constitution.md §6): purely additive — a new recognized enum value on
  an already-optional key. No existing register map's `to_yaml_data()` output changes.

## Acceptance criteria

1. Given a field of size 16, when `dataType` is set to `bfloat16`, then it's accepted; given a
   field of size 32, when `dataType` is set to `bfloat16`, then a `ConfigurationError` is raised.
2. Given a field with `dataType = 'bfloat16'`, when `fractionBits` or `signed` is set to a
   non-default value, then a `ConfigurationError` is raised (FR-3).
3. Given a field with `dataType = 'float'` at size 16, it remains accepted and distinct from
   `bfloat16` — setting one never implicitly accepts or is treated as the other.
4. Given a YAML document with a field declaring `dataType: bfloat16`, when loaded and re-saved,
   then the document round-trips byte-for-byte, including the `dataType: bfloat16` key (FR-4).
5. Given a field with `dataType = 'bfloat16'` at size 16, when the field's size is later changed
   to 32, then re-validation raises (FR-5).

## Constitution compliance

- §4 (new persistent data models are pydantic, wrapped for compatibility): adds one enum member
  and one validator table row to `core/io_model/_field.py`'s existing `FieldData`/`DataTypeKind`
  — no new pydantic model, extending the mechanism [[010-register-field-data-type]] already
  establishes.
- §6 (YAML compatibility): additive only — a new recognized value for an already-optional key.
- §7 (match surrounding convention): follows [[010-register-field-data-type]]'s own established
  convention directly (this spec is purely an extension of that feature's mechanism, not a new
  subsystem), so there's no fresh convention question to resolve here.
- §8 (tests not optional): see Non-functional requirements.
- §9 (exporter reads, never recomputes): not engaged — no exporter changes (Non-goal 3).

## Open questions

- Sequencing: [[010-register-field-data-type]] is itself still `Status: Draft` and unimplemented
  — `DataTypeKind`/`FieldData`'s `data_type`/`fraction_bits`/`signed` fields this spec's FRs build
  on don't exist in `core/io_model/` yet. This spec cannot move past `Draft` review into
  implementation until `010` lands, the same forward-reference relationship `010`'s own Open
  questions section already has with this spec.
- Export mapping: there's no portable C keyword for `bfloat16` across target toolchains (Clang
  and some ARM/RISC-V targets expose `__bf16` as a storage-only type, similar to `__fp16` for
  binary16; GCC support varies by target/version; many embedded toolchains have none at all).
  Out of scope for this spec (Non-goal 3) but flagged for whoever picks up the export-mapping
  follow-on: needs a documented per-target keyword choice or a software pack/unpack helper.
- `resetValue` encoding ergonomics: [[011-register-value-assignment-block-write]]'s `encode.py`
  will eventually need to accept a Python `float` literal for a `bfloat16` field and produce the
  correct truncated-round 16-bit pattern (Python's `struct` module has no native `bfloat16`
  support, unlike its `'e'`/`'f'`/`'d'` format characters for binary16/32/64). Not this spec's
  concern (Non-goal 2) but noted so that spec's own design doesn't rediscover the gap from
  scratch.
