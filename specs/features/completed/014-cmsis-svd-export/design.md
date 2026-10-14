# Design: CMSIS-SVD Export

Status: Approved
Implements: `requirements.md` in this directory

## Summary

Add `svd` as the fourth `export-map` language target (after `c`/`c++`/`rust`), following the exact same `LanguageParser`/`OutputInterface` contract (`[003-export-pipeline]`). SVD export builds an `xml.etree.ElementTree` document directly and writes it — XML escaping is handled by the stdlib writer, avoiding Jinja2's pitfalls for free-text fields. Text the writer cannot represent faithfully (XML-illegal control characters, `\r`) is rejected up front with `ConfigurationError` (FR-8) by a `_text` validation helper applied to every emitted name/description. It reuses `export/base/*` view classes (`RegisterMapBase`, `ModuleBase`, `RegisterBase`, `FieldBase`) to read resolved values from the domain model.

No new runtime dependency: `xml.etree.ElementTree` is stdlib.

This lives under `export/svd/`, a peer of `export/c/`/`export/cpp/` (not a shared top-level package), since export has no need for SVD's parsing/validation machinery (`015-cmsis-svd-import`) — it only writes from an already-valid model.

## Affected components

| Component | Change |
|---|---|
| `registermap/core/elements/module/_module.py` | New `Module.instance_base_addresses` property (landed in TASK 1): returns `List[Optional[int]]` of every instance's `start_address` in memory units, in instance-index order (`None` means that instance's start address is not yet resolved), read from the private `self.__element` instance dict (the same source `base_address` reads for instance 0). |
| `registermap/export/base/module.py` | New **concrete** (non-abstract) `ModuleBase.instance_base_addresses` property returning `List[Optional[int]]` (`None` = start address not yet resolved) by delegating to `self._element.instance_base_addresses`. See "View-layer decision" below. |
| `registermap/export/c/elements/module.py`, `registermap/export/cpp/elements/module.py`, `registermap/export/rust/elements/module.py` | **No change** (they inherit the concrete property). `rust/elements/module.py` is named explicitly because an abstract method would have broken it at instantiation. |
| `registermap/export/svd/register_map.py` | New. `Output(OutputBase)` implementing `OutputInterface.generate`: builds the `ElementTree` document from view classes and writes it (FR-1-FR-11). File naming mirrors `export/rust/register_map.py`. |
| `registermap/export/svd/options.py` | New. `SvdOptions` (`generator`, `output`), mirroring `export/rust/options.py`. |
| `registermap/export/svd/arguments.py` | New. `SvdArgumentParser(LanguageParser)`, registered as `"svd"` (same shape as C/C++/Rust). |
| `registermap/export/svd/elements/` | New. Thin `RegisterMap`/`Memory`/`Module`/`Register`/`Field` view subclasses (`Memory` added in TASK 3 because the `RegisterMap` type configuration needs a memory entry) of the `export/base/*` classes (as `export/rust/elements/`) that add numeric, byte-converted accessors the SVD writer needs (`Memory` adds none, only a stub; see "Numeric accessors" below). |
| `registermap/export/exporters.py` | Add `"svd": SvdArgumentParser` to `exporters`. |
| `registermap/export/arguments.py` | Add `"svd"` to `languages` (help text). |
| `tests/ci/unit/core/elements/module/` | Unit test for `Module.instance_base_addresses`. |
| `registermap/export/base/register_map.py` | `RegisterMapModulesIndirection.__iter__` added in TASK 4a (typing-only; lets the SVD generator `for`-loop modules). Shared with C/C++/Rust; harnesses verified unchanged. |
| `tests/ci/unit/export/base/` | Unit test for `ModuleBase.instance_base_addresses` (the C/C++/Rust `Module` view checks live in `tests/ci/unit/export/{c,cpp,rust}/elements/test_*_module.py`). |
| `tests/ci/unit/export/svd/` | New directory: unit tests for domain-model-to-XML mapping, options and argument parsing. |
| `tests/ci/integration/test_svd_export.py` | End-to-end and constraints round-trip integration tests. |
| `docs/*.rst` | Document the `svd` target (TASK 10). |
| `.gitlab-ci.yml` | New `svd-exporter-tests` job (TASK 9); runs on `${CPP_IMAGE_PATH}` and follows the `yaml-exporter-tests` shape rather than `rust-exporter-tests`. |
| `tests/ci/export/svd/` | New harness (Makefile + expected `.svd` + parse/compare script), peer of `tests/ci/export/{c,cpp,rust,yaml}`. |

