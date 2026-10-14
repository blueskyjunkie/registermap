# Tasks: CMSIS-SVD Export

Status: Approved
Implements: `design.md` in this directory

Test-first throughout (project rule): every behavioural task is a RED test followed by the GREEN
code that passes it (exceptions: TASK 8, characterization tests written after the code, see its
note; and the docs/wrap-up TASKs 10-11), in layer order: core property, base view, SVD views, SVD generator, CLI registration,
integration, harness. Execute via `tdd-orchestrator`, one task at a time. Task numbers are
referenced from `design.md`; keep them in sync.

**Harness gate.** Tasks marked `[HARNESS]` touch shared code or the exporter registry that
the C, C++ and Rust exporters can reach: TASK 1 (`core/elements/module/`), TASK 2
(`export/base/module.py`), TASK 7 (`exporters.py`, `export/arguments.py`), TASK 9 (the new svd
harness, whose CI wiring is shared) and the final TASK 11. Before such a task is checked off it
must pass all harnesses (C/C++/Rust output must be unchanged):

```bash
make -C tests/ci/export/c all
make -C tests/ci/export/cpp all
make -C tests/ci/export/rust all
make -C tests/ci/export/yaml all  # core Module is on the YAML export path (TASKs 1, 11)
make -C tests/ci/export/svd all   # from TASK 9 onwards, once it exists
```

Rationale for narrowing: TASKs 3-6 add new files under `registermap/export/svd/`, which
no C/C++/Rust code imports until TASK 7 wires them into `exporters.py` (hence TASK 7 runs the
full gate: an import-time error in TASK 3-6 modules would break every language), and TASKs 8 and 10 add only tests and docs, so none of them can change
C/C++/Rust output (exception: if a TASK 8 fix touches shared code such as `core/`,
`export/base/` or `exporters.py`, TASK 8 becomes `[HARNESS]` for that change; the same applies to TASKs 3-6: TASK 4a added `RegisterMapModulesIndirection.__iter__` to `export/base/register_map.py` and ran all harnesses, but was not pre-marked `[HARNESS]`, so any shared-code touch in a 3-6 task must run them). Every task, gated or not, still runs `pytest tests/ci/unit`,
`pytest tests/ci/integration`, `ruff` and `mypy`.

## Core property

- [x] **TASK 1** `[HARNESS]` — `Module.instance_base_addresses`.
  - Divergence: returns `List[Optional[int]]` (narrowed from `List[Any]` in TASK 2). The FixedAddress test uses a single instance: (historical, at the time of TASK 1) `instances=3` + `fixedAddress` raised `ConstraintError` (constraint compared against module end address); confirmed pre-existing; since fixed outside 014 (`fixedAddress` now applies to instance 0 only; see design.md Remaining risks). TASK 8 still uses single-instance fixed addresses only.
  - RED: `tests/ci/unit/core/elements/module/` test: a one-instance module returns
    `[base_address]`; a module with `instances=3` (built in Python) returns three ascending
    `start_address` ints in instance-index order; the list updates when a preceding element's
    size changes (propagation) and when a `FixedAddress` constraint is applied.
  - GREEN: add the property to `registermap/core/elements/module/_module.py`, reading the
    private instance dict.

## Base view

- [x] **TASK 2** `[HARNESS]` — concrete `ModuleBase.instance_base_addresses`.
  - Divergence: return type is `List[Optional[int]]` on both core and view (None = start address not yet resolved); the SVD writer must handle `None` explicitly. C/C++ view tests added as new files `tests/ci/unit/export/{c,cpp}/elements/test_{c,cpp}_module.py`, Rust appended to `test_rust_module.py`.
  - RED: `tests/ci/unit/export/base/` test: returns the core list; the C, C++ and Rust
    `Module` views (`export/{c,cpp,rust}/elements/module.py`) can still be instantiated and
    expose the property (guards the abstract-method breakage found in the implementation attempt).
  - `tests/ci/unit/export/base/` already exists with `__init__.py`; add the test there.
  - GREEN: add the non-abstract property to `registermap/export/base/module.py`. No C/C++/Rust
    edits.

