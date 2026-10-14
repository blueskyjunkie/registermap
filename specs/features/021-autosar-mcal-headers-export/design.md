# Design: AUTOSAR Platform Types Option for the C Exporter

Status: Approved
Implements: `requirements.md` in this directory (Approved)

## Summary

`export-map ... c --platform-types autosar` selects a second, parallel set of C view
classes and templates inside the existing `c` exporter. The default (`stdint`) path keeps
its existing view classes and templates; the only edits to default-path files are
configuration plumbing so the output classes can be handed a different configuration dict.
FR-2 (byte-identical default output) is *guaranteed by golden files captured from the
pre-change exporter before any code change*, not by construction.

Under `autosar`:

- the memory header, module headers and registermap header are rendered from new
  `*_autosar_template.h` templates (`Platform_Types.h` types, no bit-fields, `#pragma pack`
  only when `--pack` is given); `registermap_template.c` and `macro/extern.h` are reused;
- each register becomes a one-member wrapper struct holding one platform-typed `value`, so
  the `<regmap>_<module>_<register>_t` type names, `volatile` overlay, `gap_*` padding and
  `--pack` mechanism are preserved;
- each named field gets `#define` mask and shift constants derived from the field's own
  resolved destination interval in the register;
- a validation pass runs *before any directory or file is created*, so a rejected map leaves
  no partial output.

## Affected components

| Component | Change |
|---|---|
| `registermap/export/c/arguments.py` | add `--platform-types {stdint,autosar}` (default `stdint`) → `options.platform_types` |
| `registermap/export/c/options.py` | `COptions.platform_types`, initialised to `"stdint"` in `__init__` |
| `registermap/export/common_cpp_c/platform_types.py` (new, additive) | language-neutral helpers: `AUTOSAR_UNSIGNED_TYPES = {8: "uint8", ...}`, `least_width_type(table, bits)`, `field_mask_shift(destination_bits, size)`. No template names, no C wiring. Existing files in `common_cpp_c/` are **not edited**. |
| `registermap/export/c/elements/autosar.py` (new) | `AutosarMemory(MemoryBase)`, `AutosarField(FieldBase)`, `AutosarRegister(RegisterBase)`, `AutosarRegisterMap(RegisterMapBase)`, `C_AUTOSAR_TYPE_CONFIGURATION` — **no inheritance from, and no edit to, `c/elements/{field,memory,register,register_map}.py` or `export/base/*`** (their `__known_types`/`__find_field_from_interval` privates are name-mangled and stay as they are). `C_AUTOSAR_TYPE_CONFIGURATION` has exactly the keys `field`, `memory`, `module`, `register` (what `RegisterMapBase` reads), with `module` = the existing `c` `Module` view. |
| `registermap/export/c/platform_types.py` (new) | thin C wiring: name → `{registermap view class, module/memory/registermap/macro configuration dicts}` for `stdint` (existing `c` `RegisterMap`) and `autosar` (`AutosarRegisterMap`). `Output.generate` constructs the view from this wiring directly; the `"registermap-type"` key in the output configuration dicts is not read by the output classes and is not relied on. |
| `registermap/export/c/output/identifiers.py` (new) | `validate_autosar(registermap_view, registermap_name)`; raises `RuntimeError` |
| `registermap/export/c/output/templates/idiomatic/{memory,module,registermap}_autosar_template.h` (new) | autosar variants (see Export impact) |
| `registermap/export/c/output/{module,memory,macro,register_map}.py` | add an `AUTOSAR_*_TEMPLATE_CONFIGURATION` dict next to the existing one and an optional `configuration=` constructor argument defaulting to today's dict |
| `registermap/export/c/register_map.py` | `Output.generate`: select platform wiring, build view, validate, **then** `__create_directories`; method and imported names kept (unit tests patch `Output._Output__create_directories` and `register_map.*Templates`) |
| `registermap/export/common_cpp_c/output/*`, `export/base/*`, `export/cpp/*` | **no change** |
| `docs/exporter.rst` | document `--platform-types`, register-size restriction, registermap-name caller obligation, `--pack` recommendation, `Platform_Types.h` release note |
| `tests/ci/unit/export/c/**`, `tests/ci/unit/export/common_cpp_c/**` | new/updated unit tests |
| `tests/ci/export/c/` | golden files, fixture, C99 target, off-target round-trip tests |

