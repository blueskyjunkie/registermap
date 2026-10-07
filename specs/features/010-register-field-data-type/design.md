# Design: Register/Field Data Type

Status: Draft
Implements: `requirements.md` in this directory

## Summary

Add an optional data-type attribute to `Field`, generalising beyond pure numeric interpretation
of the raw bits: `uint` (default, today's implicit behaviour), `int` (signed two's-complement),
`fixed` (Qm.n, optionally signed, via a `fractionBits` + `signed` pair), `float` (IEEE-754
binary16/32/64), `bool` (a single-bit flag), `bcd` (binary-coded decimal, one decimal digit per
nibble), `char` (one ASCII/Latin-1 byte), and `str` (a fixed-length run of packed
bytes-as-characters). `bfloat16` was considered and is deliberately **not** included — tracked as
its own follow-on feature, [[018-register-field-bfloat16-type]], since it needs its own
`resetValue`/export-mapping decisions rather than riding along as a stub on this spec (see
Alternatives considered). Every kind beyond
`uint`/`int`/`fixed`/`float` reads the field's *existing* raw bits under a different
interpretation — none of them change how a field stores its value (still a plain integer
`resetValue`), only how that integer is read as a logical value. `enum` (a closed, named set of
values — SVD's `enumeratedValues` equivalent) is deliberately **not** included; see Alternatives
considered.

This spec was drafted before `specs/system/004-io-model-migration/` (`RM0`-`RM7`) landed, which
changed the actual mechanism available for adding a new `Field` attribute. That migration is now
**complete**: `Field` fully wraps `core/io_model/_field.py`'s `FieldData` via a private `__base`
(read through `Field.data`), and the whole-map YAML encode path
(`RegisterMap.to_yaml_data()`) reads directly off `__base.model_dump()` — there is no more
per-element `Field.to_yaml_data()`/`from_yaml_data()`, `__encode_core_parameters`, or
`__decode_field` to hook into; RM7 deleted all of them as dead code once nothing called them
standalone any more. This design builds on the *current* mechanism (`FieldData` field addition +
`Field.from_data()`/write-through mirroring), not the one the original draft assumed — see
"Domain model changes" below and the corrected "Alternatives considered" entry for why this also
changes the on-disk shape decision (flat top-level keys, not one nested sub-model).

## Affected components

| Component | Change |
|---|---|
| `registermap/core/io_model/_field.py` | New `DataTypeKind` enum; `FieldData` gains three flat fields (`data_type`/`fraction_bits`/`signed`, aliased `dataType`/`fractionBits`/`signed`) and a new `_validate_data_type` cross-field `model_validator` enforcing the per-kind size/alignment table and FR-2/FR-4 — not one nested sub-model, and not deferred to a separate live `Parameter`, see Alternatives considered |
| `registermap/core/elements/field/_field.py` | `_KEY_TO_BASE_ATTRIBUTE` gains `dataType`/`fractionBits`/`signed` (three more "migrated" scalar keys, same shape as `resetValue`/`size`); `__write_through_to_base`'s type dispatch gains a `bool` branch; `_commit_base`'s rebuild-and-trigger set gains the three new attributes so mutating any of them re-runs `FieldData`'s validator; `Field.from_data()` constructs plain `Parameter` holders for the three new keys (replacing the deleted `__decode_field`'s role) |
| `registermap/core/elements/module/_module.py` | `_encode_register_entry` (the shared per-register/per-field encode post-processing RM6 introduced) gains a default-collapse check for `dataType`/`fractionBits`/`signed`, mirroring its existing empty-`userDefined` strip — needed because a single whole-tree `model_dump()` has no notion of "omit when at this feature's own default", only pydantic's own `exclude_none` |
| `tests/ci/unit/core/elements/field/test_field_data.py` | New tests for data-type set/validate, extending existing `TestFieldFromData`-style coverage |
| `tests/ci/unit/core/io_model/test_field.py` | New tests for `DataTypeKind`/`FieldData`'s three new fields in isolation |
| `tests/ci/integration/test_yaml_io.py` | New whole-map round-trip test for the default-omission behaviour (see Test plan — this now needs an integration test, not just a unit test, because the omission happens at the whole-map encode layer) |

