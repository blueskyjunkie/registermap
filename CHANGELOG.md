# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `export-map ... svd` target: exports a register map to a CMSIS-SVD XML file
  (`<registermap-name>.svd`, one `<peripheral>` per module instance) for IDE
  and debugger tooling. Free-text names and descriptions are XML-escaped.
- Spec for idiomatic Zig export (`017-zig-export`).

### Changed

- The project is now licensed under the MIT License (previously GPLv3 or
  later). Source headers carry `SPDX-License-Identifier: MIT`.
- Split the `spec-driven-development` agent into separate `sdd-create-spec` and
  `sdd-implement-spec` skills, each with its own entry point.
- Setting a module's `instances` to a bool or non-integer value now raises
  `ConfigurationError` (previously accepted silently).
- Loading a YAML map with a non-integer `instances` on a module now raises
  `ConfigurationError`.
- `export-map ... svd` now warns when `--license-file` is given, since SVD
  output has no license header.
- `export-map` for `c`, `c++`, `rust` and `svd` now raises `ConfigurationError`
  when the map's `memory_unit_bits` is not a positive multiple of 8 (previously such maps
  exported silently with truncated, zero or wrong byte sizes and offsets). The
  check is enforced by the `export-map` CLI; YAML export is unaffected.

### Fixed

- Loading a YAML map with `memoryUnitBits` below 1 now raises
  `ConfigurationError` naming the value, instead of loading silently or
  crashing later with `ZeroDivisionError` or `RuntimeError`.
- Loading a YAML map with an out-of-range memory space now raises
  `ConfigurationError` naming the value, matching the Python API: `addressBits`
  or `pageSizeMemoryUnits` below 1, `baseAddress` below 0 or beyond the
  addressable range, or `pageSizeMemoryUnits` set without `addressBits`.
  Previously these loaded silently or crashed later with `AssertionError` or
  `ZeroDivisionError`. Maps that loaded only because of this gap now fail.
- A memory space whose `pageSizeMemoryUnits` is smaller than the units needed
  to hold its page registers (`ceil(addressBits / memoryUnitBits)`) is now
  rejected with `ConfigurationError` at YAML load, and when `address_bits` or
  `memory_unit_bits` is changed in Python after a page size is set. Previously
  only setting the page size itself was checked. To change address bits or
  memory unit bits across a page size, raise the page size first.
- Setting `address_bits`, `memory_unit_bits`, `base_address` or
  `page_size_memory_units` on a memory configuration is now atomic when an
  element rejects the change while the new value ripples through the map: the
  previous value is restored and the original error is raised. Previously the
  rejected value stayed in place and the map could no longer be saved.
- Setting a module or register constraint (`fixedAddress`, `fixedSizeMemoryUnits`,
  `alignmentMemoryUnits`) that an element rejects is now atomic: the previous
  constraint is restored and the original `ConstraintError` is raised.
  Previously the rejected constraint stayed in place and the map could no
  longer be saved. A replaced constraint also stops observing the memory space
  instead of staying attached.
- Setting a field's `size` or `resetValue` to a value the field model rejects
  (for example a size below the reset value) now leaves the field unchanged
  and raises `ConfigurationError`. The same holds when a size observer rejects
  the new size. Previously the rejected value stayed stored and the map could no
  longer be saved.
- `Module.add_register` now removes the new register, and frees its name, when
  the size change it causes is rejected (for example by a following module's
  `fixedAddress`). Previously the register stayed in the module and the name
  could not be reused.
- Setting `instances` greater than 1 on a module before adding registers, or
  before adding the next module, no longer raises `TypeError`.
- A `fixedAddress` constraint on a module with `instances` greater than 1 no
  longer raises `ConstraintError`; it now fixes the first instance only and
  later instances follow it.
- Changing a module's `instances` count, or setting `alignmentMemoryUnits` after
  `instances`, now moves the addresses of later instances and of the modules
  that follow, instead of leaving them stale.
- Module instances beyond a page register no longer land on page registers.
- Decreasing a module's `instances` count is now supported.
- Setting a module's `instances` below 1 raises `ConfigurationError` instead of
  `AssertionError`.

## [2.1.0] - 2026-09-16

### Added

- Rust export support: a full `export/rust/` package (field, register, module, memory,
  peripherals, and register-map elements), Rust templates (`lib.rs`, register reader/writer,
  module, memory/peripherals), CLI wiring for `rust` as an export language, and a Cargo-based
  reference test harness (`tests/ci/export/rust`) built against the `thumbv7em-none-eabihf`
  target, plus a `rust-exporter-tests` CI stage (spec `009-rust-export`).