## Domain model changes

None. No new persistent state, no io_model change, no address/size propagation change
(constitution §1–§4 untouched). The exporter only reads resolved values.

## Constraint interactions

None.

## API surface

CLI only:

```
export-map <map.yml> [-n NAME] c <output> [--pack N] [--include-prefix P]
                                         [--platform-types {stdint,autosar}]
```

- `stdint` is the default and reproduces today's output (FR-1, FR-2).
- No Python-library API is added; YAML is untouched (§6 N/A).

### Generated output shape (`autosar`)

Module header for register `ctrl` in module `m` of map `mymap`, 32-bit, fields `enable`
(bit 0) and `mode` (bits 4–7), bits 1–3 reserved:

```c
#include "Platform_Types.h"
#include "<prefix>/macro/extern.h"
#include "<prefix>/memory/memory.h"
#include "<prefix>/registermap.h"

MYMAP_OPEN_EXTERN_C

struct mymap_m_ctrl_t
{
  uint32 value;
};

#define MYMAP_M_CTRL_ENABLE_MASK   ((uint32)0x00000001UL)
#define MYMAP_M_CTRL_ENABLE_SHIFT  (0u)
#define MYMAP_M_CTRL_MODE_MASK     ((uint32)0x000000F0UL)
#define MYMAP_M_CTRL_MODE_SHIFT    (4u)

#pragma pack( 1 )          /* only when --pack is given */
struct mymap_m_t
{
  uint8 gap_ctrl[4];       /* only when preceding_gap_bytes != 0 */
  struct mymap_m_ctrl_t volatile ctrl;
};
#pragma pack()

MYMAP_CLOSE_EXTERN_C
```

`registermap.h` likewise emits its `#pragma pack( N )`/`#pragma pack()` pair only when
`--pack` is given.

Literal suffix by storage width: 8/16 → `u`, 32 → `UL`, 64 → `ULL`, always wrapped in a cast
to the register's platform type, so constants are correct on 16-bit-`int` targets and 64-bit
literals are not truncated (FR-3, FR-5, bit ≥ 32 AC). Shift constants are plain `<n>u`.
Reserved intervals and unnamed bits emit no constants (FR-5).

### Constant naming

`<REGISTERMAP>_<MODULE>_<REGISTER>_<FIELD>_{MASK,SHIFT}`, each part `str.upper()`; element
names as used by the existing templates.

## Alternatives considered

1. **A new `export-map` language (`autosar`)** — the original scope. Rejected by the user in
   favour of an option on `c`: memory space, module/register overlay, `--pack`,
   `--include-prefix`, and `OFF_TARGET_MEMORY` machinery is identical.
2. **Parametrise the existing module template** (context variables for types, branch on the
   bit-field struct inline). Rejected: bit-field structs vs wrapper+macros differ in
   structure, not just type names, so the template becomes a conditional maze, and every
   future edit risks the byte-identical default (FR-2). The module template is therefore
   forked. *Memory and registermap templates are also forked, a deliberate judgement call
   against the architecture reviewer's suggestion to parametrise memory:* parametrising
   needs new properties on the default `Memory` view and edits to default templates, which
   re-opens the default path for two tokens' worth of difference; ~35 duplicated lines were
   judged cheaper than that coupling. Revisit if a third platform mode appears **or when any
   default template changes** (that is when drift between the forks bites); each fork carries
   a comment cross-referencing its sibling, and a unit test asserts the shared structural
   lines (include guard, `OFF_TARGET_MEMORY` block) match.
3. **Bare `typedef uint32 mymap_m_ctrl_t;` instead of a wrapper struct.** Rejected: changes
   the meaning of every existing `<register>_t` type name (struct → scalar), loses the named
   per-register struct type, and makes member access differ between platform modes.
4. **`static const` objects for mask/shift.** Rejected for v1: constants must be usable in
   preprocessor and constant-expression contexts (array sizes, `case`, static initialisers),
   where C99 `static const` objects are invalid. Revisit if MISRA tooling is a driver.
5. **Pad non-power-of-2 registers (24 → `uint32`).** Rejected: struct grows beyond the
   domain model's layout and silently shifts following addresses (§9).