## Domain model changes

`core/io_model/_field.py` gains:

```python
class DataTypeKind(str, enum.Enum):
    UINT = "uint"
    INT = "int"
    FIXED = "fixed"
    FLOAT = "float"
    BOOL = "bool"
    BCD = "bcd"
    CHAR = "char"
    STR = "str"
```

and `FieldData` gains:

```python
data_type: DataTypeKind = pydantic.Field(
    default=DataTypeKind.UINT, alias="dataType"
)
fraction_bits: int = pydantic.Field(default=0, alias="fractionBits", ge=0)
signed: bool = pydantic.Field(default=False, alias="signed")


@pydantic.field_serializer("data_type")
def _serialize_data_type(self, value: DataTypeKind) -> str:
    # Matches RM6's established technique (RegisterData.mode,
    # ModuleData/RegisterData.structured_name): force plain str output
    # unconditionally, since a bare python-mode model_dump() otherwise
    # returns the enum member object itself, not its value.
    return value.value
```

**Three flat fields, not one nested `DataType` sub-model — this is a correction to the original
draft, not just a rename.** The original draft (and `design_new.md`, which only renamed
`NumericType`/`NumericTypeKind` to `DataType`/`DataTypeKind` without otherwise updating this
section) grouped `kind`/`fraction_bits`/`signed` into one pydantic sub-model, then separately
asserted the on-disk YAML shape as three independent flat keys (`numericType`, `fractionBits`,
`signed`) — those two decisions were never actually compatible under today's encode mechanism.
Before RM6, that mismatch didn't matter: `Field.__encode_core_parameters` hand-wrote each YAML key
independently of how the Python-side data happened to be grouped. Since RM6/RM7, encode is a
single `__base.model_dump(by_alias=True, exclude_none=True)` over the whole tree — the pydantic
field *shape* directly dictates the on-disk *shape*. A nested `DataType` sub-model would therefore
serialize as `dataType: {kind: fixed, fractionBits: 4, signed: true}` (one key, a nested mapping),
not the three independent top-level keys `requirements.md`'s own YAML example shows. Three flat
`FieldData` fields produce the flat shape directly, with no post-processing needed to unwrap a
sub-model.

**Cross-field validation lives on `FieldData` itself, not a dedicated live `Parameter` class —
a second correction, caught by `spec-reviewer` against this design's own first draft.** That first
draft proposed a `DataTypeParameter` mirroring `ResetValueParameter`'s shape (its own
`__number_bits`/`validate()`, reasoning "the model has no notion of the owning field's bit size").
That reasoning doesn't hold here: `size: BitSize` is already a field on `FieldData` itself
(`core/io_model/_field.py:84`), and `FieldData` already has a working same-model cross-field
validator doing exactly this kind of check —
`_validate_reset_value_and_size` (`model_validator(mode="after")`, `_field.py:125-140`) reaches
across `self.reset_value` and `self.size` today. `ResetValueParameter` needed its own
`__number_bits` copy only because *it* lives on a different object than `size` (a `Field`-level
cross-*object* coupling problem) — `data_type`/`fraction_bits`/`signed`/`size` would all be
sibling fields on the *same* `FieldData` model, so that problem doesn't exist for this feature.
The per-kind width/alignment table below and `fixed`'s `fraction_bits + (1 if signed else
0) <= size` bound, plus FR-4's "extra keys require the matching kind" rule, all become one
extended `model_validator(mode="after")` on `FieldData` (either widening
`_validate_reset_value_and_size` or a sibling validator run alongside it):

```python
_EXACT_WIDTHS = {
    DataTypeKind.FLOAT: {16, 32, 64},
    DataTypeKind.BOOL: {1},
    DataTypeKind.CHAR: {8},
}
_ALIGNMENT = {
    DataTypeKind.BCD: 4,  # one decimal digit per nibble
    DataTypeKind.STR: 8,  # one character per byte
}


