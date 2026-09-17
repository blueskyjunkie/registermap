# Design: CMSIS-SVD Export

Status: Approved
Implements: `requirements.md` in this directory

## Summary

Add `svd` as the fourth `export-map` language target (after `c`/`c++`/`rust`), following the exact same `LanguageParser`/`OutputInterface` contract (`[003-export-pipeline]`). SVD export builds an `xml.etree.ElementTree` document directly and writes it — XML escaping is handled by the stdlib writer, avoiding Jinja2's pitfalls for free-text fields. It reuses `export/base/*` view classes (`RegisterMapBase`, `ModuleBase`, `RegisterBase`, `FieldBase`) to read resolved values from the domain model.

No new runtime dependency: `xml.etree.ElementTree` is stdlib.

This lives under `export/svd/`, a peer of `export/c/`/`export/cpp/` (not a shared top-level package), since export has no need for SVD's parsing/validation machinery (`015-cmsis-svd-import`) — it only writes from an already-valid model.

## Affected components

| Component | Change |
|---|---|
| `registermap/export/svd/output.py` | New. `Output(OutputBase)` implementing `OutputInterface.generate`: builds the `ElementTree` document from view classes and writes it (FR-1–FR-6). |
| `registermap/export/svd/arguments.py` | New. `SvdArgumentParser(LanguageParser)`, registered as `"svd"` in `exporters` dict (same shape as C/C++). |
| `registermap/export/exporters.py` | Add `"svd": SvdArgumentParser` to `exporters` dict; enables CLI invocation (`export-map ... svd output_dir/`). |
| `registermap/export/arguments.py` | Add `"svd"` to `languages` list (cosmetic help text). |
| `registermap/core/elements/module/_module.py` | Added `Module.instance_base_addresses` property exposing all instance addresses for multi-instance walking. |
| `registermap/export/base/module.py` | Added abstract method `instance_base_addresses` to `ModuleBase`. |
| `registermap/export/c/elements/module.py` | Implemented `instance_base_addresses`. |
| `registermap/export/cpp/elements/module.py` | Implemented `instance_base_addresses`. |
| `tests/ci/unit/export/svd/` | New directory with unit tests for domain-model-to-XML mapping. |
| `tests/ci/integration/` | Integration test(s) for full-map SVD generation end-to-end. |

## Domain model changes

None in `core/io_model/`. Export only reads the existing domain model through view classes; no new persistent state.

One implementation detail: FR-6 states export reads via view class properties. For free-text description fields, the view classes do not expose description — we read `element["description"]` directly from underlying storage where no wrapper exists. This fallback is documented here and explicitly in design.md so FR-6's "read resolved values" principle holds for all computed attributes (addresses/sizes) while acknowledging the one-place fallback.

## Constraint interactions

None directly. Addresses/sizes are already resolved via `ConstraintTable`/`Observable` propagation; export reads them off view class properties exactly as `c`/`c++` do.

## API surface

### CLI

`export-map mymap.yaml svd output_dir/` writes `output_dir/mymap.svd`. No new Python API beyond the existing CLI entry point (`registermap/exporter.py`).

No YAML schema change (Non-functional requirements).

### Device metadata

CMSIS-SVD's `<device>` element requires `version`/`width` attributes. These don't exist in `registermap`'s domain model:

- **Device version**: if `RegisterMap.description` is non-empty, use that (trimmed); otherwise emit `"1"` as a placeholder.
- **Device width**: hardcoded to 32 bits as a reasonable default; future enhancement will read device-specific metadata.

These are emitted with a TODO comment for eventual device-level configuration hooks. Strict tooling may reject files without real values — this is a known limitation until import/export both exist and can exchange schema version information between tools.

## Alternatives considered

