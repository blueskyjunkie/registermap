# Tasks: Register/Field Data Type

Implements: `design.md` in this directory

Break the design into small, independently testable steps, roughly in implementation order.
Each task should be small enough to review on its own. Check items off as they're completed;
leave the checklist in the spec as the historical record of how the feature was actually
built (update it if the plan changes mid-implementation rather than deleting history).

Two of `design.md`'s own Open questions are resolved here rather than left to implementation
time:
- The `dataType`-before-`fractionBits`/`signed` ordering requirement stays a plain
  `__setitem__`-key ordering rule for v1 — no new `Field.set_data_type(...)` convenience method.
  Nothing in `requirements.md` asks for it, and it's easy to add later without a YAML-shape or
  behavior change if it turns out to matter in practice.
- `char`/`str` byte order (which byte is the first character) is **not** this feature's concern
  at all: this spec only adds the `dataType` tag and validates it against the field's size — it
  does not implement any raw-int-to-Python-value conversion for any kind, `char`/`str` included
  (that's [[011-register-value-assignment-block-write]]'s job, per Goal 4). Left for whoever
  implements that conversion; no task below needs it.

- [ ] 1. Add `DataTypeKind` (str enum: `uint`/`int`/`fixed`/`float`/`bool`/`bcd`/`char`/`str`) to
      `core/io_model/_field.py`. Add three flat fields to `FieldData`: `data_type: DataTypeKind`
      (default `UINT`, alias `dataType`), `fraction_bits: int` (default `0`, alias
      `fractionBits`, `ge=0`), `signed: bool` (default `False`, alias `signed`) — not one nested
      sub-model (design.md's "Alternatives considered": a nested model would serialize as a
      nested YAML mapping under the current whole-tree `model_dump()` encode path, not the flat
      keys this feature needs). Add a `@pydantic.field_serializer("data_type")` forcing plain
      `str` output, matching `RegisterData.mode`'s existing precedent. Unit tests in
      `tests/ci/unit/core/io_model/test_field.py`: the three fields' defaults, `fraction_bits`
      negative rejected by the plain `ge=0` constraint, `_serialize_data_type` output in both
      dump modes.
