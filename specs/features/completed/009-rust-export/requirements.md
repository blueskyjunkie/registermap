# Requirements: Idiomatic Rust Export

Status: Approved
Author: Russell Smiley
Date: 2026-08-03
Related spec(s): [[003-export-pipeline]] (this feature extends it with a third language),
`specs/constitution.md`

## Problem statement

Teams building embedded/bare-metal firmware in Rust get no benefit from `registermap` today —
`export-map` only targets `c` and `c++` (`registermap/export/exporters.py`). A Rust-based
project using this library would have to hand-write register access code, reintroducing
exactly the manual-address-arithmetic, drift-from-hardware problem this project exists to
solve for C/C++.

## Goals

1. `export-map <file> rust <output>` exports a register map to a Rust source tree, mirroring
   the existing `c`/`c++` CLI shape (`registermap/export/arguments.py`,
   `export/exporters.py`).
2. Generated register access uses the idiomatic embedded-Rust reader/writer-closure
   convention (svd2rust-style: `.read()`, `.write(|w| ...)`, `.modify(|r, w| ...)` with typed
   per-field accessor methods) — not a raw port of the C exporter's compiler-defined-bitfield
   struct approach.
3. The one unavoidable `unsafe` operation (a volatile read/write through a raw pointer at a
   fixed hardware address — Rust cannot verify such a pointer's validity, so this is
   irreducible) is confined to a single, small spot in generated code. The public API surface
   firmware code calls is safe Rust, obtained via a `Peripherals::take() -> Option<Self>`
   singleton that can only succeed once, statically preventing aliased register access.
4. On-target and off-target builds are both supported, mirroring the C/C++ exporter's
   `-D OFF_TARGET_MEMORY` concept: on-target reads/writes real MMIO addresses through the
   confined unsafe primitive; off-target (host-side testing) uses a plain owned buffer with
   *no* unsafe at all, since it isn't touching a real hardware address.
5. Addresses, sizes, and bit layouts in generated Rust exactly match what the domain model
   already resolved — the Rust exporter is a consumer, not a second source of truth
   (constitution.md §9), exactly like the existing C/C++ exporters.

## Non-goals

1. No user-facing `std` vs. `no_std` choice in v1 — output is `#![no_std]` by default (the
   universal embedded case). A `std`-targeted variant is future work if requested.
2. Not generating a publishable Cargo workspace with its own CI/release tooling — output is a
   source tree (`src/`, a minimal `Cargo.toml`), analogous to the `include/`/`source/` tree
   C/C++ export produces, not a ready-to-publish crate.
3. No "unsafe field" concept (a field where arbitrary bit patterns are invalid and the
   accessor should itself be `unsafe`) in v1 — every field gets a safe accessor. Flagging
   specific fields as unsafe-to-set-arbitrarily is future work if the register map data model
   ever represents that.
4. Not replicating the C exporter's reliance on compiler-defined bitfield struct layout —
   Rust generation explicitly bit-shifts/masks instead. This is a deliberate, portable
   improvement over the C output's approach (C bitfield packing order is
   implementation-defined per the C standard), not a gap to fill later.
5. No unrelated CLI changes — `rust` joins `c`/`c++` in `exporters.py`'s dict and
   `arguments.py`'s `languages` list; nothing about existing `c`/`c++` behavior changes.

## User-facing behaviour

```bash
export-map mymap.yml --registermap-name mymap rust output/
```

Generated usage from firmware/test code:

```rust
let regs = mymap::Peripherals::take().unwrap();          // on-target: succeeds exactly once
regs.module1.ctrl.write(|w| w.enable().set_bit());
let ready = regs.module1.status.read().ready().bit();
regs.module1.ctrl.modify(|_, w| w.enable().clear_bit());
```

```rust
// off-target (host-side test), Cargo feature "off-target" enabled — no `unsafe` anywhere
let regs = mymap::Peripherals::new_off_target();
regs.module1.ctrl.write(|w| w.enable().set_bit());
assert!(regs.module1.ctrl.read().enable().bit());
```

## Functional requirements

- FR-1: `export-map <file> rust <output>` accepted; output directory created if not present
  (superseded by 014 TASK 10: a missing top-level directory raises `RuntimeError`), mirroring `c`/`c++`. No `--pack` option — Rust generation computes explicit bit
  offsets/masks rather than relying on compiler struct packing, so a packing-alignment flag
  doesn't apply. `--registermap-name` and an include/module-path-prefix analogue to
  `--include-prefix` are retained for multi-map coexistence in one output tree (exact prefix
  flag/behavior to be finalized in `design.md`/implementation).
- FR-2: Each register exposes `.read()` (returns a reader with one method per field, e.g.
  `.field_name().bit()` for 1-bit fields, `.field_name().bits()` for wider fields),
  `.write(|w| ...)` (closure over a writer with per-field setters:
  `.field_name().set_bit()`/`.clear_bit()`/`.bits(value)`), and `.modify(|r, w| ...)`
  (combines both, matching the standard svd2rust idiom).
