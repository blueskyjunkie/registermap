# Tasks: AUTOSAR Platform Types Option for the C Exporter

Status: Approved
Implements: `design.md` in this directory

Every production-code task is test-first (red → green) and one slice. Task 1 must land
**before any production change**: it captures the default-path output the rest of the spec
must not alter (FR-2).

- [x] 0. AUTOSAR Platform Types SWS (R23-11) read from
      `specs/AUTOSAR_CP_SWS_PlatformTypes_R23-11.txt`; findings recorded in
      `requirements.md` Research notes (Goal 3 verified; `uint64` correction to release
      4.1.2; bit-0 = LSB / `CPU_BIT_ORDER` implication). Docs task 22 depends on it.
- [ ] 1. Capture pre-change default output. Add the fixture register map
      (`tests/ci/export/c/fixture/`) with **two modules**: module A has 8/16/32-bit registers
      and a naturally aligned 64-bit register (asserted `--pack 1` and unpacked); module B has
      a 64-bit register at a non-8-aligned offset (asserted `--pack 1` only). Together they
      cover a register gap, an empty module, a reserved/unnamed interval, a field at a
      non-zero bit, and a field at bit ≥ 32 in a 64-bit register. With the **unmodified**
      exporter, export it with `--pack 1 --include-prefix some/path` and with no options and
      check the results in under `tests/ci/export/c/golden/stdint/`. Add a Python regression
      test (`tests/ci/unit/export/c/test_c_default_golden.py`) comparing byte-for-byte; it must
      pass on the unmodified tree.
- [ ] 2. `COptions.platform_types` defaulting to `"stdint"` and `--platform-types
      {stdint,autosar}` on `CArgumentParser` (default `stdint`; `bogus` rejected by argparse;
      `acquire_options` sets it; `export-map c --help` lists it). Tests first in
      `tests/ci/unit/export/c/test_c_argument_parser.py`.
- [ ] 3. `export/common_cpp_c/platform_types.py`: `AUTOSAR_UNSIGNED_TYPES`,
      `least_width_type`, `field_mask_shift` (incl. bit ≥ 32 and 64-bit full-width mask).
      Tests in `tests/ci/unit/export/common_cpp_c/test_platform_types.py`.
- [ ] 4. `AutosarMemory(MemoryBase)` in `export/c/elements/autosar.py` (`size_type` for
      8/16/24/32/64-bit units; `alignment` attribute). Tests in
      `tests/ci/unit/export/c/elements/test_autosar.py`.
- [ ] 5. `AutosarField(FieldBase)` + `AutosarRegister(RegisterBase)`: `storage_bits`,
      `storage_type`, named-only `fields` as duck-typed dicts with `shift`/`mask` from each
      field's own destination interval `.value`, ordered by LSB; reserved intervals absent;
      field-less register yields no fields. Tests in `test_autosar.py` (field not at bit 0,
      field at bit ≥ 32).
- [ ] 6. `AutosarRegisterMap(RegisterMapBase)` + `C_AUTOSAR_TYPE_CONFIGURATION` (keys exactly
      `field`, `memory`, `module`, `register`; `module` = existing `c` `Module`). Test in
      `test_autosar.py` builds the view from the fixture.
- [ ] 7. `validate_autosar` slice A (`export/c/output/identifiers.py`, tests in
      `tests/ci/unit/export/c/output/test_identifiers.py`): register `size_bits` ∈
      {8,16,32,64} (24- and 128-bit → `RuntimeError` naming the register, read before
      `storage_type`, never `KeyError`); `memory_unit_bits` ≤ 64; every field has exactly one
      destination interval.
- [ ] 8. `validate_autosar` slice B: ASCII identifier validity of registermap/module/register/
      field names (`my-map`, non-ASCII). Tests in `test_identifiers.py`.
- [ ] 9. `validate_autosar` slice C: macro-namespace collisions (`…_MASK`/`…_SHIFT`, include
      guards incl. a module named `memory`, `OPEN/CLOSE_EXTERN_C`; `Ctrl`/`CTRL`;
      `a_b`+`c` vs `a`+`b_c`), error names both offenders. Tests in `test_identifiers.py`.
- [ ] 10. `validate_autosar` slice D: struct-tag collisions (`<regmap>_<module>_<register>_t`,
       `<regmap>_<module>_t`, `<regmap>_t`, `<regmap>_MemorySpace_t`) and struct-member
       collisions (`gap_<register>`). Tests in `test_identifiers.py`.
- [ ] 11. Output-class plumbing: optional `configuration=` argument on
       `c/output/{module,memory,macro,register_map}.py` plus `AUTOSAR_*_TEMPLATE_CONFIGURATION`
       dicts (autosar macro list is `extern.h` only; template names point at the files added
       in tasks 13–15). Defaults reproduce today's dicts; task-1 golden regression must still
       pass. Tests in `tests/ci/unit/export/c/output/`.