- **Shared `registermap/svd/` package**: original combined `[007]` design placed both import (validation, default-inheritance resolution) and export (writing) under one top-level package. Rejected for export: no SVD-shaped data to parse, so only the name would be shared; keeping export at `export/svd/` matches peer-language organization (`export/c`/`export/cpp`) and minimizes blast radius.
- **Jinja2 template rendering**: following `c`/`c++`'s `TemplateBase` pattern was considered but rejected for correctness reasons: XML escaping in free-text fields (descriptions often contain ampersands, less-than signs) is easy to miss in templates. Using `ElementTree`'s built-in writer handles this automatically; it's a strength of that API here.
- **Emitting no `<device>` element at all**: the original combined spec didn't address device-level metadata since it assumed a different SVD shape. Real CMSIS-SVD files always have a `<device>` container with `version`/`width`. Emitting one with placeholders keeps output valid XML that tooling can parse; importing side (`015`) will need to accept these same placeholders or warn on real values it sees.
- **Multi-instance peripheral emission**: originally planned to emit one `<peripheral>` per module instance but blocked by domain model limitation (only instance 0 accessible publicly). Two paths considered: (a) v1 exports only instance 0 with note that instance iteration requires future core change, or (b) add new public property now so all exporters benefit. V2 path chosen (`Module.instance_base_addresses` added to core module); documented as the enhancement in design.md's Export impact section.

## Export impact

Added `Module.instance_base_addresses` property exposes all instance addresses for multi-instance walking; this extends core/elements/module/_module.py (needed public API that other exporters can use too). Reuse of view classes otherwise unchanged means this inherits constitution §9: all attributes read via view class properties where available.

Field bit ranges come from `field._element.bit_map.destination_intervals.values()` — the BitMap docstring clarifies a field-as-source maps to multiple registers (destinations), so destination intervals give register-relative positions needed for SVD `<field bitOffset>`. See Rust exporter precedent in `registermap/export/rust/elements/field.py:49-54` and `registermap/core/bits/_bitmap.py:120-123`.

Mode mapping uses `core/io_model/_register.py`'s Mode enum (`ro`, `rw`, `wo`, `w1c`, `w0c`) exposed through view classes; `w1c`/`w0c` map to `write-only` with a TODO for future `modifiedWriteValues` support.

## Test plan

### Unit tests (`tests/ci/unit/export/svd/test_output.py`)

- Peripheral: `baseAddress` from module address (converted to bytes), `name`/`description`, and multiple instances emit separate elements in ascending address order using `instance_base_addresses`.
- Register: `addressOffset` via existing `module_offset` helper, `size` in bits; all 5 Mode values map correctly.
- Field: `bitOffset` from `field._element.bit_map.destination_intervals.values()`, `bitWidth` from the same source; XML-unsafe characters in description escape correctly.
- Ordering: `<peripheral>` and `<register>` elements emitted in ascending resolved address regardless of construction order.

### Integration tests (`tests/ci/integration/test_svd_export.py`)

- End-to-end: build a map with modules/registers/fields, run `export-map ... svd`, parse resulting `.svd` with ElementTree, verify structure (device version/width placeholders, peripheral count matches instances, register access values).
- Constraints roundtrip: use constraints to change addresses before export; confirm emitted values reflect resolved state.

### Export harness tests (`tests/ci/export/svd`)

Reference harness tests for generated SVD against expected schema-compliant output. Mirror existing C/C++ harness in `tests/ci/export/` once the exporter is in place.

Round-trip (SVD→registermap→SVD) deferred to `015-cmsis-svd-import` test plan — export only, no roundtrip acceptance criterion until both directions exist.

## Design decisions vs open questions

- **Device version/width approach**: emit placeholders with notes, pending future enhancement.
- **Byte conversion**: assumes memory units align to 8 bits; this is a domain model assumption per `core/memory/_configuration.py`, not specific to SVD. Any configuration violating this already misbehaves for export in general (C/C++ output would need similar fixes).

## Remaining risks

- If real ARM tooling rejects placeholder values for `version`/`width`, the feature needs device-level metadata hooks — ideally import/export exchange schema versions so tools can request additional fields. Until then, users should document their register map's bus width separately and hope vendor tooling is lenient.

(End of file - total 102 lines)