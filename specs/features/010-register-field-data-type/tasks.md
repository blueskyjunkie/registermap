# Tasks: Register/Field Numeric Type

Implements: `design.md` in this directory

- [ ] 1. Add `NumericTypeKind` (str enum: `uint`/`int`/`fixed`/`float`) and `NumericType`
      (pydantic model: `kind`, `fraction_bits`, `signed`) to `core/io_model/field.py`; add
      `FieldData.numeric_type: NumericType = NumericType()`. Unit tests in
      `tests/ci/unit/core/io_model/test_field.py`: default values, valid/invalid `kind`,
      negative `fraction_bits` rejected. This model validates only its own shape (design.md —
      it has no notion of the owning field's size), so no size-aware checks belong here.
- [ ] 2. Add `NumericTypeParameter` to `core/elements/field/_parameters.py`, mirroring
      `ResetValueParameter`'s existing `size`-coupled shape: constructor takes `value`/`size`,
      a `size` property/setter that re-validates on every change (FR-5), and `validate()`
      checking `kind` is one of the four known values and, for `float`, that `size` is in
      `{16, 32, 64}` (FR-3). Unit tests for the parameter in isolation.
- [ ] 3. Add `FractionBitsParameter` (non-negative int, no size-awareness on its own) and reuse
      the existing `BooleanParameter` (`_parameters.py:31`) for `signed`. Add a small
      `Field.__validate_numeric_type` helper (or equivalent) implementing FR-2's cross-field rule
      (`fraction_bits + (1 if signed else 0) <= size` when `kind == 'fixed'`) and FR-4's rule
      (non-default `fraction_bits`/`signed` requires `kind == 'fixed'`, else raise). Unit tests
      for both rules independently of `Field` itself where practical.
- [ ] 4. Wire `numericType`/`fractionBits`/`signed` into `Field.__core_data`
      (`core/elements/field/_field.py`), `__getitem__`/`__setitem__`. Setting `numericType`
      away from `'fixed'` resets `fractionBits`/`signed` to their defaults (design.md's API
      surface note) rather than leaving stale values in place. Unit tests: get/set each key,
      the reset-on-kind-change behavior.
- [ ] 5. Wire the existing `record_size` closure in `__decode_field` (and the general `size`
      mutation path via `Field.__setitem__`) to also re-validate the numeric type against the
      new size (FR-5), following the same pattern `SizeParameter`/`ResetValueParameter` already
      use for their own coupling. Unit tests: a valid `fixed`/`float` numeric type becomes
      invalid after a size change and raises; a still-valid one after a size change is
      unaffected.
- [ ] 6. Wire YAML round trip: `__decode_field`'s `get_parameters` reads `numericType`/
      `fractionBits`/`signed` (all optional, defaulting to `uint`/`0`/`False` when absent —
      FR-6); `__encode_core_parameters` writes them only when non-default, so a field untouched
      by this feature re-saves identically to today's output (requirements.md's Open question,
      resolved as "omit the default case"). Unit tests: round trip for each `kind`, and a
      default field's `to_yaml_data` output contains no new keys.
- [ ] 7. Full set of validation/regression unit tests called out in `design.md`'s Test plan,
      to the extent not already covered by tasks 1–6: default field's `resetValue` behavior is
      completely unaffected (Non-goal 2 regression guard), `float` accepted at 16/32/64 and
      rejected elsewhere, `fixed` accepted/rejected at the fraction-plus-sign-bit boundary,
      incompatible key combinations rejected (FR-4).
- [ ] 8. Update `docs/getting-started-using-python.rst` and/or
      `docs/getting-started-using-yaml.rst` with a short section introducing `numericType` (only
      if these docs already document `resetValue`/`size` in a way a new field-level attribute
      naturally extends — confirm placement during implementation rather than assuming a new
      page is needed).
- [ ] 9. Full local gate: `ruff format`/`ruff check`/`mypy` on all changed files,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit` (90% floor maintained,
      `pyproject.toml`). No integration tests required — this feature doesn't touch whole-map
      load/save, the exporter, or cross-element constraint behavior beyond what unit tests
      already cover directly on `Field`.