## View-layer decision: `instance_base_addresses` is concrete, not abstract

The `ModuleBase` view methods `address`/`offset` are abstract because they return language-formatted strings (`hex(...)`) that each exporter formats differently. `instance_base_addresses` is different: it returns plain memory-unit values (`int`, or `None` while a start address is unresolved) with no language formatting, so every exporter would implement the identical one-line delegation. Making it abstract would (a) break `registermap/export/rust/elements/module.py` (and any other `ModuleBase` subclass) at instantiation until each is edited, and (b) add three duplicate implementations for no behavioural gain. **Decision: concrete in `ModuleBase`; no C/C++/Rust edits.** Alternative rejected: abstract + per-language implementations (as the pre-amendment design said); it only fits if a language needed a different format, which none does. Constitution §9 holds: still a read of resolved core state, no recomputation.

## Numeric accessors for the SVD writer

Existing view properties (`address`, `offset`, `module_offset`) return hex *strings* in memory units, and `memory_unit_bytes` exists on `MemoryBase` and `RegisterBase`. SVD needs byte-valued integers (FR-1/FR-2) and bit sizes. The `export/svd/elements/` subclasses expose int-valued, byte-converted helpers (using the core element's `memory.memory_unit_bits`, or `RegisterBase.memory_unit_bytes` for registers) rather than re-parsing hex strings. They compute nothing new: they only convert units of already-resolved core values. Sorting for FR-7 sorts these resolved integers.

## Domain model changes

None in `core/io_model/`. Export only reads the existing domain model through view classes; no new persistent state.

One implementation detail: FR-6 states export reads via view class properties. For free-text description fields, the view classes do not expose description — we read `element["description"]` (modules, registers and fields all carry a `"description"` Parameter) directly from underlying storage where no wrapper exists. This fallback is documented here (the second fallback, `mode`, is described under "Export impact") so FR-6's "read resolved values" principle holds for all computed attributes (addresses/sizes) while acknowledging the one-place fallback.

## Constraint interactions

None directly. Addresses/sizes are already resolved via `ConstraintTable`/`Observable` propagation; export reads them off view class properties exactly as `c`/`c++` do.

## API surface

### CLI

`export-map -n mymap mymap.yaml svd output_dir/` writes `output_dir/mymap.svd`; the stem is the `--registermap-name` value (default `registermap`), not the YAML file name. No new Python API beyond the existing CLI entry point (`registermap/exporter.py`).

No YAML schema change (Non-functional requirements).

### Device metadata

Target schema: **CMSIS-SVD 1.3.9** (user decision, 2026-10-12). Import (`015`) inherits this version.

CMSIS-SVD's `<device>` element requires `version`/`width` child elements, and also `name`, `description` and `addressUnitBits`. 014 emits only `version`/`width`; `name`, `description` and `addressUnitBits` are not emitted (known gap, see TASK 6; verify the required set against the 1.3.9 XSD, which is not vendored). Values are byte-valued, so a consumer must assume `addressUnitBits` is 8. `version`/`width` don't exist in `registermap`'s domain model:

- **Device version**: left empty (user decision, 2026-10-07). The `<version>` element is emitted with no text; there is no `RegisterMap.description` fallback and no `"1"` placeholder. A unit test pins the empty value (TASK 6, FR-9).
- **Device width**: hardcoded to 32 bits as a reasonable default; future enhancement will read device-specific metadata.

An XML comment (`ElementTree.Comment`, `TODO: device-level hooks (version, width, ...)`) is emitted in `<device>` for both, so it is testable (tests inspect the in-memory tree, or parse with `XMLParser(target=TreeBuilder(insert_comments=True))`, since default `ET.parse` drops comments), marking them for eventual device-level configuration hooks. Strict tooling may reject an empty `version` — this is a known limitation until import/export both exist and can exchange schema version information between tools.

## Alternatives considered

- **Shared `registermap/svd/` package**: original combined `[007]` design placed both import (validation, default-inheritance resolution) and export (writing) under one top-level package. Rejected for export: no SVD-shaped data to parse, so only the name would be shared; keeping export at `export/svd/` matches peer-language organization (`export/c`/`export/cpp`) and minimizes blast radius.
- **Jinja2 template rendering**: following `c`/`c++`'s `TemplateBase` pattern was considered but rejected for correctness reasons: XML escaping in free-text fields (descriptions often contain ampersands, less-than signs) is easy to miss in templates. Using `ElementTree`'s built-in writer handles this automatically; it's a strength of that API here.
- **Emitting no `<device>` element at all**: the original combined spec didn't address device-level metadata since it assumed a different SVD shape. Real CMSIS-SVD files always have a `<device>` container with `version`/`width` (plus `name`, `description`, `addressUnitBits`). Emitting one with an empty version and default width keeps output valid XML that tooling can parse; importing side (`015`) will need to accept these same defaults or warn on real values it sees.
- **Multi-instance peripheral emission**: originally planned to emit one `<peripheral>` per module instance but blocked by domain model limitation (only instance 0 accessible publicly). Two paths considered: (a) v1 exports only instance 0 with note that instance iteration requires future core change, or (b) add new public property now so all exporters benefit. Path (b) chosen (`Module.instance_base_addresses` added to core module); see the "Export impact" section below. A YAML round trip of `instances > 1` is covered by fix MN11 (`specs/system/004-io-model-migration/`, `tests/ci/integration/test_yaml_io.py::TestMultiInstanceModuleRoundTrip`).
- **Abstract vs concrete `ModuleBase.instance_base_addresses`**: see "View-layer decision" above; concrete won.

## Export impact

`Module.instance_base_addresses` exposes all instance addresses for multi-instance walking; this extends core/elements/module/_module.py (public API other exporters can also use). It is surfaced to exporters through the concrete `ModuleBase.instance_base_addresses`. Reuse of view classes otherwise unchanged means this inherits constitution §9: all attributes read via view class properties where available. Because it is concrete, the C, C++ and Rust generated output is unaffected; this is verified by running the c, cpp and rust harnesses (below) rather than assumed.

Field bit ranges come from `field._element.bit_map.destination_intervals.values()` — the BitMap docstring clarifies a field-as-source maps to multiple registers (destinations), so destination intervals give register-relative positions needed for SVD `<field bitOffset>`. The Rust precedent asserts exactly one destination interval per field; SVD export makes the same single-destination assumption (documented on the SVD `Field` view). See Rust exporter precedent in `registermap/export/rust/elements/field.py:50-54` and `registermap/core/bits/_bitmap.py:113-114` (`destination_intervals`).

Mode mapping uses `core/io_model/_register.py`'s `Modes` enum (`ro`, `rw`, `wo`, `w1c`, `w0c`) read via `register_element["mode"]` (the base views have no `mode` property; this is a second direct-storage fallback alongside `description`, exposed as a `mode` accessor on the SVD `Register` view returning the enum's string `.value`); `w1c`/`w0c` map to `write-only` with a TODO for future `modifiedWriteValues` support (**resolved by the user, 2026-10-07**: keep `write-only` with a TODO). The mapping lives in the module-level `_SVD_ACCESS_BY_MODE` dict in `export/svd/register_map.py`, and `<access>` is emitted as a child element after `<size>` (schema order: name, description, addressOffset, size, access).

