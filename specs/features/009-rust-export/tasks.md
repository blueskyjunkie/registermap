# Tasks: Idiomatic Rust Export

Implements: `design.md` in this directory

- [x] 1. Trace `export/c/output/register_map.py` and `export/c/register_map.py` to confirm the
      exact file-tree-construction wiring pattern before replicating it for Rust (open
      question from `design.md`).
- [x] 2. Create `export/rust/` package skeleton: `__init__.py`, `arguments.py`
      (`RustArgumentParser(LanguageParser)`), `options.py` (`RustOptions`), `register_map.py`
      (top-level `Output`), empty `elements/__init__.py`, `output/__init__.py`.
- [x] 3. Register `"rust": RustArgumentParser` in `export/exporters.py`'s `exporters` dict and
      add `"rust"` to `export/arguments.py`'s `languages` list. Verify `export-map --help`
      lists `rust` alongside `c`/`c++` with no change to existing `c`/`c++` behavior.
- [x] 4. Implement `export/rust/elements/field.py` (bit width → smallest `u8`/`u16`/`u32`/`u64`,
      bit offset within register) with unit tests, one behavior at a time.
- [x] 5. Implement `export/rust/elements/register.py` (byte size, ordered fields with
      offsets) with unit tests.
- [x] 6. Implement `export/rust/elements/module.py` (registers with byte offsets/gaps from
      resolved addresses, reusing `preceding_gap_bytes`) with unit tests.
- [x] 7. Implement `export/rust/elements/register_map.py` and `memory.py` (top-level view +
      memory space, including resolved span for the off-target buffer size) with unit tests.
- [x] 8. Implement the register reader/writer Jinja2 template (explicit shift/mask accessor
      methods per field) and confirm rendered output against a small hand-checked example.
- [x] 9. Implement the module template (`<module>.rs`: register block struct + byte-offset
      pointer arithmetic).
- [ ] 10. Implement `memory.rs` and `peripherals.rs` templates: `Peripherals::take()` (atomic
      one-shot flag, single confined `unsafe` block) and `Peripherals::new_off_target()`
      (Cargo feature `off-target`, buffer-backed, no unsafe).
- [ ] 11. Implement crate-root `lib.rs` template tying modules together; decide and implement
      the `--module-prefix`(or final name) flag behavior for multi-map coexistence.
- [ ] 12. Implement `export/rust/output/*.py` classes driving template → file-path rendering;
      unit tests for output tree shape and rendered content under `tests/ci/unit/export/rust/`.
      Includes validating `pascal_case`-derived identifier uniqueness/validity across sibling
      names before generation (see design.md's Open questions/risks, discovered in task 8).
- [ ] 13. Create `tests/ci/export/rust/` Cargo reference harness: `Cargo.toml`, a small sample
      register map, on-target `cargo build --target <embedded-triple>` check, off-target
      `cargo test --features off-target` behavioral tests of read/write/modify semantics.
- [ ] 14. Add `rust-exporter-tests` stage to `.gitlab-ci.yml`, resolving the toolchain-image
      open question (extend existing C/C++ image vs. new image).
- [ ] 15. Document the `rust` language in `docs/exporter.rst` (CLI usage, default output tree,
      `off-target` feature) and add the harness command to `CLAUDE.md`.
- [ ] 16. Update `specs/system/003-export-pipeline/requirements.md` (remove Rust from
      Non-goals) and `design.md` (add Rust to the affected-components/language list) to keep
      that retroactive spec accurate now that Rust is supported.
- [ ] 17. Full local gate: `ruff format`/`ruff check`/`mypy` on all new Python code,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit` (90% floor
      maintained), `tests/ci/integration` if touched, and the new Cargo harness — all green.
