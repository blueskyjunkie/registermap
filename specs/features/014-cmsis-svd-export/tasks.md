# Tasks: CMSIS-SVD Export

Implements: `design.md` in this directory

- [ ] **TASK 0.0** — `registermap/export/svd/output.py`: write the SVD generator implementing `OutputInterface.generate`. Build `ElementTree` document with `<device><version><width>`, one `<peripheral>` per module instance (each uses its own resolved `.base_address`), one `<register>` per register using `RegisterBase.module_offset`, one `<field>` per field using `field._element.bit_map.destination_intervals.values()`. Emit `<register access>` from Mode enum (`ro`→read-only, `rw`→read-write, `wo`→write-only, `w1c`/`w0c`→write-only via conservative approximation). Handle XML escaping per FR-8. Add module-instance iteration logic; read description via `element["description"]` for fields where view class doesn't expose it (FR-6 fallback documented in design.md).

- [ ] **TASK 0.1** — `registermap/export/svd/arguments.py`: write `SvdArgumentParser(LanguageParser)` with same CLI shape as C/C++ (`output` positional + standard flags like `-o`, `--help`). Register under `"svd"` key.

- [ ] **TASK 0.2** — `registermap/export/exporters.py`: add `"svd": SvdArgumentParser` to `exporters` dict.

- [ ] **TASK 0.3** — `registermap/export/arguments.py`: add `"svd"` to `languages` list (cosmetic help text).

- [ ] **TASK 1.0** — unit tests in `tests/ci/unit/export/svd/test_output.py`: test all FR-1–FR-8 scenarios including Mode enum values, bitOffset via destination_intervals, instance iteration, and XML escaping.

- [ ] **TASK 2.0** — integration tests in `tests/ci/integration/test_svd_export.py`: end-to-end export + ElementTree parse verification; one test with modules out of address order to confirm FR-7 ordering.

- [ ] **TASK 3.0** — run `ruff format` / `ruff check --fix` / `mypy`. Confirm coverage floor maintained across full unit suite.

(End of file - total 18 lines)
