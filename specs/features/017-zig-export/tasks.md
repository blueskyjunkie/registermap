# Tasks: Idiomatic Zig Export

Implements: `design.md` in this directory

- [ ] 1. Pin an exact Zig release for this feature (design.md's Open Questions: "`tasks.md`
      must pin an exact Zig release... and record that pin somewhere durable"). Install/confirm
      that version locally, record it in `AGENTS.md` (alongside the existing Rust/C/C++
      toolchain notes) and this spec directory, and note it's the version
      `registermap-zig-build`'s eventual `Dockerfile` must match. Every later task whose syntax
      is version-sensitive — 9 (`@bitCast`/`@field`/`inline for`), 11 (`std.atomic.Value`), 13
      (`build.zig` option API) — targets this pinned version, not "whatever `zig` happens to be
      on a machine."
- [ ] 2. Create `export/zig/` package skeleton: `__init__.py`, `arguments.py`
      (`ZigArgumentParser(LanguageParser)`, CLI `output` positional + `--module-prefix`),
      `options.py` (`ZigOptions`), `register_map.py` (top-level `Output`), empty
      `elements/__init__.py`, `output/__init__.py`.
- [ ] 3. Register `"zig": ZigArgumentParser` in `export/exporters.py`'s `exporters` dict and
      add `"zig"` to `export/arguments.py`'s `languages` list. Verify `export-map --help`
      lists `zig` alongside `c`/`c++`/`rust` with no change to existing behavior.
- [ ] 4. Implement `export/zig/elements/field.py` (bit width → smallest `u8`/`u16`/`u32`/`u64`
      type name per FR-2/FR-8, bit offset within register, `reset_value` passthrough for
      `.write()`'s field-default semantics per design.md's Rendering pipeline step 5) with
      unit tests, one behavior at a time.
- [ ] 5. Implement `export/zig/elements/register.py` (byte size, ordered fields with offsets,
      the `size_bits <= 64` ceiling assertion mirroring `export/rust/elements/register.py`)
      with unit tests.
- [ ] 6. Implement `export/zig/elements/module.py` (registers with byte offsets/gaps from
      resolved addresses, reusing `preceding_gap_bytes` per FR-3) with unit tests.
- [ ] 7. Implement `export/zig/elements/register_map.py` and `memory.py` (top-level view +
      memory space, including resolved span) with unit tests.
- [ ] 8. Implement `export/zig/output/filters.py`: `camel_case` (methods/fields),
      `pascal_case` (types), `screaming_snake_case` (constants) — three filters per FR-5, a
      wider surface than Rust's single `pascal_case` filter (design.md's Open questions
      note), each with unit tests including at least one multi-word and one single-word input.
- [ ] 9. Implement the per-register `packed struct <Register>Fields`/`<Register>WriteFields`
      types plus `.read()`/`.write()`/`.modify()` Jinja2 template, per design.md's Rendering
      pipeline step 5: one raw-integer volatile primitive per register, `@bitCast` to/from the
      packed-struct view on either side of the one volatile access (never a volatile pointer
      to the packed struct itself), `.write()`'s unspecified fields defaulting to
      `reset_value` via Zig's native struct-field-default mechanism, `.modify()`'s
      read-then-`inline for`-overlay-then-write. Confirm rendered output against a small
      hand-checked example, against the version pinned in task 1.