## SVD views

- [x] **TASK 3** — `export/svd/elements/` views with numeric byte accessors.
  - Divergence: `bit_width` = max-min+1 of the destination interval endpoints (the interval value is `{start,end}`, so `len()` is wrong); added a `Memory` view (needed by the RegisterMap type configuration); `Module.address`/`offset`, `Field.type` and `Memory.size_type` are `NotImplementedError` stubs to satisfy abstract base members; accessor names: `Module.instance_base_addresses_bytes`/`description`, `Register.address_offset_bytes`/`size_bits`/`description`/`mode`, `Field.bit_offset`/`bit_width`/`description`. TASK 4a must route the generator through `instance_base_addresses_bytes` so FR-11 holds end-to-end.
  - RED: `tests/ci/unit/export/svd/` tests: module instance base addresses in bytes,
    register `addressOffset` in bytes (resolved address minus module base), register size in
    bits, field `bitOffset`/`bitWidth` from `field._element.bit_map.destination_intervals`,
    for a field at a non-zero offset and a full-width field; a `None` instance start address raises `ConfigurationError` naming the module and instance index (FR-11; never defaults to 0); name/description accessors and a `mode` accessor on the `Register` view returning the enum's string `.value` (the FR-6 `element["description"]` fallback lives in the view, not the generator). Create `tests/ci/unit/export/svd/` with `__init__.py`.
  - GREEN: add `RegisterMap`/`Module`/`Register`/`Field` view subclasses under
    `registermap/export/svd/elements/`.

## SVD generator

- [x] **TASK 4a** — peripheral skeleton and naming (FR-1, FR-10). Own red-green-review cycle;
  tests in `tests/ci/unit/export/svd/test_register_map.py`, code in
  `registermap/export/svd/register_map.py` (`Output(OutputBase).generate`) and `options.py`.
  - RED: the document root is `<device>` containing a `<peripherals>` container (asserts the container
    exists, not that `<device>` has no other children; this task creates it; TASK 6 later fills `<device>` metadata); one `<peripheral>` per module instance
    with `name`, `description` and `baseAddress`; naming (FR-10): a 1-instance module emits the
    plain name, a 3-instance module emits `<name>0`..`<name>2`, and all peripheral names are
    unique; a module with an empty description emits no `<description>` element.
  - GREEN: skeleton and naming.
  - Divergence: shared-code touch: added `RegisterMapModulesIndirection.__iter__` to `registermap/export/base/register_map.py` (typing-only, so mypy accepts a plain `for` over `modules`); C/C++/Rust harnesses were run and pass. `baseAddress` is emitted as a `hex()` string (e.g. `0x2000`), not decimal; the test parses with base autodetection. Added an FR-10 collision check raising `ConfigurationError` (naming the colliding peripheral name) before any file is written; the spec was previously silent on this, and e.g. module `a` with 2 instances plus module `a0` now raises rather than emitting duplicate `a0` peripherals. FR-11 test monkeypatches the core `Module.instance_base_addresses` property (a real map always resolves addresses). Non-8-bit memory unit truncation in `int(memory_unit_bits/8)` was accepted per design "Byte conversion" at the time; **superseded** by FR-12 (2026-10-12): byte-emitting exports reject `memory_unit_bits` not divisible by 8 with `ConfigurationError` (an intermediate `math.ceil` approach was reversed the same day).. `SvdOptions.generator` is unread until the CLI task. `generate` kept monolithic; helper split deferred to 4b/4d.

- [x] **TASK 4b** — registers (FR-2). Own cycle.
  - Use `Register.address_offset_bytes` / `size_bits` (TASK 3) for `addressOffset`/`size`, not the hex-string base `module_offset`.
  - RED: one `<register>` per register with `name`, `description`, `addressOffset`, `size`; a
    register with an empty description emits no `<description>` element.
  - GREEN: register emission.
  - Divergence: registers are emitted inside a `<registers>` container per peripheral (standard SVD; the original design did not name one, design.md "Register emission" and requirements FR-2 now do). `addressOffset` is emitted as `hex()` like `baseAddress`; `size` is decimal bits. `_add_registers` is extracted as a module-level helper in `export/svd/register_map.py`. The loop is an index loop, not direct iteration: mypy rejects `for register in module.registers` because `ModuleRegistersIndirection` has no `__iter__`, and the fix was not made in `export/base` (no shared-code touch). Registers were emitted in core insertion order at this step; sorting by address landed in 4d.