- FR-3: Each module groups its registers, addressed via byte offsets computed from the
  module's resolved base address — the same gap/padding information the C exporter already
  derives (`preceding_gap_bytes` in `export/base/register.py`) is reused for Rust's offset
  computation rather than recomputed independently.
- FR-4: `Peripherals::take() -> Option<Self>` is the on-target singleton constructor,
  succeeding exactly once. A separate off-target constructor
  (`Peripherals::new_off_target() -> Self`, gated behind a Cargo feature, e.g. `off-target`)
  produces the same public type backed by an owned in-memory buffer, requiring no `unsafe` —
  the Cargo-feature gate is the Rust analogue of the C exporter's `-D OFF_TARGET_MEMORY`.
- FR-5: Generated method/field/type/constant names follow Rust convention (snake_case
  methods/fields, UpperCamelCase types, SCREAMING_SNAKE_CASE constants) regardless of the
  register map's own element-name casing — the exporter owns this casing conversion, the same
  responsibility the C exporter already has via its templates' `|upper` filters.
- FR-6: Rendered addresses/sizes/bit-ranges exactly match values the domain model already
  resolved when the YAML was loaded — no independent computation in Rust templates
  (constitution.md §9; mirrors FR-2 of `specs/system/003-export-pipeline/requirements.md`).
- FR-7: `rust` is registered as a peer language to `c`/`c++` in `export/exporters.py`'s
  `exporters` dict and `export/arguments.py`'s `languages` list.

## Non-functional requirements

- Generated Rust must compile on stable-channel `rustc`/`cargo`, `#![no_std]`, with the
  confined unsafe block as the *only* unsafe surface in generated code — no
  `#![allow(unsafe_code)]`-style blanket suppression needed anywhere else in the output.
- Per constitution.md §8 (tests are not optional): exercised against a real Rust toolchain the
  same way C/C++ export is exercised against a real C/C++ toolchain — via a reference
  compilation/test harness (see `design.md`), not just unit tests of the Python rendering code.
- Generated Rust *symbol* stability (struct/method/type names) becomes a compatibility surface
  for downstream firmware once shipped, the same way C/C++ generated symbols already are
  (`specs/system/003-export-pipeline/requirements.md`'s non-functional-requirements section) — a later design changing
  Rust output shape should call this out explicitly, same discipline as constitution.md §6
  applies to YAML.

## Acceptance criteria

- Given a register map YAML with one module containing one register with two fields, when
  exported with `rust`, then the generated crate compiles under `#![no_std]` and exposes
  `.read().<field>().bits()` / `.write(|w| w.<field>().bits(value))` for each field, with bit
  offsets/widths matching the domain model exactly.
- Given the `off-target` Cargo feature enabled, when `Peripherals::new_off_target()` is used,
  then register reads/writes operate on a local buffer and no `unsafe` block is required
  anywhere in calling/test code.
- Given `Peripherals::take()` is called a second time in the same on-target build, then it
  returns `None` — no code path exists that yields two live, aliasing handles to the same
  register block.
- Given the same register map exported to `c`, `c++`, and `rust`, all three report identical
  resolved addresses/sizes for every module/register/field — one shared source of truth
  (constitution.md §9), not three independent computations that happen to agree.

## Constitution compliance

- §6 (YAML backward compatibility): N/A — no YAML schema/serialization change; Rust export
  only reads the already-loaded domain model, same as the existing C/C++ exporters.
- §7 (match surrounding convention): as of `016`, `export/c/` and `export/cpp/` are themselves
  already snake_case with full type annotations (no legacy camelCase directories remain under
  `export/`) — so a new `export/rust/` package follows that same, already-established `export/`
  convention directly, not a "default to `core/`'s style since there's nothing to match"
  fallback.
- §8 (tests not optional): needs unit tests for new view/output classes *and* a real-toolchain
  reference harness, same as `c`/`c++`.
- §9 (exporter reads, never recomputes): directly Goal 5 / FR-6 above.

## Open questions

- Exact crate/module-path naming/prefix scheme for multiple register maps exported into the
  same output tree (mirrors `--include-prefix`'s collision-avoidance role for C/C++) — needs a
  concrete Rust-idiomatic answer (module path vs. crate name vs. both) during `design.md`.
- Whether generated code should depend on any external crate (e.g. `critical-section` for a
  more robust `take()` on multi-core targets) or stay dependency-free with a simple atomic
  flag — leaning dependency-free for v1, to be confirmed in `design.md`.
- CI toolchain: whether the existing C/C++ exporter-test image can also host a Rust toolchain,
  or a new image/stage is needed — resolved in `design.md`/`tasks.md`, not blocking for this
  requirements document.
