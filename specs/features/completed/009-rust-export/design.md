# Design: Idiomatic Rust Export

Status: Approved
Implements: `requirements.md` in this directory

## Summary

Add `export/rust/`, a new package mirroring the existing `export/c/`/`export/cpp/` structure
(`arguments.py`, `options.py`, `register_map.py`, `elements/`, `output/`) and wired into
`export/exporters.py`/`export/arguments.py` exactly like the existing two languages. Where C
renders one `#pragma pack`'d bitfield struct per register, Rust renders a reader/writer pair
per register with explicit bit-shift/mask accessor methods, addressed via computed byte
offsets rather than compiler struct layout. A `Peripherals::take()` singleton (on-target) or
`Peripherals::new_off_target()` (off-target, Cargo-feature-gated) is the sole entry point,
confining the crate's one unavoidable `unsafe` block to the on-target constructor.

## Affected components

| Component | Change |
|---|---|
| `registermap/export/exporters.py` | add `"rust": RustArgumentParser` to the `exporters` dict |
| `registermap/export/arguments.py` | add `"rust"` to the `languages` list |
| `registermap/export/rust/` (new) | `arguments.py` (`RustArgumentParser(LanguageParser)`), `options.py` (`RustOptions`), `register_map.py` (top-level `Output`), `elements/{field,memory,module,register,register_map}.py`, `output/{base,memory,module,peripherals,register_map}.py`, `output/templates/idiomatic/*.rs.jinja2` |
| `tests/ci/unit/export/rust/` (new) | unit tests for the new view/output classes |
| `tests/ci/export/rust/` (new) | Cargo-based reference compilation/test harness, sibling to `tests/ci/export/c/`, `tests/ci/export/cpp/` |
| `.gitlab-ci.yml` | new `rust-exporter-tests` stage, analogous to `c-exporter-tests`/`cpp-exporter-tests` |
| `CLAUDE.md` | document the `cargo`/`make` command to exercise the Rust harness |
| `docs/exporter.rst` | document the `rust` language option, its output tree, and the `off-target` feature flag |
| `specs/system/003-export-pipeline/{requirements,design}.md` | once shipped: update language list / non-goals to include Rust (tracked as a task, not done by this spec) |

## Domain model changes

None — per constitution.md §9, the exporter only reads resolved state; see
`specs/system/003-export-pipeline/design.md`'s identical note for C/C++.

## Rendering pipeline

1. CLI dispatch is identical to `c`/`c++`: `MainParser` (`export/arguments.py`) builds one
   subparser per entry in `exporters.py`'s `exporters` dict.
2. The YAML file loads into a `RegisterMap` through the ordinary domain model — addresses,
   sizes, and bit ranges are already resolved before Rust generation starts.