- [x] **TASK 4c** — register access (FR-3). Own cycle.
  - RED: `access` for `ro`, `rw`, `wo`, and `w1c`/`w0c` -> `write-only` (user-confirmed, TODO
    comment in code).
  - GREEN: mode mapping.
  - Divergence: access is emitted as an `<access>` child element after `<size>` (not an attribute); the mapping is a module-level dict `_SVD_ACCESS_BY_MODE` in `export/svd/register_map.py`; an unknown mode would raise `KeyError` (core restricts to the five modes); `w1c`/`w0c` -> `write-only` with a `# TODO` for `modifiedWriteValues`; no shared-code touch.

- [x] **TASK 4d** — ordering (FR-7). Own cycle.
  - RED: modules and registers constructed out of address order are emitted in ascending
    resolved-address order; a multi-instance module emits instances ascending; equal addresses
    tie-break by module name then instance index.
  - GREEN: sorting.
  - Divergence: instances are collected for all modules first, then sorted by the key tuple `(address, name, index)` before any `<peripheral>` is emitted, so FR-11 (unresolved address raises) fires before any comparison. Registers are sorted by `address_offset_bytes` (stable, no tie-break needed). Tests stub `instance_base_addresses` / `module_offset` via `monkeypatch` because core insertion order can never produce out-of-order addresses (a fixed address lower than the previous element raises `ConstraintError`). The FR-10 collision check now runs in sorted order, so which colliding module is named in the message may differ from before. No shared-code touch (`export/base` untouched).

- [x] **TASK 5** — fields and escaping (FR-4, FR-5, FR-8).
  - RED: tests: one `<field>` per field with `name`, `description`, `bitOffset`, `bitWidth`;
    a single full-width field is still emitted (FR-5); names/descriptions containing `&`, `<`,
    `>` produce well-formed XML that parses back to the original text; a field with an empty
    description emits no `<description>` element.
  - GREEN: extend the generator.
  - Divergence: fields are emitted inside a `<fields>` container per register, after `<access>` (standard SVD; design.md did not name one). `_add_fields` is a module-level helper in `export/svd/register_map.py`, using an index loop (no `__iter__` on the fields indirection). Beyond the RED list, added two review-driven behaviours with their own tests: fields sorted ascending by `bitOffset` (consistent with 4d) and no `<fields>` element for a zero-field register (SVD schema needs at least one `<field>`). `bitOffset`/`bitWidth` are decimal strings. Escaping is delegated to ElementTree and tested for `&`, `<`, `>` in module/register/field names and descriptions. Follow-up (user decision 2026-10-12, FR-8): a `_text` helper in `export/svd/register_map.py` validates every emitted module/register/field `name` and `description`; XML-illegal characters (outside `#x9|#xA|#x20-#xD7FF|#xE000-#xFFFD|#x10000-#x10FFFF`) and `\r` raise `ConfigurationError` naming kind/name and `repr` of the character, before the file is written. `&`, `<`, `>`, `\t`, `\n` still pass. No shared-code touch; C/C++/Rust harnesses not run. `test_register_access_maps_mode` tag-list expectation gained `fields`.

