# Tasks: Structured Name vs. Canonical Id

Implements: `design.md` in this directory

- [x] 1. Tighten `StructuredName`'s component patterns from the generic free-text
      `NAME_PATTERN` to strict `m\d+`/`r\d+`/`f\d+` (`core/io_model/_names.py`), and switch
      parsing from `re.match` to `re.fullmatch` so trailing invalid content after a valid
      prefix is rejected instead of silently accepted. Unit tests updated in
      `tests/ci/unit/core/io_model/test_names.py` accordingly, including a regression test for
      the trailing-content case. This is foundational for tasks 2–5 below.
- [ ] 2. Add `next_module_global_field_index: int = 0` to `core/io_model/registermap.py`'s
      `RegisterMap`. Unit test: a fresh `RegisterMap` starts at 0.
- [ ] 3. Add `structured_name: StructuredName` to `ModuleData`
      (`core/io_model/module.py`); wire module creation to draw from the shared
      `RegisterMap` counter and increment it (FR-1). Unit test: first module gets `m0`,
      second gets `m1`.
- [ ] 4. Wire global-field creation to draw from the *same* shared counter (FR-2). Unit test:
      a global field created between two modules gets the next value in the shared sequence,
      and a module created afterward continues from there (not restarted).
- [ ] 5. Add `next_register_index: int = 0` to `ModuleData`; add
      `structured_name: StructuredName` to `RegisterData` (`core/io_model/register.py`),
      drawn from its parent module's register counter (FR-3). Unit test: registers in two
      different modules can both be `r0` without collision (disambiguated by module prefix).
- [ ] 6. Add `next_field_index: int = 0` to `RegisterData`; add
      `structured_name: StructuredName` to `FieldData` (`core/io_model/field.py`) for local
      fields, drawn from the parent register's field counter (FR-4). Unit test per FR-4's
      acceptance criterion (`m0.r0.f0`).
- [ ] 7. Implement retirement-on-delete: deleting a module/register/field must not decrement
      or reset its scope's counter. Add the specific regression test identified in
      `design.md` — delete the *highest*-indexed element in a scope, create a new one, assert
      its index is strictly greater than the deleted one. This is the test that would catch a
      regression toward the rejected scan-and-resume approach.
- [ ] 8. Wire `FieldData.parent` to be populated from the actual parent register's
      `structured_name` at field-creation time (FR-7), replacing whatever populates it today.
- [ ] 9. Wire `BitMapData.destination_id` similarly, from the actual target element's
      `structured_name` (FR-7) — `destination_id` references an existing module/register/field
      (Non-goal 6); `BitMapData` itself never gets a `structured_name` of its own.
- [ ] 10. Implement backward-compatible load: a YAML document with no `structured_name`/counter
       fields loads successfully, with every counter defaulting to 0 and every element
       assigned a `structured_name` in file-encounter order via the same assignment path as
       normal creation (not a separate migration code path — see `design.md`'s backward
       compatibility note on why routing load through the same path matters). Unit/integration
       test with a hand-written legacy-shaped YAML fixture.
- [ ] 11. Integration test: save → rename an element → save → reload → confirm
       `structured_name`-based references (`FieldData.parent`, `BitMapData.destination_id`)
       are unchanged while `canonical_id`-based lookups reflect the rename.
- [ ] 12. Verify exporter output (`export/base/*`, `export/c`, `export/cpp`) never surfaces a
       raw `structured_name` token as a generated symbol (design.md's Export impact note) —
       add an explicit test/assertion if a plausible leak path exists, otherwise document why
       none does.
- [ ] 13. Add a short note to `docs/canonical-names.rst` (or a new doc page) explaining the
       `structured_name`/`canonical_id` distinction for anyone reading YAML files directly.
- [ ] 14. Decide and record (as a follow-up spec reference, not inline work) whether/when the
       legacy `structure/elements/` layer gets wired to `structured_name`, per `design.md`'s
       open question.
- [ ] 15. Full local gate: `ruff format`/`ruff check`/`mypy` on all new `core/io_model/` code,
       `pytest --cov=registermap --cov-report=term-missing tests/ci/unit` (90% floor
       maintained), `tests/ci/integration` — all green.
