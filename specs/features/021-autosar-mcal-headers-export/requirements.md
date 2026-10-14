# Requirements: AUTOSAR Platform Types Option for the C Exporter

Status: Approved
Author: Russell Smiley
Date: 2026-10-13
Related spec(s): [[003-export-pipeline]] (this feature extends its C generator),
[[009-rust-export]] (precedent: identifier validation, `RuntimeError` failure mode),
(ARXML/BSWMD output was considered as a sibling spec and deferred: AUTOSAR R23-11 defines no
register-map model in BSWMD/ECUC, only a `BswImplementation.hwElement` reference),
`specs/constitution.md`

## Decision record

Originally scoped as a new `export-map` language. The user directed that it be delivered
instead as an option on the existing `c` exporter (`--platform-types`), reusing its memory
space, module/register structure, `--pack`, `--include-prefix` and `OFF_TARGET_MEMORY`
machinery. The spec directory name (`021-autosar-mcal-headers-export`) is kept.

## Problem statement

Teams writing AUTOSAR Classic Platform Microcontroller Abstraction Layer (MCAL) drivers need
register definitions in C that follow AUTOSAR source conventions: AUTOSAR platform types
(`Platform_Types.h`) rather than `<stdint.h>` types, and register field access that does not
depend on compiler-defined C bit-field layout. The existing `c` export emits `<stdint.h>`
types (`export/c/elements/field.py`, `export/c/elements/memory.py`, the `idiomatic/*.h`
templates) and C bit-field structs (`idiomatic/module_template.h`), so an MCAL team using
`registermap` must hand-edit or re-wrap generated headers after every export —
reintroducing the drift-from-hardware problem this project exists to remove.

## Goals

1. `export-map <file> c --platform-types autosar <output>` exports C headers following
   AUTOSAR MCAL source conventions. Without the option (or with `--platform-types stdint`),
   the `c` output is byte-for-byte what it is today.
2. Under `autosar`, every integer type in generated C is an AUTOSAR platform type
   (`uint8`/`uint16`/`uint32`/`uint64`), and no generated file includes `<stdint.h>`.
3. Under `autosar`, generated output declares no C bit-field members; field position and
   width are expressed as mask and shift constants, so behaviour does not depend on the
   toolchain's bit-field ordering. (Motivation: AUTOSAR Platform Types makes register bit
   ordering a platform property, `CPU_BIT_ORDER` = `MSB_FIRST` or `LSB_FIRST`
   [SWS_Platform_00043/48/49]; verified, see Research notes.)
4. Addresses, sizes, and bit ranges equal the values the domain model already resolved — the
   exporter is a consumer, not a second source of truth (constitution.md §9).
5. New generated constant names are valid C identifiers, prefix-qualified, and cannot
   collide within one exported map; an element name or registermap name that cannot be
   rendered as valid, collision-free constants fails the export with a clear error. Uniqueness *between*
   separately exported maps is a caller obligation (see FR-7).
6. The output compiles cleanly in a reference C harness (constitution.md §8) as C99 with
   warnings enabled; the harness verifies every generated address, mask and shift constant
   against expected values written independently into the harness for a known fixture map,
   not values emitted by the exporter's own view classes, and performs read/write through
   the generated definitions in off-target mode.

## Non-goals

1. No ARXML / AUTOSAR XML output (deferred; AUTOSAR has no standard register-map element there).
2. Not a drop-in replacement for any specific silicon vendor's MCAL register header layout or
   naming (vendor layouts are vendor-specific and not standardised by AUTOSAR).
3. No generated MCAL driver code (no `Mcu_`/`Port_`/`Dio_` implementations, no configuration
   containers) — register definitions only.
4. No claim of MISRA-C compliance. The output avoids C bit-fields, a construct MISRA C
   restricts, but no tool-verified compliance statement is a deliverable.
5. No AUTOSAR memory-mapping (`MemMap.h`) or compiler-abstraction (`Compiler.h`) integration.
6. No change to the default (`stdint`) `c` output, nor to `c++`, `rust`, or `svd` output.
   `export/common_cpp_c/` is shared with `c++`, so any change there must leave `c++` output
   unchanged.
7. No `--platform-types` option on `c++` in this spec. C++ support is wanted and deferred to
   a follow-up spec; this spec must not make that follow-up harder (see Open questions).