### Changed

- Generalized field numeric type into a data type concept, adding reserved-field kinds
  (spec `010-register-field-data-type`).

### Fixed

- Guarded vendored Catch v1's x86 debugger-trap assembly so C/C++ export tests build on Apple
  Silicon.
- Dropped an illegal `volatile` qualifier from anonymous reserved bit-fields in C/C++ export.
- Added `#![no_std]` to the Rust export crate-root `lib.rs` template.

## [2.0.0] - 2026-09-13

### Added

- `core/io_model/`: a pydantic-based data model (`RegisterMap`, `MemoryConfiguration`,
  `ModuleEncapsulation`, `FieldData`, `RegisterData`, `BitMapData`, `ConstraintCollection`, ...)
  that is now the authoritative internal storage for every core element, replacing the
  hand-rolled `Parameter`-dict YAML parsing that `core/elements/` used to own directly. Legacy
  `from_yaml_data`/`to_yaml_data` methods were removed once nothing called them standalone any
  more.
- `structured_name`: a globally unique, counter-backed naming scheme for modules, registers, and
  fields, persisted alongside legacy YAML for backward compatibility.
- A `userDefined` YAML block isolating user-supplied parameters from core (framework-managed)
  parameters on `Field`, `Register`, and `Module`.
- Draft specs for CMSIS-SVD import/export, PDF datasheet import, and Rust export; the
  spec-driven-development workflow itself (`specs/`, `AGENTS.md`, TDD sub-agent skills) used to
  plan and build this and later releases.
- `mypy` with the `pydantic` plugin, and `types-pyyaml` as a dev dependency.
- A `static-analysis` CI stage.

### Changed

- Renamed the top-level package from `registerMap` to `registermap`, and its old `structure/`
  package to `core/` (`core/memory`, `core/interval`, `core/observer`, `core/set`,
  `core/constraints`, `core/bits`), matching the rest of the PEP-8 modernization below.
- Migrated `structure/elements/` to `core/elements/{module,register,field}/`, each restructured
  into private, underscore-prefixed modules with a public re-export from `__init__.py`.
- Applied PEP-8 naming and full type annotations across `core/` and `export/`: camelCase
  identifiers, locals, and parameters were renamed to snake_case throughout (a few deliberate
  holdouts remain — `RegisterType`/`FieldType`/`ModuleType` class-reference parameters, and
  template-context variable names that are part of the generated-output contract).
- Replaced `nosetest`/`unittest` with `pytest` across the whole test suite, and migrated CI/local
  tooling to `uv`.
- Replaced `black`, `isort`, and `flake8` with `ruff` (format + lint) at `line-length = 80`.
- Migrated packaging from `flit` version pinning updates and adopted `pyproject.toml` minimum
  version constraints for all dependencies.
- Refactored `ConstraintTable` to delegate YAML serialization to `io_model.ConstraintCollection`
  while keeping its Observer-based constraint objects (`AlignmentMemoryUnits`, `FixedAddress`,
  `FixedSizeMemoryUnits`) as live internal storage, since those have no pydantic equivalent.

### Fixed

- Stale `registerMap.h`/`registerMap.hpp` references and `registerMap_template.*` filenames left
  over from the package rename, in both exporter output and exporter test harnesses.
- A `StructuredName` serialization bug and a `bit_map`/`destinationId` matching gap against
  `structured_name`.
- `memory_space` YAML aliasing to accept both legacy and new key names.
- Various pre-existing `mypy` errors and lint findings surfaced while adding type annotations.

## [1.0.0] - 2026-07-29

No functional changes from 0.7.0; version tag only.

## [0.7.0] - 2026-07-29

### Changed

- Migrated the CI/dev toolchain to `uv`, replacing `nosetest` with `pytest`.
- Raised the minimum supported Python version to 3.11, and added a Python version matrix to the
  exporter pipeline tests.

### Fixed

- C/C++ export test compile errors and package-loading issues encountered during the toolchain
  migration.

## [0.6.0] - 2019-11-08

### Fixed

- Getting-started YAML documentation, including missing load/save register map top-level
  functions and broken Python examples.

## [0.5.0] - 2019-01-06

### Added

- `AddressQueryResult` and `coreParameters`/`userParameters` properties on `Register` and
  `Field`, separating framework-managed data from user-supplied data.
- A Python coverage report CI job.

### Changed

- Renamed `MemorySpace` to `MemoryConfiguration` (and `memory/space.py` to
  `memory/configuration.py`).
- Moved the `set` package and element modules into the `structure` package; moved
  `utility.io` into the `export` package.