@pydantic.model_validator(mode="after")
def _validate_data_type(self: "FieldData") -> "FieldData":
    if self.data_type != DataTypeKind.FIXED and (
        self.fraction_bits != 0 or self.signed
    ):
        raise ValueError(
            f"fractionBits/signed are only valid for 'fixed', "
            f"got {self.data_type}"
        )

    exact = _EXACT_WIDTHS.get(self.data_type)
    if exact is not None and self.size not in exact:
        raise ValueError(
            f"{self.data_type} requires size in {exact}, got {self.size}"
        )

    alignment = _ALIGNMENT.get(self.data_type)
    if alignment is not None and (self.size == 0 or self.size % alignment != 0):
        raise ValueError(
            f"{self.data_type} requires size to be a positive multiple of "
            f"{alignment}, got {self.size}"
        )

    if self.data_type == DataTypeKind.FIXED:
        sign_bit = 1 if self.signed else 0
        if self.fraction_bits + sign_bit > self.size:
            raise ValueError("fractionBits (+1 if signed) exceeds field size")

    return self
```

This is defense-in-depth in the same spirit constitution §4 already expects of pydantic models:
constructing a `FieldData` directly (bypassing `Field` entirely) with an invalid combination is
now caught at validation time, the same guarantee `reset_value`/`size` already have — not deferred
to whatever happens to call a separate live-Parameter's `validate()` method later. `DataTypeKind`
is still a plain shared enum (no separate `DataType` sub-model, per the correction above), used
directly as `FieldData.data_type`'s type.

**Wiring point (corrected from the original draft): `Field.from_data()`/`_commit_base()`, not the
deleted `__decode_field`.** `Field.from_data(model: FieldData, parent_register=None)` is today's
sole construction-from-YAML path (`_field.py:370`) — it builds each `__core_data` entry directly
from the already-validated model, the same way it already does for `resetValue`/`size`
(`field.__core_data["resetValue"] = ResetValueParameter(value=model.reset_value,
size=model.size)`, `_field.py:380-382`). This design extends `_KEY_TO_BASE_ATTRIBUTE`
(`_field.py:51-57`) with `"dataType": "data_type"`, `"fractionBits": "fraction_bits"`,
`"signed": "signed"`, so `dataType`/`fractionBits`/`signed` become three more "migrated" scalar
keys read/written directly against `__base` exactly like `resetValue`/`size` already are — no
dedicated `Parameter` subclass needed at all for the live getitem/setitem API (a plain bare
`Parameter(name=key, value=value)`, the same one `__user_data` already uses, is enough; there is
no live-side validation left to give it, since `FieldData`'s own validator above is now the single
source of truth).

Five concrete, easy-to-miss touch points this wiring needs (spec-reviewer catch — the first draft
of this section named the mechanism but not these specifics, which would leave a fresh field's
`field["dataType"] = ...` broken, or a field loaded from YAML silently falling back to defaults):
1. **`Field.__init__` must pre-seed `__core_data["dataType"]`/`["fractionBits"]`/`["signed"]`**
   with bare `Parameter` objects at construction time, the same way `__init__` already seeds
   `"description"`/`"name"`/`"resetValue"`/`"summary"` (`_field.py:98-104`) before `"size"` is
   added right after (`_field.py:105`). `Field.__setitem__` (`_field.py:148-176`) branches on
   `if key in self.__core_data:` *first*, falling through to "assume user data" otherwise — so
   without this seeding, `field["dataType"] = "fixed"` on a freshly-constructed field (this
   design's own "API surface" example) would be treated as a user-defined parameter instead, and
   then immediately raise a raw `KeyError` (not even a `ConfigurationError`) from
   `__set_base_attribute` trying to read `self.__core_data["dataType"]`, which was never
   populated. This is the same reason every one of the five already-migrated keys needs its
   `__init_`-time entry; `dataType`/`fractionBits`/`signed` are three more that need it too.
2. **`_KEY_TO_BASE_ATTRIBUTE` (`_field.py:51-57`) must gain `"dataType": "data_type"`,
   `"fractionBits": "fraction_bits"`, `"signed": "signed"`.** This is the second, separate
   branch `__setitem__`/`__getitem__` check after touch point 1's `__core_data` membership test
   (`__setitem__`'s `if key in _KEY_TO_BASE_ATTRIBUTE: self.__set_base_attribute(...)`,
   `__getitem__`'s equivalent read branch) — it's what actually routes a key through
   `__base`/`FieldData` (and therefore through `_validate_data_type`) rather than leaving it as a
   bare, unvalidated `__core_data` `Parameter`. Miss this specifically (as opposed to touch point
   1) and `field["dataType"] = "float"` on an incorrectly-sized field would **not** raise at
   all — `__setitem__` would just update the pre-seeded bare `Parameter`'s `.value` and never
   reach `_commit_base`, so `_validate_data_type` would never run for the live Python API, and
   `field["dataType"]` would silently read back whatever was "set." Both touch points are
   required together; neither alone is sufficient.
3. **`__write_through_to_base`'s existing type dispatch (`_field.py:177-190`,
   `is_str = isinstance(value, str) and attr in _STR_BASE_ATTRIBUTES`;
   `is_int = isinstance(value, int) and attr in ("reset_value", "size")`) needs `"data_type"`
   added to `_STR_BASE_ATTRIBUTES`, `"fraction_bits"` added to the `is_int` attr tuple, and a new
   `is_bool = isinstance(value, bool) and attr == "signed"` branch** (a mechanical, three-line
   extension, not a new subsystem) — the first draft of this paragraph mentioned `signed`/
   `data_type` but not `fraction_bits`, which would otherwise silently never reach `__base` at
   all (a plain `int` mirrored exactly like `reset_value`/`size` already are).
4. **`_commit_base()` (`_field.py:208-233`)** — which already rebuilds `FieldData` from its
   current attribute values and lets pydantic re-run validation whenever `reset_value`/`size`
   change — gets `data_type`/`fraction_bits`/`signed` added to both its rebuild-from set and
   `__set_base_attribute`'s trigger list (`if attr in ("reset_value", "size"):
   self._commit_base()` becomes `if attr in ("reset_value", "size", "data_type", "fraction_bits",
   "signed"):`).
5. **`Field.from_data(model, parent_register=None)` (`_field.py:369-411`)** — today's sole
   construction-from-YAML path, which currently walks `name`/`resetValue`/`size`/`description`/
   `summary` one at a time, building each `__core_data` entry directly from the already-validated
   model (the same `field.__core_data["resetValue"] = ResetValueParameter(...)` shape referenced
   above). It has **no** handling of `dataType`/`fractionBits`/`signed` today and needs three more
   lines added alongside the existing ones, mirroring exactly how `resetValue`/`size` are wired.
   Miss this and a YAML field with `dataType: fixed` on disk silently loads as a fresh field's
   `uint` default instead of round-tripping — the integration test in the Test plan below exists
   specifically to catch this touch point being missed.

Together these five cover FR-2/FR-3/FR-4/FR-5: mutating *any* of `dataType`/`fractionBits`/
`signed`/`size` triggers a full `FieldData` rebuild, and `_validate_data_type` re-checks the whole
combination every time — the same "rebuild to re-trigger `model_validator(mode='after')`, avoiding
`validate_assignment`'s unwanted coercion side effects" technique `_commit_base`'s own docstring
already documents for `reset_value`/`size`, now covering three more fields for free.

**No per-field encode hook needed — this is a simplification the original draft couldn't have
anticipated, since RM6 hadn't landed yet.** Once `dataType`/`fractionBits`/`signed` live on
`__base`/`FieldData` (via the write-through above), `RegisterMap.to_yaml_data()`'s single
whole-tree `model_dump()` picks them up automatically on every save — there is no
`Field.to_yaml_data()` to extend any more. The one thing that whole-tree `model_dump()` does *not*
do on its own is omit these three keys when the field is at its default `uint`/`0`/`False` (FR-6's
byte-identical requirement) — `exclude_none=True` only omits a field whose actual value is `None`,
and these three fields are never `None`. This needs the exact same "default-collapse"
post-processing RM6 already established for `userDefined` (`_module.py`'s
`_encode_register_entry`, which strips an empty `{}` after `model_dump()` because `exclude_none`
can't see it either) — extended with one more check: `if field_dict.get("dataType") == "uint" and
field_dict.get("fractionBits") == 0 and not field_dict.get("signed"): del
field_dict["dataType"]; field_dict.pop("fractionBits", None); field_dict.pop("signed", None)` (or
equivalent), in the same function, for the same structural reason.

No `Observable`/`AddressChangeObserver`/`SizeChangeObserver` relationships are added — a data type
doesn't affect any element's address or size, only how its existing raw bits are interpreted.

## Per-kind size rules

| Kind | Size requirement | `fractionBits`/`signed` |
|---|---|---|
| `uint` (default) | none | must be left at defaults (`0`/`False`) |
| `int` | none | must be left at defaults |
| `fixed` | none directly — `fractionBits + (1 if signed else 0) <= size` | `fractionBits` required (≥0); `signed` optional (default `False`) |
| `float` | exactly 16, 32, or 64 | must be left at defaults |
| `bool` | exactly 1 | must be left at defaults |
| `bcd` | a positive multiple of 4 (whole nibbles/decimal digits) | must be left at defaults |
| `char` | exactly 8 | must be left at defaults |
| `str` | a positive multiple of 8 (whole bytes/characters) | must be left at defaults |

`float`'s size selects an IEEE-754 binary encoding directly and exclusively: 16 → binary16, 32 →
binary32, 64 → binary64. No other floating-point encoding is recognized at any size — not
IEEE-754 decimal float, not posit/unum, and not `bfloat16` (a distinct, non-IEEE-754 1-8-7 format
that is `float`'s binary16 neighbor at size 16 but not the same encoding; see Alternatives
considered for why it's out of scope here rather than folded into `float`-at-size-16).

`bcd`/`char`/`str` deliberately do **not** validate `resetValue` against the interpretation they
declare (e.g. a `bcd` field's `resetValue` isn't checked for illegal per-nibble values ≥10, and a
`char`/`str` field's bytes aren't checked as printable ASCII) — consistent with the existing
Non-goal 4 (a data type changes *interpretation*, not what's *stored*, and `resetValue` stays a
plain raw-bits integer). This is the same permissiveness `float`/`fixed` already have today: a
`float` field's raw `resetValue` bits are never checked as "a valid, non-NaN IEEE-754 pattern"
either.

## Constraint interactions

None — a data type constrains nothing an existing `ConstraintTable` cares about (address, size).
It's validated inline against the field's current size, not through the constraint mechanism.

## API surface

### Python

```python
field["dataType"] = "fixed"
field["fractionBits"] = 4
field["signed"] = True