8. No new YAML register-map fields.
9. No new identifier validation on the default `stdint` path: maps the `c` exporter accepts
   today keep exporting unchanged.

## User-facing behaviour

```bash
export-map mymap.yml --registermap-name mymap c --platform-types autosar output/
```

Generated usage from driver code (illustrative — exact names finalised in `design.md`):

```c
/* illustrative only: register shape (".value" wrapper vs bare integer) is a design choice;
   32-bit register, mask/shift literals sized to the register's platform type */
uint32 v = mymap.module1->ctrl.value;
v = (v & ~MYMAP_MODULE1_CTRL_ENABLE_MASK)
    | ((uint32)(1u << MYMAP_MODULE1_CTRL_ENABLE_SHIFT) & MYMAP_MODULE1_CTRL_ENABLE_MASK);
mymap.module1->ctrl.value = v;
```

## Functional requirements

- FR-1: The `c` language accepts `--platform-types {stdint,autosar}`, default `stdint`; any
  other value is rejected by argument parsing; the option appears in `export-map c --help`.
- FR-2: With `stdint` or the option omitted, generated output for any map is byte-identical
  to output from the pre-change exporter.
- FR-3: With `autosar`, every integer type emitted uses an AUTOSAR platform type:
  - register storage: the type whose width equals the register's resolved size in bits
    (8→`uint8`, 16→`uint16`, 32→`uint32`, 64→`uint64`). A register size that is not one of
    8, 16, 32, 64 bits (including 24, and anything above 64) fails the export with
    `RuntimeError` naming the register. Reason: padding a 24-bit register up to `uint32`
    would make its struct larger than the domain model's layout and shift every following
    address (Goal 4). A byte-array representation for such registers is future work;
  - memory-unit base type: the platform type given by the default path's least-width-≥ rule
    on `memory_unit_bits`;
  - `gap_*` padding arrays: `uint8`;
  - `allocated_memory_span`: `uint32` (it counts memory units; it is not a bit-size type).
- FR-4: With `autosar`, generated headers include `Platform_Types.h` where they previously
  included `<stdint.h>`, and do not define or typedef the AUTOSAR platform types.
- FR-5: With `autosar`, no C bit-field members are emitted; each register's storage is one
  platform-typed value (wrapper struct vs bare typedef is a design choice), and each field
  has a mask constant and a shift constant, so register contents are accessed only through
  that storage and those constants. Unnamed (reserved) intervals emit no mask/shift
  constants, occupy their bits in the layout, and are not collision candidates under FR-7.
- FR-6: Addresses, sizes and bit ranges rendered in `autosar` output come from the resolved
  domain model with no independent computation in templates (constitution.md §9). Mask and
  shift are derived, in a view class, solely from the field's resolved bit range. Register
  addresses are not emitted as constants; they remain module-base + struct-layout addresses,
  verified in the harness (off-target) via `offsetof` and pointer arithmetic against
  independently written expected offsets.
- FR-7: With `autosar`, generated mask/shift constant names are upper-case,
  registermap/module/register/field-qualified, and valid C identifiers. If a name cannot be
  rendered as a valid identifier, or two distinct constants within the map would render to
  the same identifier (e.g. field `Ctrl` vs `CTRL`, or register `a_b`+field `c` vs
  register `a`+field `b_c`), the export raises `RuntimeError` naming the offending
  elements (same failure mode as `export/rust/output/identifiers.py`). The exporter sees one
  map per run and does not inspect existing output: choosing `--registermap-name` values
  that cannot collide after upper-casing and underscore-joining is the caller's obligation,
  documented in user-facing docs.
- FR-8: `--pack`, `--include-prefix`, `--registermap-name`, and the `OFF_TARGET_MEMORY`
  build switch behave under `autosar` exactly as they do under `stdint`.

## Non-functional requirements

- Generated C compiles warning-free under C99 with `-Wall -Wextra -pedantic`, using a minimal
  stand-in `Platform_Types.h` supplied by the harness (the real file is toolchain-supplied and
  not distributed by this project). The existing `tests/ci/export/c` harness compiles the
  generated headers as C++17 with Catch; the C99 compile is a new, additional build target
  in that directory, not an extension of an existing step.
- Per constitution.md §8: exercised through a real-toolchain reference harness under
  `tests/ci/export/c/`, not unit tests of the Python rendering alone.
