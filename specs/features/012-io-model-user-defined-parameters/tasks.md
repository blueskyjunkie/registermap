# Tasks: `io_model` User-Defined Parameter Support (minimal slice)

Implements: `design.md` in this directory

Only the minimal slice (requirements.md Goal 1) is tracked here. The full spec's remaining scope
(Goal 2, structured-representation alternatives if `extra="allow"` ever proves insufficient)
stays open in requirements.md until a future spec picks it up.

- [x] 1. Wrote failing round-trip tests first (test-first, per project convention): one
      `Test*DataUserDefinedParameters` class each in `tests/ci/unit/core/io_model/
      test_module.py`, `test_register.py`, `test_field.py` — `model_validate` a dict containing
      an extra key not in the declared schema, then `model_dump`, assert the key/value survived.
      Confirmed all three fail with `KeyError` before any production change (pydantic's default
      `extra="ignore"` silently drops the key instead of raising, so the *test* raises on the
      missing key in the dumped output, not `model_validate` itself).

      Then added `model_config = pydantic.ConfigDict(extra="allow")` to `ModuleData`
      (`core/io_model/module.py`), `RegisterData` (`core/io_model/register.py`), `FieldData`
      (`core/io_model/field.py`) — confirmed no pre-existing `model_config` on any of the three
      to conflict with.

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files), the 3
      new tests pass, full `pytest --cov=registermap tests/ci/unit tests/ci/integration` —
      **908 passed** (905 + 3 new), 96.81% coverage, still well above the 90% floor.