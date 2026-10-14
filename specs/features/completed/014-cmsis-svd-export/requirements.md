# Requirements: CMSIS-SVD Export

Status: Approved
Author: Russell Smiley
Date: 2026-09-17
Related spec(s): `specs/system/003-export-pipeline/` (fourth `export-map` language following `c`/`c++`/`rust` pattern), `specs/features/015-cmsis-svd-import/` (split out of the same original combined spec as import, import depends on export's XML approach here), `specs/features/completed/009-rust-export/` (field bit-offset derivation precedent), `specs/constitution.md` §1, §6, §9

## Problem statement

`registermap` can generate C/C++ source from a register map (`export-map`) but has no way to produce a CMSIS-SVD XML file — the de facto standard XML format ARM Cortex-M vendors ship to describe a part's peripheral/register/field layout, and what IDEs, debuggers, and other vendor tooling consume. Someone who has built or maintains a register map in `registermap` has no way to hand it to that tooling, even though `registermap` already has the address/size/mode information such a file needs — all of it already resolved by the existing propagation mechanism.

This split out as its own lower-priority feature: unlike import (`015`), export only needs to *read* the already-resolved domain model through a new `export-map` language target and write XML — it doesn't parse/validate untrusted input, resolve SVD default-inheritance rules, or introduce a top-level package. That makes export simpler than import and delivers immediate value (SVD output for IDE/debugger tooling) without waiting on the import side to exist first.

## Goals

1. Export a `registermap` register map to a CMSIS-SVD XML file that describes the map's structure, suitable for consumption by ARM tooling.
2. Fit the existing `export-map` pipeline as `c`/`c++`/`rust` do — same CLI shape, same `LanguageParser`/`OutputInterface` contract, same "read the domain model, never recompute" discipline (constitution §9).
3. Produce well-formed XML for arbitrary register/field descriptions and names that correctly escape XML-unsafe characters (`&`, `<`, `>` in free-text fields).

## Non-goals

1. CMSIS-SVD concepts with no `registermap` equivalent: device version/bus width, interrupts, enumerated values, CPU models, clusters, `modifiedWriteValues` attributes, `readAction`/`writeConstraint`. Without source data in the domain model we emit minimal `<device>` metadata (`<version>` element present but with empty text with no fallback to RegisterMap.description, width hardcoded to 32). The schema also requires `<name>`, `<description>` and `<addressUnitBits>` on `<device>`; none of these are emitted by 014 (see design.md "Device metadata"; verify the required set against the 1.3.9 XSD before changing).
2. Preserving exact XML formatting/attribute ordering of an input SVD — export always generates a fresh document.
3. CMSIS-SVD schema versions other than the target, **CMSIS-SVD schema 1.3.9** (user decision, 2026-10-12). If import (`015`) would need to support older schemas, that must be handled via conditional attributes during parse time, not export time.
4. Emitting `dim`/`dimIncrement` array peripherals from `Module.instances`. Each instance currently exports as its own `<peripheral>`; array-style output is a future extension.
5. SVD import in any form — that's entirely `015`'s scope.

## User-facing behaviour

An addition alongside `export-map`'s existing `c`/`c++`/`rust` targets (rust is already available per `009`, making SVD the fourth target total), using the same CLI shape:

```bash
export-map -n mymap mymap.yaml svd output_dir/
# writes output_dir/mymap.svd (file stem is --registermap-name, default "registermap", not the YAML file name)
```

No new Python API beyond what driving `export-map`'s existing machinery already provides.

## Functional requirements

- FR-1: Export emits one `<peripheral>` per module instance, with `name` from the module's name (suffixed per FR-10 for multi-instance modules), `description` from the module's description (when non-empty), and `baseAddress` from each entry of `Module.instance_base_addresses` (resolved via normal propagation mechanism, converted to bytes).
- FR-2: Export emits one `<register>` per `Register` within a `<registers>` container of its owning `<peripheral>`, with `name`/`description` (when non-empty) from the register, `addressOffset` as the register's resolved address minus the module's base address (via the SVD `Register.address_offset_bytes` accessor, module-relative, in bytes), and `size` as the register's resolved size converted from memory units to bits.
- FR-3: Export emits an `<access>` child element on each `<register>` (after `<size>`), derived from the register's Mode: `ro` → `read-only`, `rw` → `read-write`, `wo` → `write-only`. Modes `w1c`/`w0c` emit `write-only` (conservative approximation; `modifiedWriteValues` not currently supported by export, per Non-goal 1).
- FR-4: Export emits one `<field>` per `Field` within a `<fields>` container of its owning `<register>` (omitted when the register has no fields), with `name`/`description` (when non-empty) from the field, and `bitOffset`/`bitWidth` derived from `field._element.bit_map.destination_intervals.values()` (the Rust exporter for `009` uses this same pattern; destination intervals are register-relative positions, not cross-register/global data bus view).
- FR-5: A register with exactly one field spanning its full declared width still emits that field explicitly — no special-casing to omit trivial single-field registers. Keeps exported structure a direct reflection of the domain model.
- FR-6: Export reads resolved values via `export/base/*` view class properties or their core element backing for cases where view classes don't expose them (`description`, `mode`). New `Module.instance_base_addresses` property (added in design phase) enables multi-instance support, so export can read all instance addresses directly without re-computation.
- FR-7: `<peripheral>`, `<register>` and `<field>` elements are emitted in ascending resolved-address order (fields by `bitOffset`) (peripherals with equal addresses are ordered by module name, then instance index) — not required by the SVD schema, but keeps output stable and readable per constitution §1 (order defines address).
- FR-8: XML-unsafe characters in any emitted text (`name`, `description`) are correctly escaped. Text containing a character illegal in XML 1.0 (control characters other than `\t`/`\n`, e.g. `\x01`) or a carriage return `\r` (which ElementTree round-trips as `\n`) is rejected with `ConfigurationError` naming the element kind/name and the offending character, before any file is written (user-confirmed 2026-10-12).
- FR-9: `<device>` emits a `<version>` element with empty text (present, not omitted) and `<width>` 32, regardless of `RegisterMap.description`; an XML comment inside `<device>` marks both as TODO for future device-level hooks.
- FR-12: SVD addresses are byte-valued, so the export requires `memory_unit_bits` to be a positive integer multiple of 8. Any other value (including 0 and negatives) raises `ConfigurationError` naming `memory_unit_bits` and its value, before any file is written (user decision, 2026-10-12; an intermediate `math.ceil` padding approach was rejected the same day because it invents a byte layout that matches no real hardware). The check is shared by all byte-emitting export targets (`c`, `c++`, `rust`, `svd`); YAML export is unaffected. The check lives in `exporter.main`, so direct Python callers of `Output.generate()` bypass it (accepted, user decision 2026-10-12: the CLI is the supported entry). See `specs/system/003-export-pipeline/` (FR-8).
- FR-10: Peripheral names are unique. A module with a single instance emits its plain module name; a module with N>1 instances emits `<name>0` .. `<name>N-1` (instance index suffix); instance addresses ascend with instance index, so this agrees with FR-7. A derived-name collision (e.g. module `a` with 2 instances plus module `a0`) raises `ConfigurationError` naming the colliding peripheral name, before any file is written.
- FR-11: If any entry of `Module.instance_base_addresses` is `None` (start address not yet resolved) at export time, export raises `ConfigurationError` naming the module and instance index; it never substitutes a default address such as 0.

## Non-functional requirements

- **Backward compatibility** (§6): this feature adds a new output format only; no new key in `registermap`'s own YAML schema.
- **No new runtime dependencies**: uses stdlib's `xml.etree.ElementTree`.
- **Coverage floor** (§8): unit tests under `tests/ci/unit/export/svd/` and integration tests under `tests/ci/integration/` maintain 90%.

## Acceptance criteria

- Given a register map with modules whose addresses have been resolved, when exported to SVD, then emitted `<peripheral>` elements use each instance's resolved base address (from `instance_base_addresses`, in bytes).
- Given a register with `mode="rw"`, export emits a `<register>` with an `<access>` child element with text `read-write`; `ro`/`wo` map correctly; `w1c`/`w0c` emit `write-only`.
- Given a field's description containing XML-unsafe characters, the emitted XML is well-formed and parses back to the original text.
- Given a module with one instance, its `<peripheral name>` is the plain module name; given a module with 3 instances, names are `<name>0`, `<name>1`, `<name>2`, and all peripheral names in the document are unique.
- Given a register map with a non-empty `RegisterMap.description`, the exported `<device><version>` still has empty text and `<width>` is 32.
- Given modules not stored in address order, emitted elements appear in ascending resolved-address order regardless of construction order; equal-address peripherals are ordered by module name then instance index.

## Constitution compliance

- **§1** (order defines address): FR-7 addresses this — emission follows resolved address.
- **§6** (YAML compatibility): no change to `registermap`'s own YAML schema for this output-only feature.
- **§9** (exporter stays a consumer): FR-6 states we read via view class properties where available, direct storage access documented explicitly for `description` and `mode` where no view wrapper exists.

## Open questions

- **Multi-instance peripheral naming**: resolved (user decision, 2026-10-07), see FR-10.

- **Device metadata**: `<device>` requires `version`/`width` which don't exist in `RegisterMap`. Export emits minimal metadata (version left empty with no fallback to RegisterMap.description, width hardcoded to 32) with an XML TODO comment in `<device>` for future device-level hooks. Known trade-off (user decision): strict ARM tooling may reject an empty `version`.
- **Byte conversion**: registers are whole multiples of the memory unit and only fields are sub-unit, so a `memory_unit_bits` that is not a multiple of 8 is valid to model but has no meaningful byte layout. The core imposes no 8-bit alignment (`core/memory/_configuration.py` only checks `memory_unit_bits > 0`); every byte-emitting export target (`c`, `c++`, `rust`, `svd`) therefore rejects it with `ConfigurationError` (FR-12). Previously `int(memory_unit_bits / 8)` silently yielded 0 (<8 bits) or truncated.

(End of file - total 95 lines)