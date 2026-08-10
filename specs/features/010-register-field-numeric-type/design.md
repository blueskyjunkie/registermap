# Design: Register/Field Numeric Type

Status: Draft
Implements: `requirements.md` in this directory

## Summary

Add an optional numeric-type attribute to `Field`: `uint` (default, today's implicit behaviour),
`int` (signed two's-complement), `fixed` (Qm.n, optionally signed, via a `fractionBits` +
`signed` pair), or `float` (IEEE-754 binary16/32/64). It's implemented the same way
`resetValue`/`size` already are — a new `Parameter` subclass in
`core/elements/field/_parameters.py`, wired into `Field`'s `__core_data` dict and its
`from_yaml_data`/`to_yaml_data` — because `Field` doesn't currently wrap `core/io_model/field.py`'s
`FieldData` at all (unlike `MemoryConfiguration`, which genuinely does wrap its `io_model`
counterpart). A parallel `NumericType` pydantic model is still added to `io_model/field.py` per
constitution.md §4 for new persistent data, but it starts out unconnected to the legacy `Field`
class's own YAML round trip — the same situation `reset_value` is already in today. No exporter
changes in v1 (Non-goal 3).

## Affected components

| Component | Change |
|---|---|
| `registermap/core/elements/field/_parameters.py` | New `NumericTypeParameter` (validates `kind`/`fractionBits`/`signed` against the field's current size, mirroring `ResetValueParameter`'s size-coupling) |
| `registermap/core/elements/field/_field.py` | `__core_data` gains `numericType`/`fractionBits`/`signed` entries; `__decode_field`/`__encode_core_parameters` read/write them; the existing `record_size` closure also re-validates the numeric type, mirroring how it already touches `ResetValueParameter.size` |
| `registermap/core/io_model/field.py` | New `NumericTypeKind` enum + `NumericType` pydantic model; `FieldData` gains `numeric_type: NumericType = NumericType()` |
| `tests/ci/unit/core/elements/field/test_field.py` | New tests for numeric type set/validate/round-trip, extending the existing `resetValue`-adjacent test coverage in that file |
| `tests/ci/unit/core/io_model/test_field.py` | New tests for the `NumericType`/`FieldData.numeric_type` pydantic model in isolation |

## Domain model changes

`core/io_model/field.py` gains:

```python
class NumericTypeKind(str, enum.Enum):
    UINT = "uint"
    INT = "int"
    FIXED = "fixed"
    FLOAT = "float"


class NumericType(pydantic.BaseModel):
    kind: NumericTypeKind = NumericTypeKind.UINT
    fraction_bits: int = 0
    signed: bool = False
```

This model validates only its *own* internal shape (`kind` is a real enum member, `fraction_bits`
is non-negative) — it has no notion of the owning field's bit size, so it cannot by itself check
FR-2/FR-3/FR-4's cross-field rules (fraction bits fitting in the field, float needing an exact
width). Those checks need the field's `size`, which only `core/elements/field/_field.py`'s
live object has at validation time — the same reason `ResetValueParameter` already carries its own
`__number_bits`/`maxValue` rather than pushing that check into a bare-integer pydantic field.
`FieldData.numeric_type` therefore stays a plain, size-agnostic pydantic value; the size-aware
validation lives entirely in the legacy `NumericTypeParameter`, described next.

`core/elements/field/_parameters.py` gains (snake_case/typed, matching `013`'s modernization of
this file — the original sketch here predated that migration and used the old camelCase style):

```python
_T = typing.TypeVar("_T", bound="NumericTypeParameter")


class NumericTypeParameter(Parameter):
    __parameter_name = "numericType"
    __valid_kinds = {"uint", "int", "fixed", "float"}
    __float_widths = {16, 32, 64}

    def __init__(self: _T, value: str = "uint", size: int = 0) -> None:
        self.__number_bits = size
        super().__init__(name=self.__parameter_name, value=value)

    @property
    def size(self: _T) -> int:
        return self.__number_bits

    @size.setter
    def size(self: _T, value: int) -> None:
        self.__number_bits = value
        self.validate(self.value)  # re-validate FR-5 whenever size changes

    def validate(self: _T, value: typing.Any) -> None:
        if value not in self.__valid_kinds:
            raise ConfigurationError(f"Unknown numeric type, {value}")
        if value == "float" and self.__number_bits not in self.__float_widths:
            raise ConfigurationError(
                f"float numeric type requires size in {self.__float_widths}, "
                f"got {self.__number_bits}"
            )
```

`fractionBits`/`signed` are two further small `Parameter`s (`FractionBitsParameter`,
`BooleanParameter` — the latter already exists, `_parameters.py:31`) that `Field` cross-validates
together in a small helper (e.g. `Field.__validate_numeric_type`) called from both the
`numericType` setter path and the existing `record_size` closure in `__decode_field`, and from
`Field.__setitem__` whenever `numericType`, `fractionBits`, `signed`, or `size` changes —
implementing FR-2/FR-4/FR-5 in one place rather than scattering the "fraction_bits + signed-bit
<= size" and "extra keys require the matching kind" checks across multiple setters. Exact
method/call-site shape is an implementation detail for `tasks.md`; the requirement is that all
four keys are re-validated together on every mutation of any one of them, not just at initial
assignment.

This mirrors `SizeParameter`/`ResetValueParameter`'s existing coupling
(`_parameters.py:205` — `SizeParameter.value`'s setter already reaches
into `ResetValueParameter.size`); `record_size` in `_field.py`'s `__decode_field` (`:241`) is the
natural spot to extend, since it already re-points `ResetValueParameter` at the new size on every
YAML load.

