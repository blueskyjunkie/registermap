# Requirements: Idiomatic Zig Export

Status: Approved
Author: Russell Smiley
Date: 2026-09-17
Related spec(s): [[003-export-pipeline]] (this feature extends it with a fourth language),
[[009-rust-export]] (closest precedent — a newly added export target with an
idiomatic-target-language goal and an on-target/off-target build split),
`specs/constitution.md`

## Problem statement

Teams building embedded/bare-metal firmware in Zig get no benefit from `registermap` today —
`export-map` only targets `c`, `c++`, and `rust` (`registermap/export/exporters.py`). A
Zig-based project using this library would have to hand-write register access code,
reintroducing exactly the manual-address-arithmetic, drift-from-hardware problem this project
exists to solve for C/C++/Rust.

## Goals

1. `export-map <file> zig <output>` exports a register map to a Zig source tree, mirroring
   the existing `c`/`c++`/`rust` CLI shape (`registermap/export/arguments.py`,
   `export/exporters.py`).
2. Generated register access uses idiomatic Zig: `packed struct` types for register bit
   layouts (well-defined, LSB-first field order per the language spec — unlike C's
   implementation-defined bitfield packing) with named per-field access, not a raw port of
   the C exporter's compiler-defined-bitfield struct approach.
3. The actual hardware volatile access is confined to a single, small primitive per register
   — a raw-integer volatile load/store — never a volatile pointer taken directly to a
   `packed struct`-typed value. This is defensive, not purely stylistic: a currently-open
   upstream Zig issue (ziglang/zig#21033, https://github.com/ziglang/zig/issues/21033)
   documents `volatile` not being reliably respected in some edge cases of accessing
   packed-struct data through a volatile pointer (the specific case reported is a nested
   array of packed structs). A related, broader complaint about packed-struct-for-MMIO code
   generation (ziglang/zig#8981) was filed against an older compiler and has since been
   closed as fixed by later packed-struct semantics changes — so the packed-struct/volatile
   interaction has a real history of compiler bugs in this exact area, even though today's
   narrower open issue doesn't by itself prove every packed-struct-behind-a-volatile-pointer
   pattern is broken. Given a pre-1.0 language with no compatibility guarantee, staying off
   that pattern entirely — one raw integer volatile load/store, field decoding done
   afterward in plain (non-volatile) comptime/bit arithmetic — is worth the small amount of
   extra generated code regardless of which specific edge cases are or aren't currently
   triggered.
4. On-target and off-target builds are both supported, mirroring the C/C++ exporter's
   `-D OFF_TARGET_MEMORY` concept and the Rust exporter's `off-target` Cargo feature:
   on-target performs the confined volatile access at a real fixed hardware address;
   off-target (host-side testing — the Zig native target, exercised via `zig build test`)
   backs the same generated API with a plain owned buffer, selected through a `build.zig`
   option surfaced to generated code via `@import("build_options")` — not a second,
   independently-maintained copy of the address/layout logic.
5. Addresses, sizes, and bit layouts in generated Zig exactly match what the domain model
   already resolved — the Zig exporter is a consumer, not a second source of truth
   (constitution.md §9), exactly like the existing C/C++/Rust exporters.
6. Output is a buildable Zig module: a source tree plus a minimal `build.zig` (and
   `build.zig.zon` manifest) — enough to compile and exercise generated code in a reference
   test harness (constitution.md §8), not a publishable package with its own release
   tooling. **Correction (verified against the actual Rust exporter while drafting
   `design.md`):** this is *not*, as an earlier draft of this goal claimed, "analogous to
   what the Rust exporter already produces" — `export/rust/register_map.py`'s
   `Output.generate` only renders `memory.rs`/`peripherals.rs`/per-module `.rs`/`lib.rs`
   into `src/`; `tests/ci/export/rust/Cargo.toml`/`Cargo.lock` are hand-maintained files in
   the test harness, not exporter output. Generating `build.zig`/`build.zig.zon` directly is
   a deliberate choice for Zig specifically (confirmed with the user in Step 0 of spec
   creation: "Source tree + minimal build.zig"), going further than C/C++/Rust export do
   today, not a mirror of an existing precedent.

## Non-goals

1. No `std`-hosted-OS-targeted variant in v1 beyond the on-target/off-target axis in Goal 4 —
   on-target output targets a freestanding/embedded target triple by default (the universal
   embedded case, e.g. `thumb-freestanding-eabihf`); a hosted-OS-targeted build mode is
   future work if requested.
2. Not generating a publishable Zig package for a package index — output is a source tree
   plus minimal `build.zig`/`build.zig.zon` (more build-system scaffolding than C/C++/Rust
   export produce today, per the correction under Goal 6 — none of those generate a
   project/package manifest of their own), not a ready-to-publish package with its own
   versioning/release tooling.
3. No "unsafe/unchecked field" concept (a field where arbitrary bit patterns are invalid and
   the accessor should itself be flagged) in v1 — every field gets a plain accessor. Same
   non-goal `009-rust-export` carried for Rust; the register-map data model doesn't represent
   this yet for any exporter.
4. Not replicating the C exporter's reliance on compiler-defined bitfield struct layout — Zig
   generation uses `packed struct`'s well-defined layout instead. A deliberate, portable
   improvement over the C output's approach, same rationale as Rust Non-goal 4.
5. No unrelated CLI changes — `zig` joins `c`/`c++`/`rust` in `exporters.py`'s `exporters`
   dict and `arguments.py`'s `languages` list; nothing about existing exporters' behaviour
   changes.

## User-facing behaviour

```bash
export-map mymap.yml --registermap-name mymap zig output/
```

Generated usage from firmware/test code (illustrative — exact API shape finalized in
`design.md`):

```zig
const mymap = @import("mymap");

var regs = mymap.Peripherals.take() orelse unreachable; // on-target: succeeds exactly once
regs.module1.ctrl.write(.{ .enable = true });
const ready = regs.module1.status.read().ready;
regs.module1.ctrl.modify(.{ .enable = false });
```

```zig
// off-target (host-side test): `zig build test -Doff_target=true`
var regs = mymap.Peripherals.newOffTarget();
regs.module1.ctrl.write(.{ .enable = true });
try std.testing.expect(regs.module1.ctrl.read().enable);
```

## Functional requirements

- FR-1: `export-map <file> zig <output>` accepted; output directory must already exist (missing raises `RuntimeError`; only subdirectories
  are created), mirroring `c`/`c++`/`rust`. No `--pack` option — like Rust, Zig generation computes
  explicit layout via `packed struct` rather than relying on a separate packing-alignment
  flag. `--registermap-name` and an include/module-path-prefix analogue to
  `--include-prefix` are retained for multi-map coexistence in one output tree (exact
  naming/prefix scheme to be finalized in `design.md`).
- FR-2: Each register exposes `.read()` (returns a value with one named field per register
  field), `.write(value)` (accepts a struct literal covering the writable fields), and
  `.modify(...)` (read-modify-write) — matching the read/write/modify convention already
  established for Rust, adapted to idiomatic Zig (exact argument shape — anonymous struct
  literal vs. closure — to be finalized in `design.md`).
- FR-3: Each module groups its registers, addressed via byte offsets computed from the
  module's resolved base address — the same gap/padding information the C/Rust exporters
  already derive (`preceding_gap_bytes` in `export/base/register.py`) is reused for Zig's
  offset computation rather than recomputed independently.
- FR-4: `Peripherals.take() -> ?Peripherals` is the on-target singleton constructor,
  succeeding exactly once (returns `null` on a second call). A separate off-target
  constructor (`Peripherals.newOffTarget() -> Peripherals`), gated behind a `build.zig`
  option surfaced via `@import("build_options")`, produces the same public type backed by an
  owned in-memory buffer — the Zig analogue of the C exporter's `-D OFF_TARGET_MEMORY` and
  Rust's `off-target` Cargo feature.
- FR-5: Generated names follow Zig convention (camelCase methods/fields, PascalCase types,
  SCREAMING_SNAKE_CASE constants where Zig convention calls for one) regardless of the
  register map's own element-name casing — the exporter owns this casing conversion, the
  same responsibility the C/Rust exporters already have via their templates' filters.
- FR-6: Rendered addresses/sizes/bit-ranges exactly match values the domain model already
  resolved when the YAML was loaded — no independent computation in Zig templates
  (constitution.md §9; mirrors FR-2 of `specs/system/003-export-pipeline/requirements.md`
  and FR-6 of `specs/features/completed/009-rust-export/requirements.md`).
- FR-7: `zig` is registered as a peer language to `c`/`c++`/`rust` in
  `export/exporters.py`'s `exporters` dict and `export/arguments.py`'s `languages` list.
- FR-8: The single confined volatile access per register operates on the register's raw
  backing integer type (e.g. `u32`) via a volatile pointer to that integer type, never a
  volatile pointer to the `packed struct` type directly — named field access is a
  comptime/bit-arithmetic layer applied after that one raw load (before a store), per Goal 3.

## Non-functional requirements

- Generated Zig must compile on whichever Zig release this project pins (see Open
  questions — Zig has no 1.0 stable release as of this writing; 0.16 is the latest tracked
  release), for both a representative freestanding/embedded target triple and the native
  (off-target/test) target.
- Per constitution.md §8 (tests are not optional): exercised against a real Zig toolchain the
  same way C/C++/Rust export are exercised against their own toolchains — via a reference
  compilation/test harness (see `design.md`), not just unit tests of the Python rendering
  code.
- Generated Zig *symbol* stability (struct/method/type names) becomes a compatibility
  surface for downstream firmware once shipped, the same discipline constitution.md §6
  applies to YAML and the C/C++/Rust exporters already apply to their own generated symbols.

## Acceptance criteria

- Given a register map YAML with one module containing one register with two fields, when
  exported with `zig`, then the generated module compiles for a representative freestanding
  target and exposes `.read()`/`.write()`/`.modify()` with named field access, with bit
  offsets/widths matching the domain model exactly.
- Given the off-target build option enabled, when `Peripherals.newOffTarget()` is used, then
  register reads/writes operate on a local buffer and the code compiles/runs on the native
  (host) target with no freestanding-only construct required.
- Given `Peripherals.take()` is called a second time in the same on-target build, then it
  returns `null` — no code path exists that yields two live, aliasing handles to the same
  register block.
- Given the same register map exported to `c`, `c++`, `rust`, and `zig`, all four report
  identical resolved addresses/sizes for every module/register/field — one shared source of
  truth (constitution.md §9), not four independent computations that happen to agree.

## Constitution compliance

- §6 (YAML backward compatibility): N/A — no YAML schema/serialization change; Zig export
  only reads the already-loaded domain model, same as the existing C/C++/Rust exporters.
- §7 (match surrounding convention): `export/c/`, `export/cpp/`, and `export/rust/` already
  pair snake_case Python internals with output that follows the *target* language's own
  convention; a new `export/zig/` package follows that same established `export/` pattern
  (Python side snake_case; generated side follows Zig convention per FR-5).
- §8 (tests not optional): needs unit tests for new view/output classes *and* a
  real-toolchain reference harness, same as `c`/`c++`/`rust`.
- §9 (exporter reads, never recomputes): directly Goal 5 / FR-6 above.

## Open questions

- Exact module/package naming/prefix scheme for multiple register maps exported into the
  same output tree (mirrors `--include-prefix`'s collision-avoidance role for C/C++, and the
  open question `009-rust-export` left for Rust's crate/module-path scheme) — needs a
  concrete Zig-idiomatic answer during `design.md`.
- Which Zig release to pin/track for generated-code compatibility. Researched during this
  requirements pass: Zig has no 1.0 release yet; 0.16 is the latest tracked release as of
  this writing (2026-09), and its own release notes call out a breaking change to
  packed/extern struct field rules (pointer fields no longer permitted) versus prior releases
  (https://ziglang.org/download/0.16.0/release-notes.html — that page itself states neither
  an exact release date nor a "Beta"/stability label, so don't cite either as settled fact
  without re-checking) — the language's pre-1.0 instability is a real risk to generated-code
  compatibility that `design.md`/`tasks.md` must pin a concrete version against, not leave
  implicit.
- Whether `.write()`/`.modify()` should take an anonymous struct literal (shown in
  User-facing behaviour above) or a closure-based writer like Rust's, and how partial-field
  writes / read-modify-write semantics are expressed idiomatically in Zig — resolved in
  `design.md`.
- CI toolchain: whether the existing C/C++/Rust exporter-test image can also host a Zig
  toolchain, or a new image/stage is needed — resolved in `design.md`/`tasks.md`, not
  blocking for this requirements document.