3. `export/rust/elements/*.py` view classes wrap `RegisterMap`/`Module`/`Register`/`Field`,
   analogous to `export/c/elements/*.py`. `Field.type` reuses the same "smallest type that
   fits" logic as `export/c/elements/field.py:Field.type` (bit size → `uint8_t`/`16`/`32`/`64`
   there; here, bit size → `u8`/`u16`/`u32`/`u64`), plus a new computed property giving the
   field's bit offset *within its register* (needed because, unlike C, Rust generation does
   not get free compiler-defined bitfield packing — it must emit explicit shift amounts).
   Register/Module views reuse the same preceding-gap/byte-offset information the C exporter
   already derives (`export/base/register.py`'s `preceding_gap_bytes` property) to compute each
   register's byte offset from its module's base address, rather than recomputing it.
4. Rendering uses `TemplateBase`-style Jinja2 (`export/base/template.py`) with `.rs.jinja2`
   templates under `export/rust/output/templates/idiomatic/`; `output/*.py` classes decide
   which templates render to which output paths (one `<module>.rs` per module, `memory.rs`,
   `peripherals.rs`, a crate-root `lib.rs`) — same division of responsibility as
   `export/c/output/*.py`.
5. **Register access codegen**: per register, a reader struct (`<Register>R`) and writer
   struct (`<Register>W`), each with one method per field computed from that field's bit
   offset + width:
   - Read: `(self.bits >> OFFSET) & MASK`, exposed as `.field_name().bits()` (or `.bit()` for
     1-bit fields, returning `bool`).
   - Write: `(self.bits & !(MASK << OFFSET)) | ((value & MASK) << OFFSET)`, exposed as
     `.field_name().bits(value)` (or `.set_bit()`/`.clear_bit()` for 1-bit fields).
   This is deliberately explicit rather than relying on any compiler-defined bitfield layout —
   a portable improvement over the C exporter's approach (C bitfield packing order is
   implementation-defined per the C standard; Rust's explicit masks are not), worth noting to
   reviewers as an intentional difference, not a shortcut.

   **Constraint discovered during implementation (task 8):** because the whole register is
   backed by a single scalar `bits: <Type>` field rather than C's per-bitfield struct layout,
   a register's resolved `size_bits` must fit in the largest supported scalar (64 bits) —
   `export/rust/elements/register.py`'s `Register.type` asserts this, mirroring the same
   `assert`-based "smallest type that fits" precedent already used by `Field.type` and
   `Memory.size_type`. Unlike C (which has no such ceiling — it packs arbitrarily-sized
   registers into a bitfield struct), a >64-bit register cannot be represented by this Rust
   design and will fail at export time. This is an accepted limitation for v1, consistent with
   real hardware MMIO registers (which are essentially never wider than 64 bits in practice),
   not a gap intended to be silently papered over; revisit if a concrete >64-bit register map
   ever needs Rust export.

   Every generated reader/writer accessor method (`.field_name()`, `.bits()`, `.bit()`,
   `.set_bit()`, `.clear_bit()`, and `.read()`/`.write()`/`.modify()` themselves) must carry
   `#[inline(always)]`. C bitfield member access already compiles to this same load/shift/mask
   sequence — the two approaches produce identical instructions once inlined, on any backend
   that pattern-matches shift+mask into a native bitfield-extract instruction (e.g. ARM
   `UBFX`) — but only if the accessor call chain actually collapses at the call site. Without
   `#[inline(always)]`, an unoptimized/debug build pays real per-field call overhead that
   equivalent C bitfield access wouldn't; with it, codegen is equivalent-or-better than C at
   every optimization level, for two concrete reasons beyond parity:

   - C's bitfield member access has an implementation-defined access width/count for the
     underlying storage — the standard doesn't guarantee how many loads/stores a compiler
     issues, which is a known correctness hazard for MMIO (write-1-to-clear bits, read-clears
     FIFOs). The explicit shift/mask here sits on top of one deliberately-sized
     `read_volatile`/`write_volatile`, so access width and count are fully controlled by the
     generator, not left to compiler discretion.
   - `.read()` issues exactly one volatile load; every subsequent `.field_name()` call
     operates on that already-loaded plain value, so extracting several fields from one
     register costs zero additional memory traffic and can't be re-issued as multiple volatile
     reads the way naive repeated bitfield-member access sometimes is.
6. **`Peripherals` singleton** (`peripherals.rs`): on-target `Peripherals::take() ->
   Option<Self>`, guarded by a single `static TAKEN: AtomicBool`
   (`compare_exchange`-based one-shot flag — no external dependency needed for a single-core
   one-time-at-boot take, per the "stay dependency-free" open question below), wrapping the
   register map's fixed base address as a raw pointer inside one `unsafe` block — the *only*
   unsafe code in the generated crate. Off-target `Peripherals::new_off_target() -> Self`
   (behind Cargo feature `off-target`) constructs the identical public type backed by an owned
   `[u8; SPAN]` buffer (`SPAN` = the domain model's resolved memory span, the same value the
   C exporter's off-target path already computes) — ordinary safe Rust, no unsafe required,
   since it isn't touching a real hardware address.

## Constraint interactions

None directly — constraints are already applied as part of domain-model derivation before
export runs, identical to C/C++ (`specs/system/002-constraints/`, `specs/system/003-export-pipeline/`).

## API surface

CLI: `export-map <file> rust <output> [--registermap-name <name>] [--module-prefix <path>]`.
No `--pack` (doesn't apply — see requirements.md FR-1). `--module-prefix` is the Rust analogue
of C/C++'s `--include-prefix`: it nests the generated module path (`mod <prefix>::<name>`
instead of `mod <name>`) so multiple register maps can coexist in one crate/output tree without
name collision — exact flag name is a judgment call for implementation to confirm doesn't
collide with a more idiomatic Cargo convention (e.g. feature-based or path-based module
nesting) before locking in.

Generated public API: `Peripherals::take()` / `Peripherals::new_off_target()` (feature-gated);
`peripherals.<module>.<register>.read()` / `.write(|w| ...)` / `.modify(|r, w| ...)`; per-field
`.field_name()` accessor methods on the reader/writer types returned by those calls.

## Alternatives considered

1. **Flat getter/setter methods** (`regs.set_ctrl_enable(true)`) instead of reader/writer
   closures — rejected: not the recognized idiom in the embedded-Rust ecosystem this feature
   is meant to serve (svd2rust/Cortex-M PAC convention), even though both are equally safe at
   the call site.
2. **Depending on an external volatile-access crate** (`vcell`, `volatile-register`) instead of
   `core::ptr::read_volatile`/`write_volatile` directly — rejected for v1 to keep generated
   code dependency-free, matching how C export needs nothing beyond `<stdint.h>`. Revisit if a
   concrete cross-core-aliasing-detection need arises that a dependency would meaningfully
   address.
3. **`unsafe fn new(base_address)` instead of a `take()` singleton** — rejected per an explicit
   requirement (FR-4): a `take()`-style singleton gives a real static aliasing guarantee that a
   bare unsafe constructor does not, and that guarantee is the whole point of confining unsafe
   in the first place.

## Export impact

N/A in the usual sense (this document *is* an export-impact addition). Once implemented,
`specs/system/003-export-pipeline/requirements.md`'s Non-goals ("Languages other than C and C++
are not currently supported") and `design.md`'s component list should be updated to include
Rust — tracked explicitly in `tasks.md`, not performed as part of this design.

## Test plan

- Unit tests for `export/rust/elements/*.py` and `export/rust/output/*.py` under
  `tests/ci/unit/export/rust/`, mirroring however `export/c`'s equivalent view/output classes
  are currently tested — one behavior at a time per this project's `tdd` skill, not written in
  bulk.
- A reference Cargo harness under `tests/ci/export/rust/` (sibling to the renamed
  `tests/ci/export/c/`, `tests/ci/export/cpp/`), covering two tracks that mirror the existing
  on-target/off-target split:
  - **On-target compile check**: `cargo build --target <embedded-target-triple>` (a concrete
    triple, e.g. `thumbv7em-none-eabihf`, chosen during implementation as a reasonable
    Cortex-M stand-in — this is an implementation decision, not fixed by this design) against
    a small sample register map, exercising the `unsafe`-containing on-target path without
    executing it (no hardware to run on, same limitation this project already accepts for
    on-target C/C++).
  - **Off-target behavioral tests**: `cargo test --features off-target` on the host, actually
    exercising `.read()`/`.write()`/`.modify()` round-trip behavior against the buffer-backed
    `Peripherals::new_off_target()`, since this path requires no target hardware or unsafe.
- `.gitlab-ci.yml` gains a `rust-exporter-tests` stage analogous to `c-exporter-tests`/
  `cpp-exporter-tests`, run against a packaged wheel the same way.

## Open questions / risks

- **Casing-derived identifier collisions/validity (discovered during task 8):**
  `export/rust/output/filters.py`'s `pascal_case` helper (splits a register-map element's own
  name on `_`, capitalizes each part, joins) has no uniqueness guarantee against the derived
  Rust identifier namespace — e.g. `"ctrl_reg"` and `"ctrl__reg"` both fold to `"CtrlReg"` even
  though the register-map's own name-uniqueness enforcement (constitution.md §5,
  `core/set/ElementSet`/`FieldSet`) treats them as distinct, legal names. It can also produce
  identifiers Rust itself rejects (e.g. a name starting with a digit after casing, like
  `"2nd_status"` → `"2ndStatus"`). Neither case is currently validated anywhere in the Rust
  export pipeline — it would only surface as a `rustc` compile error via the task-13 Cargo
  harness, not from any Python-side test. Tracked as a task-12 concern (the `output/register_map.py`
  driving code that walks the whole map and writes files is the natural place to validate
  derived-identifier uniqueness/validity before generation, since only there is the full set of
  sibling names visible at once) — not fixed as part of task 8's small `pascal_case` slice.
