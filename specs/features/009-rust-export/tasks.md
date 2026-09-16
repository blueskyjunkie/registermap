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
- [x] 10. Implement `memory.rs` and `peripherals.rs` templates: `Peripherals::take()` (atomic
      one-shot flag, single confined `unsafe` block) and `Peripherals::new_off_target()`
      (Cargo feature `off-target`, buffer-backed, no unsafe).
- [x] 11. Implement crate-root `lib.rs` template tying modules together; decide and implement
      the `--module-prefix`(or final name) flag behavior for multi-map coexistence.
- [x] 12. Implement `export/rust/output/*.py` classes driving template → file-path rendering;
      unit tests for output tree shape and rendered content under `tests/ci/unit/export/rust/`.
      Includes validating `pascal_case`-derived identifier uniqueness/validity across sibling
      names before generation (see design.md's Open questions/risks, discovered in task 8).

      Implemented as `output/{base,memory,peripherals,module,lib}.py` (`TemplateInterface`/
      `TemplateBase`-based classes, same *shape* as `export/c/output/*.py`'s build_order pattern,
      but not reusing `export/common_cpp_c/output/*Base` — that machinery exists for C/C++'s
      header/source split, which Rust's one-file-per-artifact output doesn't have) plus
      `output/identifiers.py` (`validate_identifiers`, called from `Output.generate()` before
      any file is written). `--module-prefix` nests `memory.rs`/`peripherals.rs`/`<module>.rs`
      under `<output>/<module_prefix>/` while `lib.rs` always stays at `<output>/lib.rs`, per
      design.md's "`--module-prefix` file-layout consequence" note.

      Divergence from design.md worth recording: `--license-file` is currently a silent no-op
      for `rust` output — every new Templates class's constructor accepts and stores
      `license_text_lines` (for shape-parity with `export/c/output/*.py`) but no `apply()`
      passes it into `template.render(...)`, and none of the five `.rs.jinja2` templates
      (built in tasks 8-11) have a license-comment block to feed. Neither `requirements.md` nor
      `design.md` calls this out as an accepted v1 scope cut; flagged during task-12 review as
      an oversight, not fixed here since it requires editing already-shipped template content
      from an earlier task, not `output/*.py` file-path-driving code. Revisit before this
      feature is considered complete.
- [x] 13. Create `tests/ci/export/rust/` Cargo reference harness: `Cargo.toml`, a small sample
      register map, on-target `cargo build --target <embedded-triple>` check, off-target
      `cargo test --features off-target` behavioral tests of read/write/modify semantics.

      Implemented as `tests/ci/export/rust/{Cargo.toml,Makefile,.gitignore,src/.gitignore,
      src/.empty,tests/off_target.rs}`, sibling to `tests/ci/export/c/`/`tests/ci/export/cpp/`
      and reusing the same shared `tests/ci/export/yaml/define_simple_register_map.py` sample
      map. `make -C tests/ci/export/rust all` runs `clean`, `export` (real `export-map ... rust
      src` CLI invocation), then both `on-target` (`cargo build --target
      thumbv7em-none-eabihf`) and `off-target-tests` (`cargo test --features off-target`)
      unconditionally — each track's own pass/fail is always visible and `all`'s exit code is
      non-zero if either fails, per `architecture-reviewer` finding during this task's review
      (the first cut chained them serially, so `off-target-tests` never ran once `on-target`
      failed). `tests/off_target.rs` has 10 tests exercising real `.read()`/`.write()`/
      `.modify()` round-trip behavior against `Peripherals::new_off_target()`: every field
      width class in the sample map (11/4/3/2/32-bit), `.write()`-zeroes-a-sibling-field vs.
      `.modify()`-preserves-a-sibling-field, out-of-range-value mask truncation, and
      cross-register/cross-module independence. All 10 pass.

      Divergence discovered by this harness, since fixed as a standalone bugfix (not part of
      task 13/14, went straight through `tdd-orchestrator` per `AGENTS.md`'s "small bugfix"
      path): the on-target check originally failed because CLI-generated `lib.rs` (from
      `registermap/export/rust/output/templates/idiomatic/lib_template.rs.jinja2`) had no
      `#![no_std]` attribute, so `cargo build --target thumbv7em-none-eabihf` failed with
      `error[E0463]: can't find crate for `std`` cascading into ~19 "cannot find X in this
      scope" errors for prelude items (`FnOnce`, `derive`, `Option`/`Some`/`None`) that
      `std`'s implicit prelude normally supplies. Fixed by adding `#![no_std]` (plus a blank
      separator line) unconditionally at the top of `lib_template.rs.jinja2`, ahead of its
      `module_prefix` branching, through a proper red-green cycle: the three existing
      `EXPECTED_RENDER*` cases in `tests/ci/unit/export/rust/output/test_rust_lib_template.py`
      were updated to expect the new line first (RED), then the one-line template fix made them
      pass (GREEN). Re-ran the task-13 Cargo harness end to end after the fix: `make -C
      tests/ci/export/rust all` now succeeds on both tracks — `cargo build --target
      thumbv7em-none-eabihf` builds cleanly, and `cargo test --features off-target` still passes
      all 10 behavioral tests, confirming the off-target path was not regressed. This feature is
      now fully working on-target as well as off-target.
- [x] 14. Add `rust-exporter-tests` stage to `.gitlab-ci.yml`, resolving the toolchain-image
      open question (extend existing C/C++ image vs. new image).

      Resolved as a new dedicated image, analogous to the existing `CPP_IMAGE_PATH`: added
      `RUST_IMAGE_PATH: registry.gitlab.com/registermap/utility/registry-images/rust-build:0.1.0`
      to the top-level `variables:` block, and a `rust-exporter-tests` job mirroring
      `cpp-exporter-tests`/`c-exporter-tests` exactly (`stage: test`, `dependencies:
      [build-wheel-package]`, `parallel: matrix: *exporter-python-versions`, `<<: [
      *feature-restricted, *prepare-exporter ]`), running the real harness: `script: - 'make -C
      tests/ci/export/rust all'`.

      Divergence worth flagging: `rust-build:0.1.0` is a new pinned image in the separate
      `registermap/utility/registry-images` GitLab project — nothing in this repo builds or
      publishes it (same situation as the existing `gpp-build` image referenced by
      `CPP_IMAGE_PATH`). Wiring `.gitlab-ci.yml` to reference it is correct and in scope for this
      task, but the `rust-exporter-tests` stage will fail at pipeline run time with an image-pull
      error until someone with access to that separate utility-images project builds and pushes
      `rust-build:0.1.0` there (needs a Rust toolchain with `rustup target add
      thumbv7em-none-eabihf`, matching what `tests/ci/export/rust/` needs). That publishing step
      is out of scope for this repo. Locally confirmed: `.gitlab-ci.yml` is valid YAML and `make
      -C tests/ci/export/rust all` — the exact script line added — passes (on-target build +
      10/10 off-target behavioral tests).
- [x] 15. Document the `rust` language in `docs/exporter.rst` (CLI usage, default output tree,
      `off-target` feature) and add the harness command to `CLAUDE.md`.
- [ ] 16. Update `specs/system/003-export-pipeline/requirements.md` (remove Rust from
      Non-goals) and `design.md` (add Rust to the affected-components/language list) to keep
      that retroactive spec accurate now that Rust is supported.
- [ ] 17. Full local gate: `ruff format`/`ruff check`/`mypy` on all new Python code,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit` (90% floor
      maintained), `tests/ci/integration` if touched, and the new Cargo harness — all green.