No `Observable`/`AddressChangeObserver`/`SizeChangeObserver` relationships are added — a numeric
type doesn't affect any element's address or size, only how its existing raw bits are interpreted.

## Constraint interactions

None — a numeric type constrains nothing an existing `ConstraintTable` cares about (address,
size). It's validated inline against the field's current size, not through the constraint
mechanism.

## API surface

### Python

```python
field["numericType"] = "fixed"
field["fractionBits"] = 4
field["signed"] = True

field["numericType"]  # -> 'fixed'
field["fractionBits"]  # -> 4
```

Setting `fractionBits`/`signed` without a matching `numericType = 'fixed'` (FR-4), or in an order
that's transiently inconsistent (e.g. setting `fractionBits` before `numericType`), needs a
concrete resolution: this design requires `numericType` be set to `'fixed'` *before*
`fractionBits`/`signed` are set (validation on those two keys checks the *current* `numericType`
already stored on the field) — a documented ordering requirement, not a general dependency solver.
Setting `numericType` away from `'fixed'` while non-default `fractionBits`/`signed` values are
still on the field resets them to their defaults (`0`/`False`) rather than leaving stale, now
irrelevant values in place.

### YAML

New optional flat keys on `field:`, alongside existing `resetValue`/`size` (constitution.md §6 —
additive only):

```yaml
field:
  name: offset
  size: 12
  resetValue: 0x000
  numericType: fixed
  fractionBits: 4
  signed: true
```

Per the Open question in `requirements.md`: `to_yaml_data` omits `numericType`/`fractionBits`/
`signed` entirely when the field is at its default `uint`/`0`/`False` values, so a register map
untouched by this feature re-saves byte-identical to its pre-feature output — following the same
pattern `__encode_core_parameters` already uses for `description`/`summary` (`_field.py:351-358`,
only appended when non-empty).

## Alternatives considered

**Finishing the `Field` → `io_model.FieldData` wrap now** (so `numeric_type` has one live
implementation instead of two unconnected ones) was considered, since it would avoid the
duplication called out in `requirements.md`'s Constitution compliance section. Rejected for this
spec: that wrap is a substantial, independent migration (`Field`'s entire `Parameter`-dict
machinery — `bitMap`, `size_change_notifier`, YAML encode/decode — would need to move onto a
pydantic-backed model, the same scale of change `core/memory/_configuration.py` represents for
`MemoryConfiguration`) and isn't something a single new attribute should carry as a side effect.
Following the existing `reset_value` precedent (two independent representations) keeps this
feature's blast radius to "one new field concept," with the full wrap tracked as separate future
work that would collapse `numeric_type` (and `reset_value`) into one implementation at once.

**A single `numericType` YAML value encoding everything** (e.g. `fixed:s:4` as one string, parsed
apart) instead of three separate keys (`numericType`, `fractionBits`, `signed`) was considered for
compactness. Rejected: existing legacy YAML keys are always one concern per key
(`resetValue`, `size` are separate keys, not packed together) — a packed mini-syntax would be the
only field in the format doing so, and gains nothing over three self-describing keys.

## Export impact

None in v1 (Non-goal 3). `export/c/elements/field.py:Field.type` is unchanged — it keeps inferring
the smallest unsigned `uintN_t` from bit size alone. A future spec can extend it to branch on
`self._element['numericType']` (emitting `float`/`double` for `float`, a signed `intN_t` for
`int`, and some fixed-point representation — plain `intN_t` with a documented scale, or a small
generated macro/struct — for `fixed`) without this design needing to anticipate that shape.

## Test plan

Unit tests only (no whole-map/exporter/constraint interaction, so no integration tests needed
per constitution.md §8's criteria):

- `tests/ci/unit/core/io_model/test_field.py`: `NumericType`/`NumericTypeKind` default values,
  valid/invalid `kind`, `fraction_bits` negative rejected.
- `tests/ci/unit/core/elements/field/test_field.py`:
  - Default field has `numericType == 'uint'`, unaffected `resetValue` behaviour (regression
    guard for Non-goal 2/FR-6).
  - `float` accepted at size 16/32/64, rejected at every other size (FR-3).
  - `fixed` accepted with valid `fractionBits`(+`signed`) combinations, rejected when
    `fractionBits + (1 if signed else 0) > size` (FR-2).
  - Setting `fractionBits`/`signed` while `numericType` is `uint`/`int`/`float` raises (FR-4).
  - Setting `numericType` away from `fixed` resets `fractionBits`/`signed` to defaults.
  - Changing a field's `size` after a valid `fixed`/`float` numeric type was set: still valid
    when the new size accommodates it, raises when it no longer does (FR-5).
  - YAML round trip: a field with each numeric type kind saves and reloads identically; a field
    with no `numericType` key saves without the new keys present at all (FR-6, Open question
    resolution above).

## Open questions / risks

- The exact ordering requirement in API surface ("`numericType` must be set to `'fixed'` before
  `fractionBits`/`signed`") is a real usability wrinkle — worth confirming during `tasks.md`
  whether `Field` should instead accept all three in a single call (e.g.
  `field.setNumericType('fixed', fractionBits=4, signed=True)`) alongside the existing
  `__setitem__` keys, to avoid the ordering trap for Python API users while keeping the YAML shape
  unchanged.
- `FractionBitsParameter`'s exact validation (bare non-negative int vs. also checking it doesn't
  itself exceed the field's size before `signed` is even known) is left to implementation.