- Generated output for the fixture map, under both `stdint` and `autosar`, is compared
  against checked-in expected files, so any change to generated symbol names fails the build
  and is made deliberately. The `stdint` expected files do not exist today (generated output
  lands in gitignored `include/`/`source/`): they must be captured from the pre-change
  exporter before any code change. The fixture must include at least a register gap, an
  empty module, an unnamed (reserved) interval, `--pack`, and `--include-prefix`; FR-2's
  "any map" is evidenced by that fixture plus the design guarantee that `autosar` branches
  are selected only when the option is given.

## Acceptance criteria

- Given any fixture map, when exported with `c` and no `--platform-types`, and with
  `--platform-types stdint`, then both outputs are byte-identical to the checked-in
  pre-change expected output (FR-2, Goal 1).
- Given `--platform-types bogus`, then argument parsing fails; given `export-map c --help`,
  then `--platform-types` and its choices are listed (FR-1).
- Given a fixture map with one module and one 32-bit register with two fields, when exported
  with `autosar`, then the output compiles under C99 in the harness with a stand-in
  `Platform_Types.h`; the harness asserts the register's offset (via `offsetof`) and each
  field's mask and shift equal its independently written expected values; a Python-side test
  asserts those same fixture values equal what the domain model resolves for the fixture
  YAML, so a wrong fixture cannot pass silently (FR-3, FR-5, FR-6, Goal 6).
- Given registers of 8, 16, 32 and 64 bits, including a field at bit position 32 or above in
  the 64-bit register, when exported with `autosar`, then each register's storage is declared
  with `uint8`, `uint16`, `uint32`, `uint64` respectively (`sizeof` matches), and the harness
  asserts offset, mask and shift for every field at every size, with 64-bit mask/shift
  literals not truncated. This AC runs both with `--pack` unset and with `--pack 1`, with the
  64-bit register at a non-8-aligned offset; the offsets match the domain model in both, or
  design.md names the unpacked-case behaviour explicitly (FR-3, FR-5, FR-6).
- Given the harness built with `-DOFF_TARGET_MEMORY`, when a field is written via its mask
  and shift and read back, then the value round-trips and neighbouring fields are unchanged
  (FR-8, Goal 6).
- Given a 24-bit register, and separately a 128-bit register built from fields of 64 bits or
  fewer, when exported with `autosar`, then `RuntimeError` names the register; the same maps
  export as today with `stdint` (FR-3, Non-goal 9).
- Given `autosar` output, then a text/compile check of the memory header's
  `OFF_TARGET_MEMORY` branch shows `allocated_memory_span` declared `uint32`, and `gap_*`
  arrays in module headers are `uint8` (FR-3).
- Given a register map with reserved (unnamed) intervals exported with `autosar`, then no
  mask/shift constant is emitted for them and the register's other fields' masks/shifts are
  unchanged by their presence (FR-5).
- Given any file generated with `autosar`, when searched, then it has no `<stdint.h>`
  include, no `stdint` type name (`uint8_t`, `uint_least32_t`, ...), and no C bit-field
  declaration, and no other C integer type name (`unsigned`, `int`, `long`, `short`, `char`,
  `size_t`) in a type position; headers that used `<stdint.h>` include `Platform_Types.h`
  and none define the platform types (Goal 2; FR-3, FR-4, FR-5).
- Given fields `Ctrl` and `CTRL` in one register that render to the same constant name, when
  exported with `autosar`, then `RuntimeError` names both; given a name that is not a valid
  identifier after rendering, or a `--registermap-name` that is not (`my-map`), then
  `RuntimeError` names it; given module `m_a` register `b` and module `m` register `a_b`
  with fields rendering to the same constant, then `RuntimeError` names both; given a valid
  map, then every generated constant name begins with the upper-cased registermap name
  (FR-7).
- Given the same colliding map exported with `stdint`, then export succeeds as today
  (Non-goal 9).
- Given `--pack`, `--include-prefix p`, and a non-default `--registermap-name` with
  `autosar`, then packing pragmas, include paths, and symbol prefixes match the `stdint`
  output for the same options (FR-8).

## Constitution compliance

- §5 (names unique, scoped): in play. Map-level uniqueness is case-sensitive and per-scope,
  so it does not by itself guarantee unique generated macro names after upper-casing and
  prefixing; FR-7 adds exporter-side collision detection under `autosar` rather than
  assuming it.