Register emission: each peripheral's `<register>` elements are wrapped in a `<registers>` container, one per peripheral (standard SVD layout; not named in the original design), emitted after the peripheral's `name`/`description`/`baseAddress`.

Field emission (FR-4, FR-5): each `<register>`'s `<field>` elements are wrapped in a `<fields>` container emitted after `<access>` (standard SVD layout; not named in the original design). A register with no fields emits no `<fields>` element (the SVD schema requires at least one `<field>`). `bitOffset`/`bitWidth` are decimal strings; a field with an empty description emits no `<description>`.

Ordering (FR-7): peripherals are sorted by resolved base address (one per `instance_base_addresses` entry, ties broken by module name then instance index for stability); registers within a peripheral sorted by resolved (module-relative `address_offset_bytes`) address; fields within a register sorted ascending by `bitOffset`.

## Test-first ordering

Every behavioural change (except the TASK 8 integration tests, which are characterization tests written after the code, and docs/wrap-up TASKs 10-11) is delivered as a RED test then GREEN code, in this layer order: core property, base view, SVD view subclasses, SVD generator (peripheral, register, register access, ordering, field/escaping, device), CLI registration, integration, harness. See `tasks.md`.

## Test plan

### Unit tests (core and base-view tests under `tests/ci/unit/core/elements/module/` and `tests/ci/unit/export/base/`; the rest under `tests/ci/unit/export/svd/`, generator tests in `test_register_map.py`)