- [ ] 2. Add a `_validate_data_type` cross-field `model_validator(mode="after")` to `FieldData`
      (`core/io_model/_field.py`), alongside the existing `_validate_reset_value_and_size` —
      design.md's "Domain model changes"/"Alternatives considered" explain why this lives on
      `FieldData` itself rather than a dedicated live `Parameter` class (`FieldData` already has
      a working same-model cross-field validator to extend, unlike `ResetValueParameter`, which
      needed its own bit-size copy only because it and `size` live on different objects).
      Enforce, in one validator:
      - `fraction_bits`/`signed` must be at their defaults (`0`/`False`) unless
        `data_type == FIXED` (FR-4, both directions — raising whether the mismatch comes from
        setting `fraction_bits`/`signed` first or from changing `data_type` away from `fixed`
        second; see design.md's "API surface" section for why this must be symmetric).
      - Per-kind size rule (FR-3), from design.md's table: `float` requires `size` in
        `{16, 32, 64}`; `bool` requires `size == 1`; `char` requires `size == 8`; `bcd`/`str`
        require `size` a positive multiple of, respectively, `4`/`8`; `uint`/`int`/`fixed`
        impose no width requirement of their own here.
      - `fixed`'s own bound (FR-2): `fraction_bits + (1 if signed else 0) <= size`.
      Unit tests in `tests/ci/unit/core/io_model/test_field.py`: one accept/reject pair per rule
      above, constructing `FieldData` directly (not through `Field`) to confirm the validation
      is real pydantic-level defense-in-depth, not something only `Field` enforces.
- [ ] 3. Wire `dataType`/`fractionBits`/`signed` into `Field`'s write-through machinery
      (`core/elements/field/_field.py`). No dedicated `Parameter` subclass needed for
      `__core_data` — a plain `Parameter(name=key, value=value)` per key (the same shape
      `__user_data` already uses) is enough, since there is no live-side validation left to give
      it (that's task 2's job, on `FieldData` itself). Four touch points, all required (two of
      them caught by `spec-reviewer` against this task's own first draft, which named the
      mechanism but missed these specifics — without them, `field["dataType"] = ...` on a fresh
      field raises a raw `KeyError` instead of working):
      1. **`Field.__init__` must pre-seed `__core_data["dataType"]`/`["fractionBits"]`/
         `["signed"]`** with bare `Parameter` objects, the same way `__init__` already seeds
         `"description"`/`"name"`/`"resetValue"`/`"summary"` (`_field.py:98-104`) before
         `"size"` is added right after (`_field.py:105`). `Field.__setitem__`
         (`_field.py:148-176`) checks `if key in self.__core_data:` *first*, falling through to
         "assume user data" otherwise — skip this and the three new keys silently become
         user-defined parameters instead of reaching `__base` at all.
      2. Add the three keys to `_KEY_TO_BASE_ATTRIBUTE` (`dataType`→`data_type`,
         `fractionBits`→`fraction_bits`, `signed`→`signed`).
      3. Extend `__write_through_to_base`'s type dispatch (`_field.py:177-190`): add
         `"data_type"` to `_STR_BASE_ATTRIBUTES`, add `"fraction_bits"` to the `is_int` attr
         tuple (currently `("reset_value", "size")`), and add a new `is_bool = isinstance(value,
         bool) and attr == "signed"` branch. Missing `"fraction_bits"` specifically would leave
         it silently un-mirrored (a plain `int`, otherwise identical to `reset_value`/`size`'s
         own handling) — easy to miss since it looks like it should just ride along with the
         `is_int` case, but the attr-name tuple is checked explicitly, not by type alone.
      4. Extend `_commit_base`'s rebuild-from-current-`__base`-values set and
         `__set_base_attribute`'s trigger list (`if attr in ("reset_value", "size"):
         self._commit_base()`) to include `data_type`/`fraction_bits`/`signed`, so mutating any
         of the four keys (`size` included) re-runs `FieldData`'s validator over the whole
         current combination.
      Unit tests in `tests/ci/unit/core/elements/field/test_field.py`: get/set each of the three
      keys through `Field`'s `__getitem__`/`__setitem__` **starting from a freshly-constructed
      `Field()`, not one built via `from_data`** (this is exactly the case touch point 1 above
      fixes — a test only exercising `from_data`-constructed fields would pass even with that
      touch point missing); each `ConfigurationError` case from task 2's rules is reachable and
      raises through `Field`, not just through direct `FieldData` construction.
- [ ] 4. Wire `Field.from_data(model, parent_register=None)` (`_field.py:370`) to construct the
      three new `__core_data` entries from the already-validated `model.data_type`/
      `.fraction_bits`/`.signed`, the same shape it already uses for `resetValue`/`size`. Unit
      tests in `tests/ci/unit/core/elements/field/test_field_data.py`, extending the existing
      `TestFieldFromData`-style coverage: `from_data` wires all three from a validated `FieldData`
      for at least one non-default kind (e.g. `fixed` with non-zero `fraction_bits`/`signed`).
- [ ] 5. Re-validate on size change (FR-5): confirm task 3's `_commit_base` extension already
      covers this (changing `size` via `Field.__setitem__` triggers the same commit-and-revalidate
      path as changing `dataType`/`fractionBits`/`signed` directly) — no separate wiring needed if
      task 3 included `size` correctly, since `_commit_base` already fires on `size` changes
      today for the `reset_value` coupling. Unit tests in
      `tests/ci/unit/core/elements/field/test_field.py`: for each size-constrained kind (`float`/
      `bool`/`char`/`bcd`/`str`/`fixed`), a size change that keeps it valid succeeds and one that
      invalidates it raises, mirroring the existing `resetValue`-vs-`size` regression tests'
      shape.
- [ ] 6. Default-collapse on encode (FR-6, byte-identical old output): extend
      `_encode_register_entry` (`core/elements/module/_module.py`) with a check alongside its
      existing empty-`userDefined` strip — when `dataType == "uint"` and `fractionBits == 0` and
      `signed` is falsy, remove all three keys from the encoded field dict (`exclude_none=True`
      alone can't do this, since none of the three fields are ever `None`). Unit tests: a default
      field's `RegisterMap.to_yaml_data()` output has none of the three new keys; a non-default
      field's output has all relevant keys present with the right values.
- [ ] 7. Full set of validation/regression unit tests called out in `design.md`'s Test plan, to
      the extent not already covered by tasks 1–6: default field's `resetValue` behavior is
      completely unaffected (Non-goal 2 regression guard); every kind's accept/reject boundary
      from the per-kind table; FR-4's both-directions symmetry.
- [ ] 8. Integration test in `tests/ci/integration/test_yaml_io.py` (constitution.md §8 — this
      feature's byte-identical-output guarantee is now a whole-map encode-layer behavior, per
      design.md, so it needs a whole-map fixture, not just a unit-level one): a whole-map save
      with every field left at the default `dataType` re-saves byte-identical to the same map's
      pre-feature output; a whole-map save with one field of each of the 8 kinds round-trips
      through `RegisterMap.from_yaml_data`/`to_yaml_data` with every kind and its parameters
      intact.
- [ ] 9. Update `docs/getting-started-using-python.rst` and/or
      `docs/getting-started-using-yaml.rst` with a short section introducing `dataType` (only if
      these docs already document `resetValue`/`size` in a way a new field-level attribute
      naturally extends — confirm placement during implementation rather than assuming a new page
      is needed). Mention at least one non-numeric kind (`bcd` or `char`) alongside `float`/
      `fixed`, so the docs don't read as if this is still numeric-only.
- [ ] 10. Full local gate: `ruff format`/`ruff check`/`mypy` on all changed files,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit tests/ci/integration`
      (90% floor maintained, `pyproject.toml`) — `tests/ci/integration` is included this time,
      unlike this feature's original (now superseded) task list, because task 8 adds a real
      integration test.
