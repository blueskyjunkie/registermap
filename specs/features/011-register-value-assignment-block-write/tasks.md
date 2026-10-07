# Tasks: Register Value Assignment and Block-Write Export

Implements: `design.md` in this directory

- [ ] 1. Resolve `design.md`'s remaining open question to the point implementation can start
      unambiguously: confirm the byte-order default (`little`, per design.md — `design.md`'s
      `ValueAssignmentFile` model and YAML example already commit to no byte-order key in the
      value-assignment file itself, so this is only about confirming the little-endian default,
      not reopening file-key configurability); confirm the v1 answer to mode enforcement
      (`requirements.md`'s open question — currently assumed: allowed, no warning). (Where the
      shared bit-packing logic lives is already decided in `design.md`'s "Affected components" —
      `core/bits/_pack.py` — not an open question any more; see task 2.) Depends on
      [[010-register-field-data-type]] being far enough along that
      `field['dataType']`/`fractionBits`/`signed` are actually readable.
- [ ] 2. Implement `core/bits/_pack.py:pack_bit_intervals(register_size, field_values)`: for each
      `(field_bit_map, raw_value)` pair, reads the field's register-relative bit position from
      `field_bit_map.destination_intervals` (not `source_intervals`, which is the field's own
      *local* numbering — `destination_intervals` is what `export/base/register.py:159` and
      `export/rust/elements/field.py:50-54` already read for exactly this purpose), shifts
      `raw_value` into that position within a register-sized integer, and ORs all fields
      together, gap bits left zero. Re-export from
      `core/bits/__init__.py`. This is new code — confirmed during design review that nothing in
      `export/base/register.py`'s `RegisterContiguousFieldIntervals` (or anywhere else in the
      codebase) already does this; that class builds Jinja2 template objects for C bitfield
      declarations, not a packed integer. Unit tests in `tests/ci/unit/core/bits/test_pack.py`:
      single field fills its exact bit position, multiple non-overlapping fields OR together
      correctly, gap bits stay zero, a field's raw value wider than its own interval raises
      (defensive check).
- [ ] 3. Create `registermap/blockwrite/` package skeleton: `__init__.py`, `model.py`,
      `assignment.py`, `encode.py`, `build.py`, `cli.py`.
- [ ] 4. Implement `model.py`'s `ValueAssignmentFile` pydantic model (`registermap: str`,
      `values: dict[str, int | float]`). Unit tests for valid/invalid document shapes in
      `tests/ci/unit/blockwrite/test_model.py`.
- [ ] 5. Implement `assignment.parse(path) -> ValueAssignment`: load the value-assignment YAML,
      resolve `registermap:` relative to the value-assignment file's own directory (not the
      CWD), load that path via `registermap.core._registermap.load()` (the sanctioned
      module-level loader, wrapping `RegisterMap.from_yaml_data()` — not the same code path as
      `export-map`'s own separate `exporter.py:acquire_registermap()`, which does its own
      `yaml.safe_load`/`from_yaml_data` directly), and resolve every `values` key against the
      register map's
      canonical-name indexing (`docs/canonical-names.rst`), raising an error naming the
      offending key if it doesn't resolve (FR-6). Unit tests: relative-path resolution,
      register-level and field-level canonical name resolution, unknown-name error message
      content.
- [ ] 6. Implement `encode.py`'s per-kind functions (`encode_uint`, `encode_int`,
      `encode_fixed`, `encode_float`), each taking a field and a literal and returning a raw
      bit-pattern `int`, per `design.md`'s Numeric-type encoding section. Unit tests, one
      behavior at a time (per this project's `tdd` skill): `uint`/`int` range boundaries
      including the two's-complement negative case, `fixed`'s exact-fit-required scaling
      (precision-loss case rejected, not rounded), `float` at each of binary16/32/64 via
      `struct.pack`. Depends on [[010-register-field-data-type]]'s `dataType`/
      `fractionBits`/`signed` read API (FR-7 there).
- [ ] 7. Implement register-level raw-value resolution in `build.py`: a register assigned
      directly encodes as a plain raw value against its full width; a register not assigned
      directly combines its fields (each either assigned-and-encoded via `encode.py`, or
      defaulted to its own `resetValue`) into one raw integer using `pack_bit_intervals` (task
      2). Unit tests: whole-register assignment, per-field assignment, mixed assigned/defaulted
      fields in one register, bit positions matching a hand-checked expected integer for a known
      field layout.
- [ ] 8. Implement `build.build_blob(value_assignment, byte_order="little") -> bytes`: iterate
      registers in address order, pack each register's raw integer (task 7) into
      `memory_unit_bits`-wide, `byte_order`-ordered bytes at its resolved offset within a
      `bytearray` sized to `RegisterMap.span_memory_units` (FR-4/FR-7 — no independent
      address/size computation). Unit tests: single register, a gap between two registers
      renders as the gap's own defaulted content (not skipped/misaligned), `byte_order="big"`
      vs. `"little"` produce the expected byte sequence for a known multi-byte value.
- [ ] 9. Implement FR-5 validation for the two cases not already covered by `encode.py` itself
      (task 6 already covers typed range/precision validation via `encode_uint`/`encode_int`/
      `encode_fixed`/`encode_float` raising on their own bad inputs): (a) a raw/untyped
      whole-register or whole-field assignment's bit-width fit (no `encode.py` function owns
      this today — a directly-assigned raw integer needs its own range check against its
      target's width), and (b) whole-build atomicity — wiring `build_blob` so any single
      `encode.py`/raw-width validation failure aborts the whole build before any byte is
      written, with no partial output. Unit tests: out-of-range raw integer on a whole-register
      and a whole-field assignment; a `build_blob` call with one bad value among several good
      ones writes nothing.
- [ ] 10. Implement `cli.py:entry()` (value-assignment path, output path, `--byte-order`
      option) and register the `build-block-write` console script in `pyproject.toml`'s
      `[project.scripts]`. Smoke-test via direct CLI invocation against a small fixture.
- [ ] 11. Integration tests in `tests/ci/integration/blockwrite/`: end-to-end
      `build-block-write` against a small multi-module fixture mixing typed
      (`int`/`fixed`/`float`) and untyped fields, some explicitly assigned and some left to
      `resetValue`, asserting the produced blob matches a hand-computed expected value
      byte-for-byte; the FR-6 unknown-canonical-name and FR-5 out-of-range/precision-loss
      failure cases produce no output file; building the same inputs twice is byte-identical
      (Non-functional requirements' determinism guarantee).
- [ ] 12. Document the value-assignment file format and `build-block-write` CLI usage — a new
      `docs/*.rst` page (naming to be decided during implementation, e.g.
      `docs/block-write.rst`), linked from wherever `docs/exporter.rst`/`docs/canonical-names.rst`
      are already indexed.
- [ ] 13. Full local gate: `ruff format`/`ruff check`/`mypy` on all new/changed files,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit tests/ci/integration`
      (90% floor maintained, `pyproject.toml`) — unit and integration suites both green.