- [ ] 12. `export/c/platform_types.py` wiring: name → registermap view class + the four
       configuration dicts for `stdint` (existing `RegisterMap`) and `autosar`
       (`AutosarRegisterMap`). Unit test per entry.
- [ ] 13. `memory_autosar_template.h` (`Platform_Types.h`, `uint32` span, `OFF_TARGET_MEMORY`
       block), cross-reference comment in both memory templates, fork-drift test asserting
       the shared structural lines match. Render test via `MemoryTemplates` with the autosar
       configuration: no `stdint` strings.
- [ ] 14. `module_autosar_template.h`: wrapper struct, `#define` mask/shift (literal suffix by
       width, cast to platform type), `uint8` gaps, `#pragma pack` only when `--pack` given.
       Render tests via `ModuleTemplates` with the autosar configuration for 8/16/32/64-bit
       registers, no bit-field `:` declarations, no pragma when alignment unset.
- [ ] 15. `registermap_autosar_template.h`: as `registermap_template.h` with the conditional
       pragma pair; `registermap_template.c` reused. Render test via `RegisterMapTemplates`
       with the autosar configuration: no `#pragma pack` when alignment unset.
- [ ] 16. `Output.generate`: select platform wiring (task 12), build the view, run
       `validate_autosar`, **then** `__create_directories` (method and imported names kept).
       Tests in `tests/ci/unit/export/c/test_c_register_map_output.py`: autosar output file
       set (no `assert.h`); validation failure leaves a real temp output directory empty
       (unpatched `__create_directories`); `stdint` path performs no validation (colliding
       map still exports); the generated module header uses the autosar register view (proves
       `AutosarRegisterMap` reaches the module template); with `--pack` unset no `#pragma
       pack` in any autosar file.
- [ ] 17. Output content tests (same file): no `<stdint.h>`, no other C integer type names in
       type position, every constant starts with the upper-cased registermap name,
       `allocated_memory_span` `uint32`, `gap_*` `uint8`; FR-8: with a non-default
       `--registermap-name`, `--pack` and `--include-prefix`, pragma/include/prefix structure
       equals the `stdint` output.
- [ ] 18. Packaging test: the three new templates load via `PackageLoader`, and are present in
       a built wheel (`uv build`; CI harnesses run against the wheel).
- [ ] 19. Harness (a): Python test (`tests/ci/unit/export/c/test_fixture_expected_values.py`)
       asserting the hand-written fixture expected values (offsets for every register size,
       masks, shifts) equal what the domain model resolves for the fixture YAML.
- [ ] 20. Harness (b): stand-in `tests/ci/export/c/standin/Platform_Types.h`; hand-written C99
       translation unit with independent expected `offsetof`/`sizeof`/mask/shift values for
       every register size (negative-array-size typedefs); Makefile target `autosar-c99`
       (`gcc -std=c99 -Wall -Wextra -pedantic -Werror`) run with `--pack 1` and with `--pack`
       unset (unpacked asserts only module A, per task 1).
- [ ] 21. Harness (c): check in `golden/autosar/` for both option sets and add a compare
       step. Harness (d): `autosar-tests` Catch/C++17 target with `-D OFF_TARGET_MEMORY`:
       write a field via mask/shift and read back, neighbours unchanged. Add `autosar-c99`
       and `autosar-tests` to the `c` Makefile's `all`.
- [ ] 22. `docs/exporter.rst`: `--platform-types`; the 8/16/32/64-bit register restriction;
       the registermap-name caller obligation (FR-5/FR-7); `--pack 1` recommendation; bit 0 =
       LSB, `CPU_BIT_ORDER` not consulted, MSB-first datasheets must be mapped by the user;
       `uint64` needs `Platform_Types.h` from AUTOSAR 4.1.2+; no `macro/assert.h` under
       `autosar`.
- [ ] 23. Update `AGENTS.md`: Commands section (new `autosar-*` targets in the C harness) and
       the export-pipeline architecture note (`--platform-types`, new
       `export/c/elements/autosar.py`, `common_cpp_c/platform_types.py`). Run
       `doc-consistency-adversary` over `AGENTS.md`, `docs/exporter.rst` and this spec.
- [ ] 24. Final gate: `uv run ruff format`, `uv run ruff check --fix`, `uv run mypy
       registermap`, `uv run pytest --cov=registermap --cov-report=term-missing tests/ci/unit`
       (≥ 90% floor), `uv run pytest tests/ci/integration`, and **all five harnesses together**
       (`make -C tests/ci/export/{c,cpp,rust,svd,yaml} all`) confirming `c++`, `rust`, `svd`,
       `yaml` and default `c` output are unchanged; `pre-commit run --all-files`.