- Core: `Module.instance_base_addresses` for 1 and N instances (N>1 built in Python), reflecting constraint/previous-element changes.
- Base view: `ModuleBase.instance_base_addresses` returns the core `List[Optional[int]]`; the C, C++ and Rust `Module` views expose it unchanged.
- Device (FR-9): `<version>` present with empty text even when `RegisterMap.description` is non-empty; `<width>` 32; XML TODO comment present (checked on the in-memory tree or via `XMLParser(target=TreeBuilder(insert_comments=True))`).
- Empty descriptions: peripheral, register and field `description` elements are omitted when the source description is empty (same rule as FR-1).
- Peripheral naming (FR-10): 1-instance module emits the plain name; 3-instance module emits `<name>0`..`<name>2`; names unique.
- Peripheral: `baseAddress` from module address (converted to bytes), `name`/`description`, and multiple instances emit separate elements in ascending address order using `instance_base_addresses`.
- Register: `addressOffset` via the SVD `Register.address_offset_bytes` accessor (the base `module_offset` returns a hex string), `size` in bits; all 5 Mode values map correctly. Text formats: `baseAddress` and `addressOffset` are emitted as `hex()` strings (e.g. `0x2000`), `size` as decimal bits.
- Field: `bitOffset` from `field._element.bit_map.destination_intervals.values()`, `bitWidth` from the same source; XML-unsafe characters in description escape correctly.
- Ordering: `<peripheral>` and `<register>` elements emitted in ascending resolved address regardless of construction order.

### Integration tests (`tests/ci/integration/test_svd_export.py`)

- End-to-end: build a map with modules/registers/fields, run `export-map ... svd`, parse resulting `.svd` with ElementTree, verify structure (empty device version, peripheral count matches instances, register access values).
- Constraints round-trip: build a map with constraints (`FixedAddress`, `AlignmentMemoryUnits`), save to YAML and load it back, export, and confirm emitted `baseAddress`/`addressOffset` equal the resolved values of the original (pre-save) map. Own task (TASK 8).

### Export harness tests (`tests/ci/export/svd`)