- `design.md`'s "Affected components" table should be updated to include `output/filters.py`
  once the `output/` package's final shape is known (currently slightly behind — noted here
  rather than blocking task 8).
- **On-target/off-target fork is deeper than "one unsafe block" implies (discovered during task
  9):** design.md's "Peripherals singleton" section frames the design as "confining the crate's
  one unavoidable unsafe block to the on-target constructor." In practice, Rust's raw-pointer
  `.add()` and `core::ptr::read_volatile`/`write_volatile` are each individually `unsafe fn` —
  every register `.read()`/`.write()`/`.modify()` call site needs its own small `unsafe {}`
  block around the volatile access (this is normal and matches how real svd2rust-generated PAC
  crates work: the *public* API is safe to call, but the *generated library code* itself
  contains many internal unsafe blocks, not literally one). Task 9's `export/rust/output/templates/idiomatic/module_template.rs.jinja2`
  implements the **on-target path only**: each register accessor holds a raw `*mut <Type>`
  computed via `unsafe { base.add(module_offset) }`, with `.read()`/`.write()`/`.modify()`
  wrapping their `read_volatile`/`write_volatile` calls in their own `unsafe {}` blocks (all
  three methods keep safe `fn` signatures — only their bodies use `unsafe`). Off-target
  (task 10) cannot reuse this same pointer-arithmetic path and still satisfy FR-4's "no unsafe
  anywhere" requirement, since `.add()` is unsafe regardless of whether the backing memory is
  real hardware or an owned buffer — off-target needs a genuinely different, safe-indexing-based
  internal implementation (e.g. indexing into an owned `[u8; SPAN]` buffer) behind the *same*
  public register-accessor type, selected via `#[cfg(feature = "off-target")]`/
  `#[cfg(not(feature = "off-target"))]`. **Correction (caught in task 9 review):** this cfg-gating
  cannot be confined to just the `.read()`/`.write()`/`.modify()` method *bodies* as originally
  phrased above — a bare `ptr: *mut T` field is itself only meaningful for the raw-pointer path,
  and dereferencing/advancing a raw pointer is `unsafe` in Rust regardless of what it points at,
  so an off-target build satisfying FR-4 ("no `unsafe` anywhere") needs the accessor struct's
  *field* (or an equivalent safe index/handle into the owned buffer) cfg-gated too, alongside
  `new()`/`new_off_target()`'s construction of it — not just the method bodies. This is task 10's
  work, building on top of task 9's on-target-only template rather than something task 9
  half-implements, but task 10 should expect to touch the struct/constructor shape, not only
  method bodies.