- §6 (YAML backward compatibility): N/A — no YAML schema or serialization change. Generated
  symbol names are a compatibility surface for downstream MCAL code once shipped (same
  discipline §6 applies to YAML); the golden-file check in the NFRs enforces it. The default
  `c` output is likewise protected (FR-2).
- §7 (match surrounding convention): Python side snake_case like `export/c/`; generated C
  macro constants upper-case per C/AUTOSAR convention. No camelCase introduced.
- §8 (tests not optional): unit tests for new/changed view and output classes plus the C
  reference harness under `tests/ci/export/c/`.
- §9 (exporter reads, never recomputes): Goal 4, FR-6.
- §1–§4: not affected — no change to propagation, constraints, or io_model.

## Research notes

Read the AUTOSAR Platform Types SWS, R23-11 CP (document 48), from the user-supplied text
extract `specs/AUTOSAR_CP_SWS_PlatformTypes_R23-11.txt` (source:
https://www.autosar.org/fileadmin/standards/R23-11/CP/AUTOSAR_CP_SWS_PlatformTypes.pdf).
Verified facts:

- `uint8`/`uint16`/`uint32`/`uint64` are 8/16/32/64-bit unsigned types "Available via
  Platform_Types.h" (SWS_Platform_00013/14/15/66).
- `uint64`/`sint64` were added in release **4.1.2 (2013-10-31)**; 4.3.0 added 64-bit MCU
  support; `boolean` became C99 `_Bool` in R22-11. (An earlier draft of this spec wrongly
  said `uint64` needed R19-11; corrected here.)
- Register bit ordering is a platform property: the header shall set `CPU_BIT_ORDER` to
  `MSB_FIRST` (big-endian bit order) or `LSB_FIRST` (little-endian) [SWS_Platform_00043,
  00048, 00049], and the SWS warns that bit *naming* (Bit0) and bit *significance* are
  different topics: on Motorola-style architectures Bit0 is the MSB, elsewhere Bit0 is the
  LSB. Implication for this spec: generated masks/shifts index bits of the register's
  integer value with bit 0 = least significant bit (the domain model's convention); they do
  not consult `CPU_BIT_ORDER`. A datasheet that numbers bits MSB-first must be mapped by the
  user when writing the register map.

No public AUTOSAR document standardising MCAL register header layout was found, which is why
Non-goal 2 excludes vendor-layout parity.

Repo facts relied on: `export/c/elements/field.py` and `export/c/elements/memory.py` map
8/16/32/64 bits to `uint*_t` using a least-width-≥ rule; `memory_template.h` emits
`uint_least32_t` and `OFF_TARGET_MEMORY`; `module_template.h` emits bit-field register
structs and `uint8_t gap_*` arrays; `macro/assert_template.h` includes `<assert.h>`.

## Open questions

- Register shape under `autosar`: struct with a single `value` member (keeps the existing
  per-register struct type and `--pack` behaviour) vs. a bare typedef'd integer. Requirements
  and acceptance criteria are written shape-neutrally.
- Mask/shift as `#define` macros vs. `static const` objects (MISRA tends to prefer the
  latter; macros work in `#if` and constant-expression contexts).
- Memory-space `base` pointer type under non-8-bit memory units: inherited from the default
  path (least-width-≥ rule); confirm AUTOSAR-typed output stays correct for those maps.
  Note FR-3 still rejects registers that are not 8/16/32/64 bits even when the memory unit
  maps to a platform type (e.g. a 24-bit unit gives a `uint32` base type but a 24-bit
  register is rejected).
- C++ follow-up: where the platform-type mapping and mask/shift derivation live
  (`export/common_cpp_c/` vs per-language), so a later `c++` option can reuse them without
  changing `c++` output now. The C++ exporter emits `std::uint*_t` and a constexpr/class
  shape, so reuse is not automatic; `design.md` should avoid generalising beyond what C
  needs.
- Whether `macro/assert.h` (`<assert.h>`) is emitted into `autosar` output; MCAL code
  typically avoids `<assert.h>`.
- Pinned AUTOSAR release for `Platform_Types.h` semantics: resolved — only the four unsigned
  type names are used; `uint64` needs a `Platform_Types.h` from release 4.1.2 or later.
- Shape of the new C99 compile target in `tests/ci/export/c` (see NFRs) — decided in
  `design.md`.
