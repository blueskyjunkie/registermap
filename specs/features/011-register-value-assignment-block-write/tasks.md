# Tasks: Register Value Assignment and Block-Write Export

Implements: `design.md` in this directory

- [ ] 1. Resolve `design.md`'s open questions to the point implementation can start
      unambiguously: confirm the byte-order default (`little`, per design.md) and whether it's
      configurable only via CLI/API argument or also a value-assignment-file key; confirm the
      v1 answer to mode enforcement (`requirements.md`'s open question — currently assumed:
      allowed, no warning); confirm where the shared register bit-packing logic should live
      (moving the relevant part of `export/base/register.py`'s `RegisterContiguousFieldIntervals`
      bit-interval math to sit under `core/` so both `export/` and `blockwrite/` depend downward
      on it, rather than `blockwrite/` reaching sideways into `export/base`). Depends on
      [[010-register-field-numeric-type]] being far enough along that `field['numericType']`/
      `fractionBits`/`signed` are actually readable.
- [ ] 2. Create `registermap/blockwrite/` package skeleton: `__init__.py`, `model.py`,
      `assignment.py`, `encode.py`, `build.py`, `cli.py`.
- [ ] 3. Implement `model.py`'s `ValueAssignmentFile` pydantic model (`registermap: str`,
      `values: dict[str, int | float]`). Unit tests for valid/invalid document shapes in
      `tests/ci/unit/blockwrite/test_model.py`.
- [ ] 4. Implement `assignment.parse(path) -> ValueAssignment`: load the value-assignment YAML,
      resolve `registermap:` relative to the value-assignment file's own directory (not the
      CWD), load that path via the existing `RegisterMap` YAML-loading path, and resolve every
      `values` key against the register map's canonical-name indexing
      (`docs/canonical-names.rst`), raising an error naming the offending key if it doesn't
      resolve (FR-6). Unit tests: relative-path resolution, register-level and field-level
      canonical name resolution, unknown-name error message content.
- [ ] 5. Implement `encode.py`'s per-kind functions (`encode_uint`, `encode_int`,
      `encode_fixed`, `encode_float`), each taking a field and a literal and returning a raw
      bit-pattern `int`, per `design.md`'s Numeric-type encoding section. Unit tests, one
      behavior at a time (per this project's `tdd` skill): `uint`/`int` range boundaries
      including the two's-complement negative case, `fixed`'s exact-fit-required scaling
      (precision-loss case rejected, not rounded), `float` at each of binary16/32/64 via
      `struct.pack`. Depends on [[010-register-field-numeric-type]]'s `numericType`/
      `fractionBits`/`signed` read API (FR-7 there).
- [ ] 6. Implement register-level raw-value resolution in `build.py`: a register assigned
      directly encodes as a plain raw value against its full width; a register not assigned
      directly combines its fields (each either assigned-and-encoded via `encode.py`, or
      defaulted to its own `resetValue`) into one raw integer using the shared bit-packing
      logic resolved in task 1. Unit tests: whole-register assignment, per-field assignment,
      mixed assigned/defaulted fields in one register, bit positions matching the existing
      `RegisterContiguousFieldIntervals` behavior for an equivalent hand-checked case.
- [ ] 7. Implement `build.build_blob(value_assignment, byte_order="little") -> bytes`: iterate
      registers in address order, pack each register's raw integer (task 6) into
      `memory_unit_bits`-wide, `byte_order`-ordered bytes at its resolved offset within a
      `bytearray` sized to `RegisterMap.span_memory_units` (FR-4/FR-7 — no independent
      address/size computation). Unit tests: single register, a gap between two registers
      renders as the gap's own defaulted content (not skipped/misaligned), `byte_order="big"`
      vs. `"little"` produce the expected byte sequence for a known multi-byte value.
- [ ] 8. Implement FR-5 validation: every assigned value's range/precision fit is checked
      before any byte is written, and a single failure aborts the whole build with no partial
      output. Unit tests: out-of-range raw integer, out-of-range signed/unsigned typed value,
      fixed-point precision loss, float literal on a mismatched field width (delegates to
      [[010-register-field-numeric-type]]'s own FR-3 validation via `encode_float`).
- [ ] 9. Implement `cli.py:entry()` (value-assignment path, output path, `--byte-order`
      option) and register the `build-block-write` console script in `pyproject.toml`'s
      `[project.scripts]`. Smoke-test via direct CLI invocation against a small fixture.
- [ ] 10. Integration tests in `tests/ci/integration/blockwrite/`: end-to-end
      `build-block-write` against a small multi-module fixture mixing typed
      (`int`/`fixed`/`float`) and untyped fields, some explicitly assigned and some left to
      `resetValue`, asserting the produced blob matches a hand-computed expected value
      byte-for-byte; the FR-6 unknown-canonical-name and FR-5 out-of-range/precision-loss
      failure cases produce no output file; building the same inputs twice is byte-identical
      (Non-functional requirements' determinism guarantee).
- [ ] 11. Document the value-assignment file format and `build-block-write` CLI usage — a new
      `docs/*.rst` page (naming to be decided during implementation, e.g.
      `docs/block-write.rst`), linked from wherever `docs/exporter.rst`/`docs/canonical-names.rst`
      are already indexed.
- [ ] 12. Full local gate: `ruff format`/`ruff check`/`mypy` on all new/changed files,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit tests/ci/integration`
      (90% floor maintained, `pyproject.toml`) — unit and integration suites both green.