- **Off-target storage: per-register `Cell<T>`, not a shared `[u8; SPAN]` buffer (design
  refinement, task 10):** this design's "Peripherals singleton" section describes off-target as
  backed by "an owned `[u8; SPAN]` buffer." Implementing that literally with raw-pointer/byte
  arithmetic into one shared array would require *either* `unsafe` pointer arithmetic (defeating
  FR-4's "no unsafe anywhere" off-target requirement — `.add()` and pointer dereference are
  unsafe regardless of whether the backing memory is real hardware or a local buffer) *or* a
  safe-Rust disjoint-mutable-borrow-splitting scheme (`slice::split_at_mut` chains) that's
  substantially more complex to code-generate correctly for arbitrary register counts/widths, for
  no behavioral benefit given the actual off-target use case is per-register read/write/modify
  round-trip testing (design.md's own Test Plan), not contiguous-memory-image inspection. Task 10
  instead gives each off-target register accessor its own `core::cell::Cell<{{ register.type }}>`
  — completely safe (`Cell::get()`/`.set()` need no `unsafe`, no runtime borrow-panics like
  `RefCell`), no heap allocation (stays `#![no_std]`-friendly, no `alloc` dependency), and keeps
  the *public* types (`Peripherals`, `<Module>`, `<Register>`, `<Register>R`/`W`,
  `.read()/.write()/.modify()` signatures) byte-for-byte identical to on-target — only the
  register accessor's *internal* storage field differs
  (`#[cfg(not(feature = "off-target"))] ptr: *mut T` vs. `#[cfg(feature = "off-target")] cell:
  Cell<T>`), selected via `#[cfg]` on the field declaration, the constructor
  (`new(ptr)`/`new_off_target()`, also `#[cfg]`-split since they initialize different fields),
  and a `let bits = ...;` binding inside `read`/`modify` and a trailing statement inside
  `write`/`modify` (both approaches keep `read`/`write`/`modify` as ordinary safe `fn`s with
  internal `#[cfg]`-gated statements, not two full method-body duplicates). `Memory.span_bytes`
  (task 7) is still used — exposed as a public `MEMORY_SPAN_BYTES` constant in `memory.rs` for
  informational/documentation purposes — even though it's no longer a literal array bound.
  Verified end to end with `rustc`: compiled and ran both the default (on-target,
  `Peripherals::take()`'s one-shot semantics) and `--cfg feature="off-target"`
  (`Peripherals::new_off_target()`, full read/write/modify round-trips with zero `unsafe` and
  zero warnings) configurations against the same generated source.
- **`Peripherals::take()`/`new_off_target()` are mutually cfg-exclusive, not both always
  present (design refinement, task 10):** rather than defining both constructors unconditionally
  and hoping the unused one's internals compile away cleanly, `take()`/`steal()`/the `TAKEN`
  atomic flag are `#[cfg(not(feature = "off-target"))]` and `new_off_target()` is
  `#[cfg(feature = "off-target")]` — matching the usage examples in requirements.md, where
  on-target code calls `take()` and off-target code calls `new_off_target()` directly, never
  both in the same build. This also avoids a `BASE_ADDRESS` "never used" dead-code warning under
  the off-target feature, since that constant only has a reader (`steal()`) in the on-target
  build.
- **`steal()` is private, not `pub unsafe fn` like real svd2rust PAC crates (intentional,
  narrower scope — confirmed during task 10 review):** design.md's task-9 addendum justifies
  confining unsafety to one well-defined spot "consistent with real svd2rust-generated PAC crate
  convention." Real svd2rust output makes `Peripherals::steal()` a *public* unsafe escape hatch
  (so callers can bypass the one-shot `take()` guard deliberately, e.g. from an interrupt
  handler). This project's generated `steal()` is private, reachable only through `take()`'s
  `compare_exchange` gate — no public bypass at all. This is a deliberate, stricter choice, not
  an incomplete port of the svd2rust convention: neither FR-3 nor FR-4 requires a public escape
  hatch, and v1 has no stated use case (like interrupt-handler re-entry) that would need one.
  Revisit only if a concrete need for a public `steal()` emerges later.
- **Cross-file Rust scoping (`BASE_ADDRESS`, module types like `M1`) is unresolved as of task 10
  — explicit flag for task 11 (found during task 10 review):** `peripherals_template.rs.jinja2`
  references `BASE_ADDRESS` (defined in `memory.rs`) and each module's type (e.g. `M1`, defined
  in `<module>.rs`) by bare, unqualified name. Per this design's rendering pipeline (step 4,
  above), these are genuinely separate *files* in the generated crate, not textually `#include`'d
  the way C's exporter avoids this problem entirely. Rust requires explicit `mod`/`use` wiring for
  an unqualified name in one file to resolve against an item defined in another — nothing built so
  far (including the task-9/task-10 `rustc` verifications, which only compiled each template's
  output in isolation, never as a real multi-file crate) has exercised this. Task 11 (crate-root
  `lib.rs` tying modules together) must design this deliberately — e.g. `lib.rs` declaring
  `mod memory; mod peripherals; mod m1; pub use peripherals::Peripherals;` plus each generated
  file gaining the `use crate::memory::BASE_ADDRESS;`/`use crate::m1::M1;`-equivalent lines it
  needs — rather than discovering the gap as a `rustc` compile error during task 13's Cargo
  harness.