- [x] **TASK 6** — `<device>` metadata.
  - RED: test pinning that `<device>` contains a `<version>` element with empty text even when
    `RegisterMap.description` is non-empty (no fallback, no `"1"`; user decision), `width` 32,
    and an XML TODO comment inside `<device>` for future device-level hooks (asserted on the in-memory tree or via `XMLParser(target=TreeBuilder(insert_comments=True))`; default `ET.parse` drops comments).
  - GREEN: extend the generator.
  - Divergence: `<device>` previously emitted only `<peripherals>`; `<version>` (empty, no text), `<width>` (`"32"` inline literal) and the `ET.Comment("TODO: device-level hooks (version, width, ...)")` were all new in this task, emitted in that order before `<peripherals>`. Tests use `_generate(..., insert_comments=True)` (parser with `TreeBuilder(insert_comments=True)`). `<device>` still lacks `name`, `description`, `addressUnitBits` (SVD schema-required; reviewer note, not in 014 scope as written). No shared-code touch; C/C++/Rust harnesses not run.

## CLI registration

- [x] **TASK 7** `[HARNESS]` — `svd` language target.
  - RED: unit tests: `SvdArgumentParser` accepts `svd <output>` and yields `SvdOptions`
    (`generator`, `output`); `exporters["svd"]` exists; `--help` lists `svd`; the
    options object carries the output directory (end-to-end file writing is covered in TASK 8).
  - GREEN: `registermap/export/svd/arguments.py`, `__init__.py`, plus the `exporters.py` and
    `arguments.py` `languages` entries.
  - Divergence: `SvdArgumentParser` (full type annotations, unlike rust) lives in `export/svd/arguments.py` and is re-exported with `Output` from `export/svd/__init__.py`. `SvdOptions.generator` annotation changed `str | None` -> `type | None` (it holds the `Output` class; needed for mypy). `output` help text is "Existing directory to place the generated files." because `OutputBase` raises `RuntimeError` for a missing directory (rust's help text claiming "Created if not present" is wrong; left untouched). Unit, integration, ruff, mypy and C/C++/Rust/YAML harnesses all green; no svd harness until TASK 9.

## Integration and harness

- [x] **TASK 8** — integration tests, `tests/ci/integration/test_svd_export.py`.
  - Tests: (a) end-to-end build-map -> `export-map -n <name> ... svd` -> output file is `<output>/<name>.svd` -> parse with `ElementTree` -> verify
    structure, peripheral count equals instance count, register `access` values, empty
    `<version>`; (b) constraints round-trip:
    map with `FixedAddress` and `AlignmentMemoryUnits`, save to YAML, reload, export, and assert
    emitted `baseAddress`/`addressOffset` equal the original map's resolved values. These are characterization/regression tests
    written after the code they cover (all units exist by TASK 7), not RED-first tests; a
    failure here means fix the code or fix the test, and any production-code fix found here must
    first get its own failing unit test (bugfix regression-test rule). FR-7 is already covered in TASK 4d.
  - Fix whatever the tests expose.
  - Divergence: 6 tests in `tests/ci/integration/test_svd_export.py`, all passed first run; no production-code change (harnesses not required). All 6 tests export via `exporter.main` after `save()` to YAML. `width` 32 is pinned only at unit level (`test_width_element_is_32`), not in the integration tests. Constraints fixture uses single-instance FixedAddress (0x1000) and AlignmentMemoryUnits (0x40). Found at the time: setting `module["instances"] = N` before any `add_register` raised `TypeError` in `Module.review_size_change` (module end_address None). Since fixed outside 014 by 84feaa9 / dc92921 (no longer reproduces); the 6 tests grew to 7 with 84feaa9's `TestSvdInstanceBaseAddresses`.

- [x] **TASK 9** `[HARNESS]` — `tests/ci/export/svd/` harness.
  - RED: `Makefile` (`all: clean export check`, mirroring `tests/ci/export/rust/Makefile`; exports with `-n myRegisterMap`, so output and expected file are `myRegisterMap.svd`)
    and a check script comparing parsed output against a not-yet-existing expected `.svd`, so
    `make -C tests/ci/export/svd all` fails.
  - GREEN: add the expected `.svd` (for `tests/ci/export/yaml/test-export.yml`, hand-reviewed
    against the register map, not just pasted from tool output; the check script compares
    elements and ignores comments) so it passes. Add an
    `svd-exporter-tests` job to `.gitlab-ci.yml` modelled on `yaml-exporter-tests` (CPP image). The svd
    harness gate applies only after GREEN (RED fails by design).
  - Divergence: harness builds into `output/` (git-ignored via `tests/ci/export/svd/.gitignore`); `check_svd.py` does a structural `ElementTree` comparison (comments ignored) of `output/myRegisterMap.svd` against the hand-reviewed `expected-myRegisterMap.svd` (leading XML comment notes provenance); the `svd-exporter-tests` CI job reuses `${CPP_IMAGE_PATH}` (Python + make; `uv` comes from the inherited base image) and no other `.gitlab-ci.yml` list enumerates exporter jobs, so none needed updating. Harness gate: c, cpp, rust, yaml and svd harnesses all rc=0 after GREEN; unit (1195), integration (99), ruff, mypy clean. The svd `clean` leaves `../yaml/test-export.yml` alone (shared with the yaml harness; regenerated each export, git-ignored).

## Wrap-up

- [x] **TASK 10** — docs: update `docs/*.rst` and the `export-map` help text for the `svd`
  target; note the `instance_base_addresses` addition; update `AGENTS.md` (export targets C/C++/Rust -> add SVD, the "all three harnesses" rule, and the harness list).
  - Added after TASK 7 audit: fix the false "Created if not present." claim (`OutputBase` raises `RuntimeError` for a missing dir) in `registermap/export/rust/arguments.py` and `docs/exporter.rst:107` (bugfix: needs a regression test per the project rule if the help text is pinned; else docs-only); fix the copy-paste `registermap_file` help in `registermap/export/arguments.py:60-63` ("Append to an existing distribution package..."); update `docs/exporter.rst:11` and `AGENTS.md` lines naming C/C++/Rust only (~19, ~203, ~268); add a one-line "superseded by 014 (svd)" note to `specs/system/003-export-pipeline/{requirements,design}.md` where they say only c/c++/rust are registered.
  - Divergence: the task premise that only Rust had the false "Created if not present." claim was wrong; C, C++ and Rust all had it. `OutputBase.__init__` raises `RuntimeError` for a missing top-level output dir (verified by running `export-map`); subdirectories beneath it are created. So the `output` help text for c, cpp, rust and svd is now "Existing directory to place the generated files.", and `docs/exporter.rst` C/C++ and Rust rows are corrected to match. The `registermap_file` help is now "Path to the YAML register map file to export.". Regression tests are `TestArgumentHelpText` in `tests/ci/unit/export/test_arguments.py` (c, c++, rust, svd, and `registermap_file`). Superseded/extended notes are added to `specs/system/003-export-pipeline/{requirements,design}.md`. `docs/exporter.rst` SVD section notes that top-level `--license-file` is accepted but ignored for svd (`svd/register_map.py` `Output.generate` never reads `license_text_lines`). Harness gate: c, cpp, rust, yaml and svd harnesses all rc=0 after the `export/arguments.py` edit; unit (1298+) and integration pass; ruff and mypy clean.

- [x] **TASK 11** `[HARNESS]` — `ruff format` / `ruff check --fix` / `mypy registermap`; coverage floor
  (`pytest --cov=registermap --cov-report=term-missing tests/ci/unit`, >= 90%); full harness
  gate above (c, cpp, rust, yaml, svd); `doc-consistency-adversary` pass.
  - Result: ruff format/check and mypy clean; unit 1202 pass at 95.89% coverage (floor 90%); integration 99 pass; c, cpp, rust, yaml, svd harnesses all rc=0. `doc-consistency-adversary` found C/C++-only routing text in the agent/skill files and `specs/system/003-export-pipeline/requirements.md` (usage line, goal 1); fixed (`export-test-writer`, `tdd-orchestrator`, `sdd-spec-reviewer`, `cleanliness-reviewer`, `integration-test-writer`). Docs-only, so no harness re-run needed. Deferred as pre-existing/not 014: `AGENTS.md:182` `to_yaml_data` claim, `AGENTS.md:262` camelCase wording, dead `mcal` entry in `.claude/settings.local.json`.