6. **Reuse `RegisterContiguousFieldIntervals` / make its helpers protected.** Rejected: would
   edit shared `export/base/`, which `c++` also consumes, to save ~15 lines. The autosar view
   walks each named field's own `bit_map.destination_intervals` instead (no
   `make_contiguous`, so unnamed/reserved intervals are simply absent).
7. **Share the platform-type mapping with `c++` now.** Deferred (requirements C++ note).
   The language-neutral helpers live in `common_cpp_c/platform_types.py` as a new, additive
   file so a `c++` follow-up imports them without changing `c++` output now; C-specific
   wiring (template names, config dicts, view classes) stays under `export/c/`. The C++
   exporter's `std::uint*_t` / `constexpr` shape means reuse is not automatic.

## Export impact

This *is* an export change; there is no domain-model change.

View classes (constitution §9: values derived from resolved model state, no address/size
computation):

- `AutosarRegister(RegisterBase)`:
  - `storage_bits` = `self._element.size_bits`;
  - `storage_type` = `AUTOSAR_UNSIGNED_TYPES[storage_bits]`;
  - `fields` = named fields only, ordered by LSB. For each field in
    `self._element["fields"].values()` the register-bit range is the single
    interval in `field.bit_map.destination_intervals`, using that interval's `.value` (a
    `frozenset` of bit indexes);
    `shift = min(bits)`, `mask = ((1 << size) - 1) << shift` via
    `field_mask_shift`. This is formatting of an already-resolved interval, the same data
    the default path matches fields to intervals with. A field whose destination map does
    not contain exactly one interval is rejected in validation.
  - `fields` returns a `RegisterFieldsIndirection` over per-field duck-typed dicts
    (`{"name", "size", "shift", "mask"}`, like the default path's `{"name", "size"}` dummy
    intervals), since `RegisterFieldsIndirection` instantiates `FieldType(item)` with one
    argument; `AutosarField` reads them via `element[...]`.
  - A register with no fields (e.g. just added, empty `source_intervals`) yields no `fields`
    and emits only its wrapper struct. (The default path raises `IndexError` for such a
    register in `make_contiguous`; that is existing behaviour and is not changed.)
- `AutosarField(FieldBase)`: `name`, `size`, `shift`, `mask`, and `type` (required by
  `FieldBase`'s abstract method; the least-width platform type for `size`, unused by the
  templates).
- `AutosarMemory(MemoryBase)`: `size_type` via `least_width_type(AUTOSAR_UNSIGNED_TYPES,
  memory_unit_bits)`; carries an `alignment` attribute like the default `Memory` so
  `Output.generate` can assign `--pack`. `memory_unit_bits > 64` is rejected in validation
  (not by `assert`, so `python -O` cannot let it through).
- Module/gap values (`preceding_gap_bytes`, `offset`, `address`) come from the existing
  `export/base` views unchanged. The existing `c` `Module` view is reused. The register/field
  view types reach the module template only through `AutosarRegisterMap` /
  `C_AUTOSAR_TYPE_CONFIGURATION` (`ModuleTemplatesBase` renders from
  `encapsulated_registermap.modules` and never reads the `module-type`/`register-type`/
  `field-type` keys); the autosar module configuration dict keeps those three keys only for
  shape parity with the default dict.

Templates: `memory_autosar_template.h` (`Platform_Types.h`; `uint32 const
allocated_memory_span`; otherwise as `memory_template.h`, including `OFF_TARGET_MEMORY`),
`module_autosar_template.h`, `registermap_autosar_template.h` (as `registermap_template.h`
with conditional pragma).

### Decisions on points the requirements left to design

