# Tasks: `io_model` User-Defined Parameter Support (minimal slice)

**SUPERSEDED 2026-09-10 by `specs/system/004-io-model-migration/` Group UD (UD0–UD3).** Task 1
below (the `extra="allow"` slice) still records what shipped in commit `7e616a7`, but `004`'s
UD0 reverses it (declared `userDefined:` sub-member instead). No further work happens here —
see `004`'s `tasks.md` §26a–26d.

**Completed via 004 (2026-10-14):** Goal 1 shipped here (then reversed by UD0); Goal 2 was delivered by `specs/system/004-io-model-migration/` UD1–UD3 (`tasks.md` §26b–26d, all checked). Nothing remains open in this spec.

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