field["dataType"]  # -> 'fixed'
field["fractionBits"]  # -> 4

rtc_seconds["dataType"] = "bcd"  # e.g. an RTC register's seconds field
enable_bit["dataType"] = "bool"  # a single-bit enable/status flag
revision_byte["dataType"] = "char"  # a one-byte ASCII revision letter
device_tag["dataType"] = "str"  # a 32-bit field packing 4 ASCII characters
```

Setting `fractionBits`/`signed` without a matching `dataType = 'fixed'` (FR-4), or in an order
that's transiently inconsistent (e.g. setting `fractionBits` before `dataType`), needs a concrete
resolution: this design requires `dataType` be set to `'fixed'` *before* `fractionBits`/`signed`
are set (validation on those two keys checks the *current* `dataType` already stored on the
field) — a documented ordering requirement, not a general dependency solver. **Symmetrically
(spec-reviewer catch against the original draft, which only stated this direction and left the
reverse one silently auto-resetting, in tension with FR-4's own "raise, don't silently ignore"
rule): setting `dataType` away from `'fixed'` while non-default `fractionBits`/`signed` values are
still on the field also raises** — the caller must explicitly reset `fractionBits`/`signed` to
their defaults first, the same as it must explicitly set `dataType = 'fixed'` before setting them
in the first place. One rule, both directions: `fractionBits`/`signed` must always match the
current `dataType`, and every mismatch raises rather than one direction raising and the other
silently coercing state the caller didn't ask to change.

### YAML

New optional flat keys on `field:`, alongside existing `resetValue`/`size` (constitution.md §6 —
additive only):

```yaml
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
---
field:
  name: revision
  size: 8
  resetValue: 0x41
  dataType: char