- **`--module-prefix` file-layout consequence (design decision, task 11):** when non-empty,
  `--module-prefix` causes `lib_template.rs.jinja2` to wrap all module declarations inline as
  `pub mod {{ module_prefix }} { mod memory; mod peripherals; mod <module>; ... }`. Per Rust's
  module system, file-backed `mod x;` declarations nested inside an inline module block are
  resolved relative to `<containing-file-dir>/<inline-module-name>/x.rs` — meaning when
  `--module-prefix` is non-empty, `memory.rs`, `peripherals.rs`, and every `<module>.rs` must
  physically be written under `<output>/<module_prefix>/` (a subdirectory), not directly under
  `<output>/`, for the generated crate to compile. Task 11 validates the template *content*
  renders correctly in isolation (via unit tests in `tests/ci/unit/export/rust/output/test_rust_lib_template.py`),
  but deliberately does not implement the directory-writing logic itself — that belongs to task 12
  (`output/*.py` file-path/directory construction). Task 12 *must* branch its output-path
  construction on `module_prefix` and write into that subdirectory when a prefix is given, or
  the resulting crate will fail to compile with a real `--module-prefix` value. Note that
  `super::`-relative imports (used in `peripherals_template.rs.jinja2`'s cross-file `use`
  statements) make the sibling templates themselves agnostic to this nesting depth — only
  `lib.rs`'s own `mod` declarations and task 12's file-writing need to know about `module_prefix`.
- **`modify`'s closure bound needs an explicit higher-ranked lifetime (discovered during task
  9):** `F: FnOnce(&mut W) -> &mut W` (single reference in, single reference out) elides fine
  under Rust's closure-sugar lifetime rules, but `modify`'s two-argument closure
  `FnOnce(&R, &mut W) -> &mut W` does not — `rustc` rejects it with E0106 ("missing lifetime
  specifier") because it can't infer which input the output borrows from. The fix, verified by
  compiling the generated code, is an explicit higher-ranked trait bound:
  `F: for<'a> FnOnce(&'a R, &'a mut W) -> &'a mut W`. Any future template touching a
  multi-reference closure signature should expect the same requirement.

- Need to trace `export/c/output/register_map.py`'s exact file-tree-construction wiring during
  implementation (not fully traced for this design) to replicate the same pattern faithfully
  for Rust rather than inventing a divergent one.
- CI toolchain: whether the existing C/C++ exporter-test image can also host a Rust toolchain
  (`rustup` + target triple) or a new image is needed — resolve during `tasks.md`
  implementation, not blocking for this design.
- `--module-prefix` (or whatever the final flag is named) needs a concrete decision on whether
  it maps to a Rust module path, a Cargo feature, or both — flagged above, not resolved here.