- [ ] 10. Implement the module template (`<module>.zig`: register block + byte-offset access).
- [ ] 11. Implement `memory.zig` and `peripherals.zig` templates: `Peripherals.take() ->
      ?Peripherals` (package-level atomic one-shot flag, `std.atomic.Value(bool)`, confining
      the module's volatile-pointer construction to this one constructor) and
      `Peripherals.newOffTarget() -> Peripherals` (gated by a `build.zig` `off_target` option
      surfaced via `@import("build_options")`, plain-struct-backed per-register storage, no
      volatile access at all).
- [ ] 12. Implement `root.zig` template tying modules together (re-exporting `Peripherals` and
      each module's namespace); implement `--module-prefix`'s nested-subdirectory behavior for
      multi-map coexistence, per design.md's API surface section.
- [ ] 13. Implement `export/zig/output/build.py`: `build.zig`/`build.zig.zon` templates and
      the write-once-if-absent contract from design.md's Rendering pipeline step 7 — `.name`
      from `--registermap-name`, fixed `.version` literal `"0.1.0"`, `.fingerprint` omitted
      (never computed by the exporter), existing files never overwritten, `created_files`
      still records the path on the skip path. Unit tests covering both the first-write and
      skip-when-present cases.
- [ ] 14. Implement the remaining `export/zig/output/*.py` classes (`base.py`, `memory.py`,
      `module.py`, `peripherals.py`, `root.py`) driving template → file-path rendering,
      wired together by `register_map.py`'s `Output.generate`; unit tests for output tree
      shape and rendered content under `tests/ci/unit/export/zig/`. Include validating
      derived-identifier uniqueness/validity across sibling names before generation (mirrors
      Rust's `output/identifiers.py:validate_identifiers`, design.md's "Derived-identifier
      validity/collisions" open question), extended to also validate `build.zig.zon`'s
      stricter `.name` rule (bare Zig identifier, ≤32 bytes) per design.md's flagged risk.
- [ ] 15. Create `tests/ci/export/zig/` reference harness: `build.zig`/`build.zig.zon` bootstrap
      handling (a `bootstrap-fingerprint` `Makefile` step per design.md's Test plan — attempt
      `zig build`, extract the suggested `0x...` value from its expected failure output, patch
      it into `build.zig.zon`, run once per harness checkout), a small sample register map
      (reuse the shared `tests/ci/export/yaml/define_simple_register_map.py` sample), an
      on-target `zig build -Dtarget=<embedded-triple>` compile check, and off-target
      `zig build test -Doff_target=true` behavioral tests of `.read()`/`.write()`/`.modify()`
      round-trip semantics (mirroring the coverage `tests/ci/export/rust/tests/off_target.rs`
      has for Rust: every field width class in the sample map, write-defaults-sibling-fields
      vs. modify-preserves-sibling-fields, out-of-range-value handling, cross-register/
      cross-module independence).
- [ ] 16. Add a `zig-exporter-tests` stage to `.gitlab-ci.yml`, mirroring
      `rust-exporter-tests` exactly (`stage: test`, `dependencies: [build-wheel-package]`,
      `parallel: matrix: *exporter-python-versions`, `<<: [ *feature-restricted,
      *prepare-exporter ]`, `script: - 'make -C tests/ci/export/zig all'`), and add a
      `ZIG_IMAGE_PATH` entry to the top-level `variables:` block alongside `CPP_IMAGE_PATH`/
      `RUST_IMAGE_PATH`. Publishing the actual `registermap-zig-build` image is a separate
      sibling repo's own work (design.md's Affected components) — out of scope here; this
      task only wires the reference to it, same situation `RUST_IMAGE_PATH` was in before
      `rust-build` was published.
- [ ] 17. Document the `zig` language in `docs/exporter.rst` (CLI usage, default output tree,
      the `off_target` build option, and the one-time `.fingerprint` bootstrap step real users
      must perform) and add the harness command to `AGENTS.md`, alongside the existing Rust
      entry.
- [ ] 18. Update `specs/system/003-export-pipeline/requirements.md` and `design.md` to
      include Zig in the supported-language list, keeping that retroactive spec accurate now
      that a fourth language is supported (design.md's Export impact section).
- [ ] 19. Full local gate: `ruff format`/`ruff check`/`mypy` on all new Python code,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit` (90% floor
      maintained), and the new `zig build` harness (`make -C tests/ci/export/zig all`) —
      all green. No new `tests/ci/integration/` task per design.md's Test plan (acceptance
      criterion 4's cross-exporter address/size check is an architectural invariant of
      "Domain model changes: None," not newly tested, consistent with existing `c`/`c++`/
      `rust` practice).