```

Per the Open question in `requirements.md`: `to_yaml_data` omits `dataType`/`fractionBits`/
`signed` entirely when the field is at its default `uint`/`0`/`False` values, so a register map
untouched by this feature re-saves byte-identical to its pre-feature output — see "Domain model
changes" above for where this default-collapse actually happens now (`_encode_register_entry`,
not a per-field `to_yaml_data`).

## Alternatives considered

**A dedicated `DataTypeParameter` live class doing its own cross-field validation, mirroring
`ResetValueParameter`'s shape** (this design's own first draft, caught by `spec-reviewer`).
Rejected: `ResetValueParameter` carries its own `__number_bits`/`max_value` copy only because it
and `size` live on two different objects (a `Field`-level cross-*object* coupling problem) — that
was already technical debt from before `Field` fully wrapped `FieldData`, not a pattern to extend
on purpose for a brand-new attribute. `data_type`/`fraction_bits`/`signed`/`size` are all sibling
fields on the *same* `FieldData` model, and `FieldData` already has a working precedent for
same-model cross-field validation (`_validate_reset_value_and_size`). Doing the validation there
instead (see "Domain model changes" above) is both simpler (one validator, no parallel live-object
bookkeeping) and stronger (catches an invalid combination at `FieldData` construction time even
when `Field` isn't involved at all, e.g. `FieldData(data_type=FLOAT, size=10)` constructed
directly) — the same defense-in-depth constitution §4 already expects of pydantic models.

**A nested `DataType` pydantic sub-model on `FieldData`, grouping `kind`/`fraction_bits`/`signed`
into one object** (the original draft's own approach, unchanged by `design_new.md`'s partial
rename). Rejected: since RM6/RM7, `RegisterMap.to_yaml_data()`'s single whole-tree `model_dump()`
is the only encode path, so a pydantic field's shape *is* the on-disk shape — a nested sub-model
would emit `dataType: {kind: ..., fractionBits: ..., signed: ...}`, not the three flat top-level
keys this spec's own `requirements.md` YAML example already committed to (and which match the
codebase's established "one concern per key" convention — `resetValue`/`size` are separate keys,
never packed together). See "Domain model changes" above for the three-flat-fields alternative
actually chosen.

**Finishing the `Field` → `io_model.FieldData` wrap** was the original draft's other alternative,
explicitly rejected at the time as "a substantial, independent migration... isn't something a
single new attribute should carry as a side effect." That wrap is no longer future work to avoid
triggering — `specs/system/004-io-model-migration/` landed it in full (RM0 through RM7) since this
draft was first written. This design's "Domain model changes" section builds directly on the
now-completed wrap (`Field.from_data`, `__base`/`FieldData`, whole-tree `model_dump()`) rather than
re-litigating whether to do it.

**`enum` (a closed, named set of values over the raw bits — SVD's `enumeratedValues` equivalent)**
was considered as one of the "other data types relevant to a microprocessor/microcontroller
register map" this design was asked to cover. Deliberately **not** added here: `requirements.md`
Non-goal 1 already excludes it explicitly ("a future feature can add enum typing on top of this
one without conflicting with it"), and unlike every kind this design does add, enum needs
genuinely different data — a name→value mapping, not just a `kind` tag plus two small scalars — so
it doesn't fit `DataTypeKind`'s "one more enum member" extension shape without its own design pass
(how the mapping is declared, validated for uniqueness, round-tripped through YAML, and exposed to
Python callers). `DataTypeKind` gaining an `ENUM` member later is not blocked by anything in this
design; the mapping data itself would need to live somewhere else on `FieldData` (e.g. a separate
`enum_values: dict[str, int]`-shaped field), a decision for that future spec.

**`bfloat16`** (Google Brain float, a truncated-mantissa IEEE-754-adjacent 1-8-7 format used on
ML/DSP accelerator silicon) was considered as one of the "other data types relevant to a
microprocessor/microcontroller register map" this design was asked to cover, and an earlier draft
of this design added it as a permanently-`NotImplementedError`-rejecting reserved stub member of
`DataTypeKind`. Rejected here, not just deferred as a stub: `requirements.md` never asked for it
(Goal 1/FR-1 name exactly the 8 kinds this design implements), and unlike every kind this design
does add, giving it real behavior needs its own `resetValue`-handling and export-mapping decisions
(see the now-superseded stub's own Open questions, which listed exactly these as unresolved) — the
same reasoning `enum` is excluded by, just below. Tracked as its own follow-on feature,
[[018-register-field-bfloat16-type]], rather than living half-built in this spec as a stub kind
nothing can actually use.

**An `address`/`pointer` kind** (a field whose raw bits are a memory address) was considered and
rejected: unlike every kind in the table above, it implies no different bit-level encoding or
validation than `uint` already provides — an address is just an unsigned integer with a
documentation-only distinction. Adding a kind that changes no behaviour at all would be pure label
noise; a `description`/`summary` string already covers "this uint happens to be an address" today.

**A single `dataType` YAML value encoding everything** (e.g. `fixed:s:4` as one string, parsed
apart) instead of separate keys (`dataType`, `fractionBits`, `signed`) was considered for
compactness. Rejected: existing legacy YAML keys are always one concern per key (`resetValue`,
`size` are separate keys, not packed together) — a packed mini-syntax would be the only field in
the format doing so, and gains nothing over self-describing keys.

## Export impact

None in v1 (Non-goal 3). `export/c/elements/field.py:Field.type` is unchanged — it keeps inferring
the smallest unsigned `uintN_t` from bit size alone (constitution.md §9: the exporter reads live
Python properties like `field['dataType']`, never YAML directly, so this feature's on-disk-shape
correction above doesn't touch it either way). A future spec can extend it to branch on
`self._element['dataType']`: `float`/`double` for `float`, a signed `intN_t` for `int`, a
fixed-point representation for `fixed` (plain `intN_t` with a documented scale, or a small
generated macro/struct), `bool` for `bool`, `char`/`int8_t` for `char`, a `char[N]` array for
`str`, and — lacking a native C type — a plain `uintN_t` with a documented BCD convention (or a
generated pack/unpack macro pair) for `bcd`. None of this is required by this design; it only
needs to not be precluded by it, and nothing above precludes it.

## Test plan

Unit tests, plus one integration test for the default-omission behaviour (constitution.md §8 —
that specific behaviour now lives at the whole-map encode layer, not a per-field method, so it
needs a whole-map fixture to exercise for real):

- `tests/ci/unit/core/io_model/test_field.py`: `DataTypeKind` member values; `FieldData`'s three
  new fields default to `uint`/`0`/`False`; `fraction_bits` negative rejected at the pydantic
  level (`ge=0`); `_serialize_data_type` emits a plain string in both dump modes.
- `tests/ci/unit/core/elements/field/test_field.py`:
  - Default field has `dataType == 'uint'`, unaffected `resetValue` behaviour (regression guard
    for Non-goal 2/FR-6).
  - `float` accepted at size 16/32/64, rejected at every other size (FR-3).
  - `bool` accepted at size 1, rejected at every other size.
  - `char` accepted at size 8, rejected at every other size.
  - `bcd` accepted at sizes 4/8/12/..., rejected at non-multiples of 4 (including 0).
  - `str` accepted at sizes 8/16/24/..., rejected at non-multiples of 8 (including 0).
  - `fixed` accepted with valid `fractionBits`(+`signed`) combinations, rejected when
    `fractionBits + (1 if signed else 0) > size` (FR-2).
  - Setting `fractionBits`/`signed` while `dataType` is anything other than `fixed` raises (FR-4).
  - Setting `dataType` away from `fixed` while `fractionBits`/`signed` are still non-default
    raises (symmetric with FR-4's existing "wrong kind, non-default values" rule).
  - Changing a field's `size` after a valid kind was set: still valid when the new size
    accommodates it, raises when it no longer does, for every size-constrained kind above (FR-5).
- `tests/ci/unit/core/elements/field/test_field_data.py`: `Field.from_data` wires
  `dataType`/`fractionBits`/`signed` from a validated `FieldData` the same way it already does for
  `resetValue`/`size`.
- `tests/ci/integration/test_yaml_io.py`: a whole-map save with every field left at the default
  `dataType` re-saves byte-identical to the same map's pre-feature output (no new keys appear); a
  whole-map save with one field of each kind round-trips through `RegisterMap.from_yaml_data`/
  `to_yaml_data` with every kind and its parameters intact.

## Open questions / risks

- The exact ordering requirement in API surface ("`dataType` must be set to `'fixed'` before
  `fractionBits`/`signed`") is a real usability wrinkle — worth confirming during `tasks.md`
  whether `Field` should instead accept all three in a single call (e.g.
  `field.set_data_type('fixed', fraction_bits=4, signed=True)`) alongside the existing
  `__setitem__` keys, to avoid the ordering trap for Python API users while keeping the YAML shape
  unchanged.
- `char`/`str` byte order: a `str` field spanning multiple bytes needs a documented convention for
  which byte is the first character — most-significant or least-significant. This codebase has no
  existing precedent to follow (every other kind is a single scalar interpretation of the whole
  integer, with no internal byte ordering to decide). Needs a decision in `tasks.md`, likely
  most-significant-byte-first (matching how the raw integer is written in YAML/hex today) unless a
  concrete consumer need argues otherwise.
- Whether a `bcd`/`char`-typed field's `resetValue` should be validated against its declared
  interpretation (rejecting a `bcd` nibble ≥ 10, or a `char` byte outside printable ASCII) is left
  open per the "no `resetValue` validation" position above — flagged here in case that position
  turns out to be more surprising in practice than `float`/`fixed`'s existing precedent suggests.
- `bcd` as specified here covers only the standard case: uniform 4-bit digits, no sign, size a
  positive multiple of 4. Real silicon sometimes packs decimal digits more idiosyncratically —
  e.g. a sign bit plus per-position digit widths that aren't uniform (a 3-bit digit alongside a
  4-bit digit in the same field, where the narrower digit's legal range is application-specific
  and under 8) — and a future exporter decoding such a field into host-usable C code would need
  that layout described explicitly (something like a per-digit width list plus a sign-bit count,
  not just a single size-derived digit count). Out of scope for this spec: noted here as a known
  future design/implementation need, not built now.
- Posit (type III unum) floating-point is not included as a `dataType` kind — no evidence of real
  hardware need in this project today (see Alternatives considered). Noted here only as a known
  future possibility if a concrete target ever needs it: would need its own `dataType` kind
  (variable-length regime/exponent/fraction layout, no NaN, single rounding mode — not expressible
  as an IEEE-754 binary width like `float`), not folded into `float`.
- `bfloat16` is deliberately out of scope for this spec (see Alternatives considered) and tracked
  as [[018-register-field-bfloat16-type]]. Whoever picks that spec up needs at least: (1) a size
  rule fixed at exactly 16 (unlike `float`'s three widths — bfloat16 has one fixed 1-8-7 layout,
  no 32/64-bit variant); (2) a `resetValue` stance — most likely the same permissive non-validation
  `float`/`fixed` already have here (Non-goal 4), not checked as a legal non-NaN pattern; (3) an
  export mapping decision — there's no portable C keyword for it across target toolchains (Clang
  and some ARM/RISC-V targets expose `__bf16` as a storage-only type, similar to `__fp16` for
  binary16; GCC support varies by target/version; many embedded toolchains have none at all), so it
  likely needs a documented per-target keyword choice or a software pack/unpack helper — the same
  target-toolchain-conformance risk already flagged below for `float`, just with a narrower
  toolchain support surface.
- A future exporter mapping `dataType: float` to C keywords (see Export impact) would assume the
  *target* microprocessor's toolchain has `float`/`double` as IEEE-754 binary32/binary64
  (ISO/IEC 60559 / `__STDC_IEC_559__` conformant) — true for nearly all modern GCC/Clang cross
  targets but not guaranteed by the C standard itself, and known to be false on some legacy/small
  embedded toolchains (e.g. `double` aliased to 32 bits). The 16-bit case has no portable C
  keyword at all (`_Float16` vs `__fp16` differ by compiler and target). This is a *target*-side
  risk only — the *host* machine running `export-map` never interprets these bits as a float
  value at all (`resetValue` stays a raw integer per Non-goal 4), so it carries no equivalent
  risk. Whoever writes that export-impact spec needs to document the conformance assumption
  explicitly and decide the 16-bit keyword per-target rather than assuming one mapping fits all.