`tests/ci/export/svd/` with a `Makefile` (`all: clean export check`; new `check` target, otherwise modelled on `tests/ci/export/rust/Makefile`'s `all: clean export`): runs `export-map` over `../yaml/test-export.yml`, then a check script that parses the output with `xml.etree.ElementTree` and compares it to a checked-in expected `.svd`. No SVD XSD validation (no new dependency; revisit if a schema file is vendored). Whether to add a CI job to `.gitlab-ci.yml` is a task item.

Tasks that touch shared code or the exporter registry (`[HARNESS]` in `tasks.md`: TASKs 1, 2, 7, 9, 11, plus any 3-6 task that touches shared code, e.g. 4a's `export/base/register_map.py` edit) are verified by running **all** harnesses; tasks adding only new `export/svd/` files, tests or docs are not, as no C/C++/Rust code can reach them: `make -C tests/ci/export/c all`, `make -C tests/ci/export/cpp all`, `make -C tests/ci/export/rust all`, `make -C tests/ci/export/yaml all` (core `Module` is on the YAML export path), plus `make -C tests/ci/export/svd all` (exists since TASK 9).

Round-trip (SVD→registermap→SVD) deferred to `015-cmsis-svd-import` test plan — export only, no roundtrip acceptance criterion until both directions exist.

## Resolved decisions

- **`None` instance address raises `ConfigurationError`** (user decision, 2026-10-08, FR-11). The SVD module view converts `instance_base_addresses` to bytes and raises on `None`; no silent default. Tested in TASK 3.

- **Multi-instance peripheral naming** (user decision, 2026-10-07; FR-10): a single-instance module keeps its plain name; N>1 instances emit `<name>0`..`<name>N-1` by instance index, so names are unique. Pinned by TASK 4a. FR-7's tie-break (module name, then instance index) is unaffected. A derived-name collision (e.g. module `a` with 2 instances plus module `a0`) raises `ConfigurationError` naming the colliding peripheral name, before any file is written.

- **Device `<version>` left empty** (user decision, 2026-10-07). No `RegisterMap.description` fallback and not the `"1"` placeholder. Pinned by a test in TASK 6.
- **`ModuleBase.instance_base_addresses` is concrete** (user confirmed, 2026-10-07); no C/C++/Rust edits.
- **`w1c`/`w0c` mapped to `write-only` with a TODO** (user decision, 2026-10-07). Lossy (SVD `modifiedWriteValues` is not emitted, per requirements Non-goal 1); a TODO comment in the generator marks the future `modifiedWriteValues` work.

## Open questions / risks

### Design decisions vs open questions

- **Device version/width approach**: version empty, width 32, with a TODO note; resolved above. No open decisions remain.
- **Byte conversion**: byte-emitting exports (`c`, `c++`, `rust`, `svd`) reject `memory_unit_bits` that is not a positive multiple of 8 with `ConfigurationError` (FR-12), via one check in `exporter.main`; YAML export is unaffected. The core keeps allowing such values for on-target-only modelling. `math.ceil` padding was considered and rejected (user decision 2026-10-12): it fabricates a byte layout that matches no real hardware.

### Remaining risks

- If real ARM tooling rejects the empty `version` or the defaulted `width`, the feature needs device-level metadata hooks — ideally import/export exchange schema versions so tools can request additional fields. Until then, users should document their register map's bus width separately and hope vendor tooling is lenient.
- **Resolved (outside 014):** a multi-instance module (`instances > 1`) with a `FixedAddress` constraint used to raise `ConstraintError` (or `TypeError` on a fresh module) because the constraint was re-applied to every instance. `fixedAddress` now applies to instance 0 only; later instances follow at the previous instance start + single-instance span, still subject to page-register impact, alignment, and fixed-size constraints. The related stale-address defects (an `instances`-only change not shifting following modules, and `alignmentMemoryUnits` set last leaving later instances stale) were fixed in a follow-up bugfix: `Module.review_size_change` now always realizes instance addresses (before notifying) and notifies size observers when the span changes or the footprint end moves; `review_address_change` always re-reviews size. Page-register impact for `instances[1:]`, shrinking `instances`, and `instances < 1` raising `ConfigurationError` were fixed alongside, with tests in `test_module_page_register_instances.py`, `test_module_instances_shrink.py` and `test_module_instances_validation.py`. Fixed as its own bugfix with regression tests in `tests/ci/unit/core/elements/module/test_module_instance_base_addresses.py`.