| Requirements open question | Decision |
|---|---|
| Register shape | wrapper struct with `value` (Alternative 3) |
| Mask/shift form | `#define` (Alternative 4) |
| `macro/assert.h` under autosar | **not generated**: no generated file includes it; the `autosar` macro file list is `extern.h` only |
| Non-8-bit memory units | inherited: `exporter._require_byte_multiple_memory_unit` still applies; `AutosarMemory` base type follows least-width-≥ (24-bit unit → `uint32`); registers must still be 8/16/32/64 bits (FR-3) |
| Pinned AUTOSAR release | **not pinned**: generated code uses only `uint8/16/32/64`; `uint64` needs a `Platform_Types.h` from AUTOSAR 4.1.2 (2013-10-31) or later (verified in the R23-11 SWS), stated in `docs/exporter.rst` |
| `#pragma pack( None )` with `--pack` unset | the default path renders literal `None` in **both** `module_template.h` and `registermap_template.h` (existing quirk; the harness always passes `--pack 1`). Under `autosar` both autosar templates emit the pragma only when `--pack` was given. The default path is deliberately not fixed (FR-2). |
| C++ follow-up location | `common_cpp_c/platform_types.py` (additive, neutral) |

### Validation (`identifiers.validate_autosar`)

Called from `Output.generate` after building the autosar view and **before**
`__create_directories` (the call order in `generate` changes for the autosar path only; both
paths keep the method names). Raises `RuntimeError` (rust precedent
`export/rust/output/identifiers.py`; the requirements fix the type; note
`exporter._require_byte_multiple_memory_unit` raises `ConfigurationError`, which is not a
`RuntimeError` subclass — the two checks guard different things and the divergence is
accepted rather than introducing a dual-base exception for one option):

1. every register's `size_bits` ∈ {8, 16, 32, 64}, else error naming module + register
   (reads `size_bits` directly and runs before anything touches
   `AutosarRegister.storage_type`, so a 24/128-bit register yields this `RuntimeError`, not a
   `KeyError` from the type table);
2. `memory_unit_bits` ≤ 64;
3. every field has exactly one destination interval;
4. identifier validity: registermap name and every module/register/field name must be ASCII
   and match `[A-Za-z_][A-Za-z0-9_]*` once joined (`str.isidentifier()` alone accepts
   non-ASCII, which C99 macro names do not portably allow);
5. collisions, checked in two namespaces, each error naming both offenders:
   - **macro namespace** (upper-cased): every `…_MASK`/`…_SHIFT` name, the include guards
     `<REGMAP>_H`, `<REGMAP>_MEMORY_H`, `<REGMAP>_<MODULE>_H`, and
     `<REGMAP>_OPEN_EXTERN_C`/`<REGMAP>_CLOSE_EXTERN_C` (a module named `memory` collides with
     the memory guard; field `Ctrl` vs `CTRL`; register `a_b`+field `c` vs register
     `a`+field `b_c`);
   - **struct-tag namespace** (case-sensitive, not upper-cased): `<regmap>_<module>_<register>_t`,
     `<regmap>_<module>_t`, `<regmap>_t` and `<regmap>_MemorySpace_t` (module `m`/register
     `a_b` vs module `m_a`/register `b` collide whenever their fields differ; a module named
     `MemorySpace` collides with the memory-space struct; both are C redefinition errors the
     default path also has);
   - **struct-member namespace** within a module struct: register names and the generated
     `gap_<register>` padding members (a register literally named `gap_x` collides with the
     padding member for register `x`).

## Test plan

Unit (`tests/ci/unit/...`, mirroring layout):

- `export/common_cpp_c/test_platform_types.py`: type table, least-width rule, `field_mask_shift`
  incl. bit ≥ 32 and 64-bit full-width mask.
- `export/c/test_c_argument_parser.py`: default `stdint`; `autosar` accepted; `bogus` exits
  via argparse; bare `COptions()` defaults to `stdint`; `export-map c --help` lists the
  option (FR-1).
- `export/c/elements/test_autosar.py`: `AutosarRegisterMap` builds with
  `C_AUTOSAR_TYPE_CONFIGURATION`; storage type per size; `shift`/`mask` for a field not
  at bit 0 and a field at bit ≥ 32 in a 64-bit register; reserved intervals produce no field;
  field-less register yields no fields; memory `size_type` for 8/16/24/32/64.
- `export/c/output/test_identifiers.py`: 24-bit and 128-bit register → `RuntimeError` naming
  register; `memory_unit_bits` 128; `Ctrl`/`CTRL`; `a_b`+`c` vs `a`+`b_c`; module `memory`
  guard collision; struct-tag collision; non-ASCII name; `my-map` registermap name; field
  with ≠1 destination interval; valid map passes; `stdint` path performs no validation
  (the colliding map still exports); validation failure leaves the output directory empty (runs unpatched against a real temp
  directory, not with `__create_directories` mocked); struct-tag collision with
  `<regmap>_MemorySpace_t`; `gap_<register>` member collision; a 24/128-bit register
  raises `RuntimeError` (not `KeyError`).