- Disambiguated module and register struct declarations in C export relative to the register
  map name, and added a register-map-specific `MemorySpace` declaration/instantiation.

### Fixed

- Project URL for the project move in `pyproject.toml`.

## [0.4.0] - 2018-06-13

### Added

- `ModuleInstance`, partially implementing a new `ModuleInterface` (previous-element tracking,
  an abstract `memory` property), plus a limited constraint set capability on `ConstraintTable`.

## [0.3.0] - 2018-06-12

### Added

- Initial C exporter, and an initial C++ exporter sharing a common `export/base` template
  (`TemplateBase`/`TemplateInterface`) and output-class hierarchy with the C exporter.
- Pragma-pack alignment control, a `volatile` qualifier, and configurable include-prefix options
  for C/C++ export.
- `RegisterInstance`, decoupled from `Register` via a register-size change notification, using
  new common `SizeChangeObserver`/`AddressChangeObserver` classes shared across element types.
- Support for noncontiguous local fields in a register (interval sort, overlap, and
  make-contiguous helpers).
- User-defined parameters on `Field`, `Register`, and `Module`, isolated from each element's
  internal ("core") data.
- PyPI upload test-and-release automation, replacing setuptools with `flit`.

### Changed

- Refactored the C/C++ export class hierarchy: extracted output/test code common to both
  languages, moved `registerMap.utility.export` to `registerMap.export`.
- Changed `README.md` back to `README.rst`.

### Fixed

- A bug loading registers larger than 8 bits from YAML, and a register-map span calculation
  bug.
- An intermittent bit-interval overlap test failure.

## [0.2.0] - 2017-12-10

### Added

- `BitMap`, replacing bit-range-based field addressing with size-based field addressing; local/
  global field conversion.
- Canonical IDs for registers and fields, encoded via their parent module/register in YAML.
- `SetCollection`, replacing `ElementSet`, integrated across `RegisterMap`, `Module`, `Register`,
  and `Field`.
- `IdentityElement` and a `ClosedIntegerInterval` type (hashable, with size and
  add/subtract-integer operations), extracted from `BitRange`.
- Sphinx-based documentation, replacing the plain `README.rst`.
- `RegisterMap.elements`, for canonical-ID-based element lookup, and `RegisterMap.__len__`.

### Changed

- Renamed `BitField` to `Field` throughout (including `bitFieldSet` to `fieldSet`), and moved
  bit-range addressing to a `size` parameter backed by `BitMap`.
- Reorganized the package layout: `bitfield`, `register`, `module`, `memory`, `interval`, and
  `set` were split into their own sub-packages under `structure`/`elements`.
- Refactored `ConstraintTable` to use dedicated constraint classes (`AlignmentMemoryUnits`,
  `FixedAddress`, `FixedSizeMemoryUnits`), each with YAML import/export and its own validation.

## [0.1.0] - 2017-02-24

### Added

- Initial `registerMap` package: `BitField`/`BitRange`, `Register`, `MemorySpace`, `Module`, and
  `RegisterMap`, with address/size derived automatically from element relationships via an
  Observer/Observable pattern (`EventService`, later replaced by `Observable`).
- `ConstraintTable`, supporting fixed-address, fixed-size, and alignment constraints with
  address/size change notifications.
- YAML import/export for all element types via a `Parameter`-based encode/decode scheme.
- Initial PyPI packaging and GitLab CI pipeline.

[Unreleased]: https://gitlab.com/registerMap/registermap/-/compare/2.1.0...HEAD
[2.1.0]: https://gitlab.com/registerMap/registermap/-/compare/2.0.0...2.1.0
[2.0.0]: https://gitlab.com/registerMap/registermap/-/compare/1.0.0...2.0.0
[1.0.0]: https://gitlab.com/registerMap/registermap/-/compare/0.7.0...1.0.0
[0.7.0]: https://gitlab.com/registerMap/registermap/-/compare/0.6.0...0.7.0
[0.6.0]: https://gitlab.com/registerMap/registermap/-/compare/0.5.0...0.6.0
[0.5.0]: https://gitlab.com/registerMap/registermap/-/compare/0.4.0...0.5.0
[0.4.0]: https://gitlab.com/registerMap/registermap/-/compare/0.3.0...0.4.0
[0.3.0]: https://gitlab.com/registerMap/registermap/-/compare/0.2.0...0.3.0
[0.2.0]: https://gitlab.com/registerMap/registermap/-/compare/0.1.0...0.2.0
[0.1.0]: https://gitlab.com/registerMap/registermap/-/tags/0.1.0
