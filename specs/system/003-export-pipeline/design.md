# Design: Export Pipeline

Status: Approved (retroactive)
Implements: `requirements.md` in this directory

## Summary

`export-map` loads a YAML register map into the normal domain model
([[001-domain-model-and-propagation]]), picks a language generator, wraps the domain objects
in language-agnostic "view" classes that adapt them to what templates need, and renders
per-language Jinja2 templates to disk. C++ export reuses C's shared logic since it's a
strict superset.

## Affected components

| Component | Role |
|---|---|
| `registermap/exporter.py` | Entry point (`entry`) — loads YAML, dispatches to the selected generator |
| `registermap/export/arguments.py` | `MainParser` — top-level CLI arg parsing, language subcommands |
| `registermap/export/exporters.py` | `exporters` dict — language name → `CArgumentParser`/`CppArgumentParser`/`RustArgumentParser`/`SvdArgumentParser` (`c`, `c++`, `rust`, `svd`) |
| `registermap/export/base/*` | `RegisterMapBase`, `ModuleBase` (`module.py`), `RegisterBase` (`register.py`), `FieldBase` (`field.py`), `MemoryBase` (`memory.py`), `TemplateBase` (`template.py`) — language-agnostic view/render layer |
| `registermap/export/c/`, `registermap/export/cpp/` | Language-specific `elements/`, `output/`, and Jinja2 templates |
| `registermap/export/common_cpp_c/` | Shared output logic between C and C++ (macros, memory, module rendering) |
| `registermap/export/rust/` | Rust-specific `elements/`, `output/`, and Jinja2 templates — one-file-per-artifact output, not built on `common_cpp_c` |
| `registermap/export/svd/` | CMSIS-SVD (XML) generator: `elements/` numeric byte-valued views, `register_map.py` XML writer, `arguments.py`/`options.py`; no Jinja2 templates, output is a single `<name>.svd` (added by 014-cmsis-svd-export) |
| `registermap/export/io/yaml/` | YAML load/save/parameter parsing used both for map loading and constraint YAML import/export |
| `tests/ci/export/c/`, `tests/ci/export/cpp/`, `tests/ci/export/rust/` | Reference compilation/test harnesses exercising generated output |
| `tests/ci/export/svd/` | SVD harness: exports `../yaml/test-export.yml`, parses the XML and compares against a checked-in expected `.svd` |
| `tests/ci/export/yaml/` | YAML round-trip/export harness; not a language target (YAML is the input format, not an `exporters` entry) |

## Domain model changes

None — the exporter only reads resolved state; see constitution.md §9.

## Rendering pipeline

1. `exporter.py:entry` parses CLI args via `MainParser` (`export/arguments.py`), which builds
   one `ArgumentParser` subcommand per registered language from `exporters.py`'s `exporters`
   dict (`{"c++": CppArgumentParser, "c": CArgumentParser, "rust": RustArgumentParser, "svd": SvdArgumentParser}`).
2. The YAML file is loaded into a `RegisterMap` (`export/io/yaml/stream.py:load`), going
   through the same domain model as any other load — addresses/sizes are already resolved by
   the time export starts.
3. The selected generator wraps the loaded `RegisterMap`/`Module`/`Register`/`Field` in
   `export/base/*` view classes (`RegisterMapBase`, `ModuleBase`, `RegisterBase`,
   `FieldBase`), which adapt the domain model's `__core_data`-style access into the flatter shape
   templates consume (e.g. resolved address/size as plain template-friendly attributes).
4. `TemplateBase` (`export/base/template.py:31`) builds a `jinja2.Environment` using
   `jinja2.PackageLoader` to load templates from the language-specific package
   (`export/c/`/`export/cpp/`/`export/rust/`), and renders each output file. The `svd` generator does not use `TemplateBase`: it builds the XML tree directly and writes one `.svd` file.
5. Language-specific `output/` classes drive which templates get rendered to which paths under
   the output directory, following the default (or `--include-prefix`-adjusted) tree
   documented in `docs/exporter.rst`.

C++ output classes/templates in `export/cpp/` reuse `export/common_cpp_c/` for logic shared with
C (memory rendering, macro generation, module structure) rather than re-implementing it, per
FR-7.

## Constraint interactions

None directly — by the time export runs, constraints have already been applied as part of
normal domain-model derivation ([[002-constraints]]); the exporter sees only resolved values.

## API surface

CLI: `export-map <registermapFile> [options] <c|c++|rust|svd> [language options]` —
`--registermap-name`, `--pack`, `--include-prefix` per `docs/exporter.rst`. No YAML format
changes are introduced by export itself (it's read-only with respect to the source YAML).

## Alternatives considered

**Having each language's templates independently query domain-model addresses/sizes at
render time** (skipping the `export/base/*` view layer) was not chosen: it would spread
address/size access logic across every template instead of one adapter layer, and would risk
templates each computing slightly different derived values (e.g. off-target span) instead of
sharing one implementation — directly the risk constitution.md §9 is written to prevent.

## Export impact

N/A — this spec *is* the export pipeline.

## Test plan

`tests/ci/unit/export/` (formerly noted as `export/base/tests`, `export/c/tests`,
`export/cpp/tests`, `export/tests` alongside the package) covers view classes and rendering
logic. End-to-end correctness against a real toolchain is covered by `make -C tests/ci/export/{c,cpp,rust,svd,yaml}
all`, run in CI as `c-exporter-tests`/`cpp-exporter-tests`/`rust-exporter-tests`/`svd-exporter-tests`/`yaml-exporter-tests`
against a packaged wheel — this is the acceptance-level check that generated output actually
compiles and behaves correctly on/off target.

## Open questions / risks

None outstanding.