- `export/c/test_c_register_map_output.py` (autosar): files exist; no `stdint` substrings;
  no other C integer type name (`unsigned`, `int`, `long`, `short`, `char`, `size_t`) in a
  type position; no bit-field `:` declarations; `Platform_Types.h` included; no
  `<stdint.h>`; `allocated_memory_span` `uint32`; `gap_*` `uint8`; no `macro/assert.h`;
  every generated constant starts with the upper-cased registermap name; with `--pack`
  unset **no** `#pragma pack` in **any** autosar file (module and registermap headers);
  with a non-default `--registermap-name`, `--pack` and `--include-prefix`, pragma /
  include / prefix structure equals the `stdint` output for the same options (FR-8).
- Module-header test: generated module header uses the autosar register view (wrapper
  struct, no bit-fields) when `autosar` is selected, proving `AutosarRegisterMap` reaches
  the module template.
- Fork-drift test: shared structural lines of `memory_template.h` and
  `memory_autosar_template.h` match.
- Packaging test: the three new templates load via `PackageLoader` (flit ships all files in
  the package directory; CI harnesses run against the built wheel).
- Default-path regression: fixture output equals the checked-in `golden/stdint/` files.

Integration / export harness (`tests/ci/export/c/`, constitution §8):

- **Task-1 prerequisite, before any production change:** capture default-path output for the
  fixture into `tests/ci/export/c/golden/stdint/` (fixture: register gap, empty module,
  reserved interval, field at non-zero bit; one run with `--pack 1 --include-prefix
  some/path`, one with no options).
- `golden/autosar/` for the same fixture (both option sets).
- `make … autosar-c99`: compile every generated `.c` and a C translation unit including all
  headers with `gcc -std=c99 -Wall -Wextra -pedantic -Werror`, with the stand-in
  `tests/ci/export/c/standin/Platform_Types.h`; independent expected offsets/masks/shifts
  hand-written in that TU via negative-array-size typedefs (C99 has no `_Static_assert`).
  Runs for `--pack 1` **and** `--pack` unset (the latter catches stray `#pragma pack( None )`).
- `make … autosar-tests`: existing Catch/C++17 pattern with `-D OFF_TARGET_MEMORY`: write a
  field via mask/shift and read back, neighbours unchanged; `offsetof` for 8/16/32/64-bit
  registers with `--pack 1`.
- Python-side test asserting the hand-written fixture values equal what the domain model
  resolves for the fixture YAML.

Before any "green" claim run all harnesses together (repo rule): C, C++, Rust, SVD, YAML;
`common_cpp_c` only gains a new file, but `c++` output must be confirmed unchanged.

## Open questions / risks

- **Unpacked misaligned layout.** With `--pack` unset the compiler's natural alignment
  applies; a `uint64` register at a non-8-aligned offset can acquire padding the domain
  model lacks, shifting later registers. Same limitation as the default path; `autosar` adds
  no compile-time offset checks (would need `<stddef.h>`). Mitigation: `docs/exporter.rst`
  recommends `--pack 1`; harness asserts offsets for the unpacked fixture only where the
  64-bit register is naturally aligned. Misaligned unpacked maps are compiler-defined and
  untested.
- **AUTOSAR Platform Types text** is now read (requirements Research notes). One consequence
  to document: mask/shift index the register integer with bit 0 = LSB and do not consult
  `CPU_BIT_ORDER`; MSB-first datasheets are mapped by the user when writing the register map.
- **Field-less register on the default path** still raises `IndexError` (pre-existing,
  out of scope); only `autosar` handles it.
- **Golden-file brittleness**: intentional per the requirements NFR.
- **Duplicated template lines** (Alternative 2) — three forked templates; reconsider a
  shared base if a third platform mode appears.
- **C++ follow-up** must still choose between wrapper struct + macros and a C++-idiomatic
  shape; only the neutral helpers are pre-positioned.
