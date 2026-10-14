# Design: Idiomatic Zig Export

Status: Approved
Implements: `requirements.md` in this directory

## Summary

Add `export/zig/`, a new package mirroring the existing `export/c/`/`export/cpp/`/`export/rust/`
structure (`arguments.py`, `options.py`, `register_map.py`, `elements/`, `output/`) and wired
into `export/exporters.py`/`export/arguments.py` exactly like the other three languages. Where
Rust renders reader/writer structs with explicit shift/mask accessor methods, Zig renders a
`packed struct` type per register whose field order *is* the bit layout — no manual shift/mask
needed to decode a value once it's in hand. The one place volatile access happens is a single
raw-integer volatile load/store per register (never a volatile pointer to the `packed struct`
type itself, per requirements.md Goal 3/FR-8); a `@bitCast` converts between that raw integer
and the packed-struct view on either side of the one volatile operation. A `Peripherals.take()
-> ?Peripherals` singleton (on-target) or `Peripherals.newOffTarget()` (off-target,
`build.zig`-option-gated) is the sole entry point, and — a deliberate difference from the Rust
exporter — the export produces a directly buildable Zig module (`build.zig` + `build.zig.zon`),
not just a source tree.

## Affected components

| Component | Change |
|---|---|
| `registermap/export/exporters.py` | add `"zig": ZigArgumentParser` to the `exporters` dict |
| `registermap/export/arguments.py` | add `"zig"` to the `languages` list |
| `registermap/export/zig/` (new) | `arguments.py` (`ZigArgumentParser(LanguageParser)`), `options.py` (`ZigOptions`), `register_map.py` (top-level `Output`), `elements/{field,memory,module,register,register_map}.py`, `output/{base,filters,identifiers,memory,module,peripherals,root,build}.py`, `output/templates/idiomatic/*.zig.jinja2` plus non-`.zig` `build_template.zig.jinja2`-style templates for `build.zig`/`build.zig.zon` |
| `tests/ci/unit/export/zig/` (new) | unit tests for the new view/output classes |
| `tests/ci/export/zig/` (new) | `zig build`-based reference compilation/test harness, sibling to `tests/ci/export/c/`, `tests/ci/export/cpp/`, `tests/ci/export/rust/` |
| `.gitlab-ci.yml` | new `zig-exporter-tests` stage analogous to `rust-exporter-tests`, plus a `ZIG_IMAGE_PATH` entry in `variables:` alongside the existing `CPP_IMAGE_PATH`/`RUST_IMAGE_PATH` |
| `registermap-zig-build` (sibling repo, outside this repo — already created, empty as of this design) | the Zig-toolchain CI image, following the `registermap-rust-build` convention exactly: `Dockerfile` extending `registry.gitlab.com/registermap/utility/registry-images/python-build:${PYTHON_BUILD_VERSION}` plus a Zig toolchain install, `.gitlab-ci.yml` with `build-image`/`release-image` stages, `CLAUDE.md` documenting the image's purpose — not part of this spec's `tasks.md` (a separate repo with its own history/release cycle), but a hard dependency this feature's CI stage needs published before `zig-exporter-tests` can run |
| `AGENTS.md` | document the `zig build`/`make` command to exercise the Zig harness, alongside the existing Rust entry |
| `docs/exporter.rst` | document the `zig` language option, its output tree, and the off-target build option |
| `specs/system/003-export-pipeline/{requirements,design}.md` | once shipped: update language list to include Zig (tracked as a task, not done by this spec) |

## Domain model changes

None — per constitution.md §9, the exporter only reads resolved state; identical note to the
existing C/C++/Rust designs (`specs/system/003-export-pipeline/design.md`,
`specs/features/completed/009-rust-export/design.md`).

## Rendering pipeline

1. CLI dispatch is identical to `c`/`c++`/`rust`: `MainParser` (`export/arguments.py`) builds
   one subparser per entry in `exporters.py`'s `exporters` dict.
2. The YAML file loads into a `RegisterMap` through the ordinary domain model — addresses,
   sizes, and bit ranges are already resolved before Zig generation starts.
3. `export/zig/elements/*.py` view classes wrap `RegisterMap`/`Module`/`Register`/`Field`,
   analogous to `export/rust/elements/*.py`:
   - `Field.type` reuses the same "smallest type that fits" logic as
     `export/rust/elements/field.py:Field.type` (bit size → `u8`/`u16`/`u32`/`u64`), and
     `Field.bit_offset` reuses the same `bit_map.destination_intervals`-derived computed
     property Rust already has.
   - `Register.type` carries the identical ceiling assertion Rust's `Register.type` has
     (`size_bits <= 64`, since the register is backed by a single scalar): a >64-bit register
     is out of scope for v1, same accepted limitation as Rust, for the same reason (real MMIO
     registers are essentially never wider than 64 bits).
   - Register/Module views reuse the same preceding-gap/byte-offset information the
     C/Rust exporters already derive (`export/base/register.py`'s `preceding_gap_bytes`) to
     compute each register's byte offset from its module's base address, per FR-3.
   - **Casing (FR-5), worked example:** given a `registermap` field named `ready_flag` and a
     register named `ctrl`, generated output is `.read().readyFlag` (camelCase field),
     `CtrlFields`/`CtrlWriteFields` (PascalCase types), and `MEMORY_SPAN_BYTES` in
     `memory.zig` (SCREAMING_SNAKE_CASE constant) — three `export/zig/output/filters.py`
     filters (`camel_case`, `pascal_case`, `screaming_snake_case`), versus the single
     `pascal_case` filter Rust's `output/filters.py` needed, since Rust's own snake_case
     method/field convention already matched `registermap`'s internal naming and Zig's does
     not.
   - **Naming-collision note:** `registermap`'s own `Module` domain concept (a group of
     registers) is unrelated to a Zig *module* (a compilation/import unit) — each
     `registermap` `Module` becomes one Zig *file* (`<module>.zig`), analogous to Rust's
     `<module>.rs`. Generated doc comments and this design's own prose keep the two concepts
     visibly distinct (e.g. "peripheral group" in generated comments) rather than let
     "module" silently mean two different things.
4. Rendering uses `TemplateBase`-style Jinja2 (`export/base/template.py`) with `.zig.jinja2`
   templates under `export/zig/output/templates/idiomatic/`; `output/*.py` classes decide
   which templates render to which output paths — one `<module>.zig` per module, `memory.zig`,
   `peripherals.zig`, a package-root `root.zig` (Zig's analogue of Rust's `lib.rs` — the file
   `build.zig` names as the module's `root_source_file`, re-exporting `Peripherals` and each
   generated module's namespace), plus `build.zig` and `build.zig.zon` — same division of
   responsibility as `export/rust/output/*.py` (`output/lib.py` → `output/root.py`,
   `output/peripherals.py`, `output/memory.py`, `output/module.py`), with two additions
   (`output/build.py`) that have no C/C++/Rust precedent (see Summary's "deliberate
   difference" note).
5. **Register access codegen**: per register, a `packed struct <Register>Fields` type with one
   `bool`/`uN` field per register field, in ascending bit-offset order — Zig's `packed struct`
   field order *is* its LSB-first bit layout per the language spec, so this type needs no
   manual shift/mask to decode once a value is in hand (unlike Rust, which has no
   compiler-guaranteed packed-struct layout to lean on and must shift/mask explicitly). The
   `.read()`/`.write()`/`.modify()` methods on the register's Zig-side handle type:
   - `.read() -> <Register>Fields`: one volatile load of the register's raw backing integer
     type (`*volatile u32`-style, sized per `Register.type`) through the confined primitive,
     then `@bitCast` into the packed-struct type. This is the pattern the actual Zig
     ecosystem has converged on for exactly this problem — a volatile pointer to a raw
     integer, `@bitCast` to/from a packed-struct view on either side of the one volatile
     access — per a detailed writeup of the same MMIO-in-Zig problem
     (https://www.scattered-thoughts.net/writing/mmio-in-zig/, researched while drafting this
     design) and the `microzig` embedded-Zig ecosystem project's `Mmio` wrapper, which uses
     the same raw-volatile-pointer-plus-bitcast shape rather than a volatile pointer directly
     to the packed type. This directly satisfies requirements.md Goal 3/FR-8: the packed
     struct itself is never behind a volatile pointer, only ever the target/source of a
     `@bitCast` applied to an already-loaded (or about-to-be-stored) plain value.
   - `.write(fields: <Register>WriteFields) void`: `fields` is an anonymous-struct-literal
     type (per requirements.md's resolved Open Question — see Alternatives considered) whose
     declared field defaults are each field's `reset_value` from the domain model
     (`core/io_model/_field.py`'s `reset_value`, already resolved and available on every
     `Field`) — so `.write(.{ .enable = true })` implicitly resets every other field to its
     hardware reset value, matching the same "writer starts from reset state" convention real
     SVD-derived generators (including Rust's `.write(|w| ...)`) already use, expressed here
     through Zig's native default-struct-field-value language feature instead of runtime
     logic. The literal is `@bitCast` to the raw integer type and stored through the one
     confined volatile primitive.
   - `.modify(fields: anytype) void`: one volatile load of the current raw value, `@bitCast`
     to the packed-struct type, then a comptime `inline for` over `fields`'s field names
     (`@typeInfo`/`@field` reflection — standard Zig idiom for "overlay a partial anonymous
     struct onto an existing value", the same mechanism `microzig`'s `Mmio.modify()` uses)
     overwriting only the named fields on the read value, `@bitCast` back to the raw integer,
     one volatile store. Exactly one volatile load and one volatile store per `.modify()` call,
     matching Rust's equivalent guarantee.
   - Exact `@bitCast`/`@typeInfo`/`@field` call syntax is confirmed against whichever Zig
     version this project pins (see Open questions) at implementation time — Zig's builtin
     call syntax for these operations has changed across releases (e.g. `@bitCast` used to
     take an explicit destination-type argument; newer releases infer it from context), so
     this design states the mechanism, not a syntax frozen against a version not yet pinned.
6. **`Peripherals` singleton** (`peripherals.zig`): on-target `Peripherals.take() ->
   ?Peripherals`, guarded by a single package-level atomic boolean flag (Zig's
   `std.atomic.Value(bool)`, compare-and-swapped exactly once — the Zig analogue of Rust's
   `AtomicBool`/`compare_exchange`), wrapping the register map's fixed base address as a raw
   pointer, confining the module's volatile-pointer construction to this one constructor's
   body. Off-target `Peripherals.newOffTarget() -> Peripherals` (gated by a `build.zig` option,
   see API surface) constructs the identical public type backed by plain, ordinary (non-atomic,
   non-volatile) per-register storage fields — simpler than Rust's off-target design, which
   needed `core::cell::Cell<T>` per register specifically to satisfy Rust's borrow checker;
   Zig has no equivalent compile-time aliasing check to route around, so an off-target register
   can just be a plain struct field.
7. **Package manifest (`build.zig`/`build.zig.zon`) — explicit write and metadata contract.**
   Raised by `architecture-reviewer` during review of an earlier draft of this design as two
   gaps needing an explicit decision rather than deferral: where `build.zig.zon`'s required
   metadata comes from, and whether repeat `export-map` invocations targeting the same output
   tree can silently clobber it.
   - **`.name`**: derived from `--registermap-name` (already an export option every language
     uses for naming — not new domain-model state). Zig's manifest format requires `.name` to
     be a valid bare Zig identifier, at most 32 bytes — stricter than a generic derived
     identifier, and `export/arguments.py`'s `--registermap-name` has no such validation
     today. Same class of risk as this design's "Derived-identifier validity/collisions" Open
     Question below, called out specifically here since that item doesn't currently name the
     package-manifest `.name` field as one of the places it bites. Because `.name` is only
     ever written once (see the write-once contract below), a second invocation targeting the
     same `<output>` tree under a *different* `--registermap-name` — the same
     multi-map-sharing-one-tree scenario `root.zig`'s merge question already covers, see Open
     Questions — leaves `.name` silently holding the first invocation's value with no error or
     update. Tracked alongside that same Open Questions entry rather than as a separate gap,
     since it's the same underlying "what happens when a second map targets an
     already-initialized output tree" question, just surfacing in a different file.
   - **`.version`**: `core/io_model/` has no version concept, and Goal 6 already establishes
     this isn't a publishable package with real release semantics — so `.version` is a fixed,
     deterministic literal (`"0.1.0"`) the exporter always emits identically, not derived from
     YAML content. This keeps output reproducible (same input → same output) without inventing
     versioning semantics this project doesn't otherwise have.
   - **`.fingerprint`**: emitted **absent** from the generated `build.zig.zon`, but this is
     **not** a "the toolchain fills it in transparently" claim — an earlier draft of this
     design made that claim and it's wrong. Verified directly against Zig's own source
     (`src/main.zig`, `src/Package/Manifest.zig`, fetched live for this correction): `zig
     build`'s root-package manifest parse runs with `allow_missing_fingerprint = false`
     (`cmdBuild`, `src/main.zig`) and is a **fatal parse error** — `"missing top-level
     'fingerprint' field; suggested value: 0x{x}"` — not a silent auto-fill.
     `allow_missing_fingerprint = true` only applies inside `cmdFetch` (`zig fetch`, a
     different command, for *dependency* manifests), which does not run against the root
     package `zig build` compiles. The real, correct workflow (confirmed against Zig's own
     tooling conventions, e.g. how `zig init`-style scaffolding is meant to be extended) is:
     generate `build.zig.zon` without `.fingerprint`; the *first* `zig build` against it fails
     with the error above, printing a valid suggested value; that value is pasted into
     `.fingerprint` once, by hand or by a scripted step, after which the file is stable and
     the write-once contract below protects it. This is a genuine one-time extra step this
     feature must account for, not an invisible convenience — see the Test plan and Open
     questions updates below for how the reference harness and real end users each handle it.
   - **Write-once, never-clobber contract**: `build.zig`/`build.zig.zon` are written only if
     they do not already exist in `<output>/`. This is a deliberate divergence from every other
     generated file in this pipeline (which are fully regenerated on every invocation, matching
     C/C++/Rust's existing contract) — necessary specifically because, unlike any `.c`/`.rs`/
     `.zig` source file, `build.zig.zon` accumulates state after generation that the exporter
     itself doesn't own: the `.fingerprint` value pasted in during the one-time bootstrap above,
     and any `.dependencies` a later `zig fetch --save` adds. Blind regeneration on a later
     `export-map` invocation would destroy both. `export/zig/output/build.py` checks for
     existing files before writing, the only `output/*.py` class in this pipeline that does so.
     When the write is skipped (the file already exists), `build.py` still appends its path to
     `self.created_files` — every other `output/*.py` class unconditionally does this after
     writing, and a skipped write shouldn't change the postcondition callers can rely on: the
     file exists, whether or not this invocation was the one that wrote it.
   - `memory.zig`/`peripherals.zig`/per-module `.zig`/`root.zig` are **not** given this
     write-once treatment — they follow the ordinary "fully regenerate every invocation"
     contract every other exporter's generated source already has, since nothing in them is
     meant to be hand-edited. `root.zig`'s cross-invocation merge behavior when multiple
     register maps share one `--module-prefix`-nested output tree (so a second invocation
     doesn't erase the first map's re-exports) is left as a `tasks.md`/implementation-level
     concern — the same class of carried-forward gap Rust's own approved design left open for
     `lib.rs`'s equivalent multi-crate-in-one-tree question, not a new category of risk.

## Constraint interactions

None directly — constraints are already applied as part of domain-model derivation before
export runs, identical to C/C++/Rust (`specs/system/002-constraints/`,
`specs/system/003-export-pipeline/`).

## API surface

CLI: `export-map <file> zig <output> [--registermap-name <name>] [--module-prefix <path>]`.
No `--pack` (doesn't apply — requirements.md FR-1). `--module-prefix` mirrors the flag name
Rust settled on (`export/rust/arguments.py`) for the same collision-avoidance role
`--include-prefix` plays for C/C++: when non-empty, generated `.zig` files are written under
`<output>/<module_prefix>/` and `root.zig` nests re-exports accordingly — same physical-
subdirectory consequence Rust's `--module-prefix` has for its own file-backed `mod` system
(`specs/features/completed/009-rust-export/design.md`'s task-11 addendum), even though Zig's `@import`
is plain relative-path-based and doesn't need Rust's inline-module-block machinery to achieve
it. Whether two register maps can coexist under one `build.zig`/`build.zig.zon` via two
different `--module-prefix` values targeting the same `<output>` tree is now answered by
Rendering pipeline step 7's write-once contract: yes — the first invocation creates
`build.zig`/`build.zig.zon` (once bootstrapped with a valid `.fingerprint`, see step 7) and
later invocations under a different prefix reuse them unchanged rather than each needing its
own output directory. What's still open is `root.zig`'s per-invocation re-export merge and
`.name`'s one-time-only derivation (both covered under Open questions below), not whether
coexistence is possible at all.

Generated public API: `Peripherals.take()` / `Peripherals.newOffTarget()` (build-option-gated);
`peripherals.<module>.<register>.read()` / `.write(.{ ... })` / `.modify(.{ ... })`; each
register's `<Register>Fields`/`<Register>WriteFields` packed-struct types expose named fields
directly (no separate per-field accessor method needed, since Zig's `packed struct` gives named
field access for free once a value is decoded — unlike Rust's reader/writer types, which need
one accessor method per field because Rust has no equivalent guaranteed-layout struct-as-bits
feature to lean on).

`build.zig` exposes a `b.option(bool, "off_target", ...)` (default `false`), surfaced to
generated code as `@import("build_options").off_target`, gating which `Peripherals` constructor
path `peripherals.zig` compiles — the Zig analogue of Rust's `off-target` Cargo feature and the
C/C++ exporter's `-D OFF_TARGET_MEMORY`.

## Alternatives considered

1. **Closure-based `.write(|w| ...)`/`.modify(|r, w| ...)`, mirroring Rust exactly** — rejected.
   Zig closures require an explicit capture-struct boilerplate shape with no equivalent to
   Rust's `|w| ...` sugar, so porting Rust's closure convention literally would be markedly
   less idiomatic in Zig than an anonymous-struct-literal API. Anonymous struct literals
   (`.{ .enable = true }`) are the pattern the real embedded-Zig ecosystem (`microzig`'s `Mmio`
   wrapper) already converged on for the same read/write/modify problem, which is what
   requirements.md's Open Question asked `design.md` to resolve toward.
2. **A volatile pointer directly to the `packed struct` type**, skipping the raw-integer
   `@bitCast` indirection — rejected per requirements.md Goal 3/FR-8: this is the exact pattern
   a currently-open upstream Zig issue (ziglang/zig#21033) documents as unreliable, and the
   `microzig`/`scattered-thoughts.net` prior art researched for this design both independently
   avoid it for the same reason. The one-raw-volatile-plus-bitcast indirection costs nothing at
   runtime once inlined (the `@bitCast` is a no-op reinterpretation, not a copy/conversion) and
   removes a real, cited correctness risk.
3. **Depending on `microzig` itself** rather than generating dependency-free code — rejected for
   v1, matching how the Rust exporter stays dependency-free (`vcell`/`volatile-register` were
   considered and rejected in `009-rust-export/design.md` for the same reason) and how C export
   needs nothing beyond `<stdint.h>`. `microzig` is real, credible prior art to design *against*,
   not a dependency to design *on* — pulling in a whole embedded framework for one MMIO-access
   pattern would be a much bigger commitment than this feature's scope justifies. Revisit only
   if a concrete need microzig would meaningfully address (e.g. interrupt vector tables, linker
   script generation) is ever in scope.
4. **`unsafe`-analogue "bare pointer" constructor instead of a `take()` singleton** — rejected
   per FR-4, same reasoning as Rust's identical Alternative 3: a `take()`-style singleton gives
   a real one-shot-aliasing guarantee a bare constructor does not.
5. **Not generating `build.zig`/`build.zig.zon` at all, matching Rust's actual (not
   originally-assumed) precedent of source-tree-only output** — considered after discovering,
   while drafting this design, that Rust export does not in fact generate `Cargo.toml`
   (`tests/ci/export/rust/Cargo.toml` is hand-maintained harness content, not exporter output;
   see requirements.md Goal 6's correction). Not adopted: the user was asked this exact
   trade-off directly during spec creation (Step 0) and explicitly chose "source tree + minimal
   `build.zig`" over "source files only" — a deliberate choice to give Zig more build-system
   scaffolding than the other three exporters currently produce, not an oversight to walk back.

## Export impact

N/A in the usual sense (this document *is* an export-impact addition). Once implemented,
`specs/system/003-export-pipeline/requirements.md`'s language list and `design.md`'s component
list should be updated to include Zig — tracked explicitly in `tasks.md`, not performed as part
of this design.

## Test plan

- Unit tests for `export/zig/elements/*.py` and `export/zig/output/*.py` under
  `tests/ci/unit/export/zig/`, mirroring however `export/rust`'s equivalent view/output classes
  are currently tested — one behavior at a time per this project's `tdd` skill.
- A reference `zig build`-based harness under `tests/ci/export/zig/` (sibling to
  `tests/ci/export/c/`, `tests/ci/export/cpp/`, `tests/ci/export/rust/`). Because a freshly
  generated `build.zig.zon` needs the one-time `.fingerprint` bootstrap described in
  Rendering pipeline step 7 before it builds at all, the harness's `Makefile` `all` target
  gets an explicit `bootstrap-fingerprint` step, run once per harness checkout (not per
  `export-map` invocation, since write-once means the file persists once bootstrapped):
  attempt `zig build`, extract the suggested `0x...` value from its expected failure output,
  patch it into `build.zig.zon`. Exact extraction mechanics (grep/sed on `zig build`'s stderr)
  are a `tasks.md`-level implementation detail, not fixed by this design — the requirement is
  that the harness proves the real, documented bootstrap workflow actually works end-to-end
  (constitution.md §8: a real toolchain, not a hand-maintained workaround), rather than
  sidestepping it the way `tests/ci/export/rust/Cargo.toml` sidesteps Rust having no
  manifest-generation step at all. `docs/exporter.rst` must document this same one-time step
  for real end users, not just the harness. Covering two tracks mirroring the existing
  on-target/off-target split:
  - **On-target compile check**: `zig build -Dtarget=<embedded-target-triple>` (a concrete
    triple chosen during implementation, e.g. a Cortex-M `thumb-freestanding-eabihf`
    equivalent — an implementation decision, not fixed by this design) against a small sample
    register map, exercising the volatile-containing on-target path without executing it (no
    hardware to run on, same limitation this project already accepts for on-target C/C++/Rust).
  - **Off-target behavioral tests**: `zig build test -Doff_target=true` on the host, actually
    exercising `.read()`/`.write()`/`.modify()` round-trip behavior against the
    plain-struct-backed `Peripherals.newOffTarget()`, since this path requires no target
    hardware.
- `.gitlab-ci.yml` gains a `zig-exporter-tests` stage analogous to `rust-exporter-tests`, run
  against a packaged wheel the same way (toolchain-image question flagged below).
- Requirements.md's acceptance criterion 4 (`c`/`c++`/`rust`/`zig` all report identical
  resolved addresses/sizes for the same register map) is an architectural invariant of
  "Domain model changes: None" (all four exporters read the same already-resolved domain
  model) rather than something Zig-specific to newly test — consistent with how
  `tests/ci/integration/test_exporter.py` doesn't currently run a cross-exporter comparison
  for `c`/`c++`/`rust` either. Not adding a new cross-exporter test class for this reason, but
  flagging it as a `tasks.md` judgment call if the reviewer/user wants that criterion literally
  exercised rather than left as an architectural guarantee.

## Open questions / risks

- **`root.zig` merge across invocations sharing one output tree (also covers `.name`'s
  one-time derivation, Rendering pipeline step 7).** `build.zig`/`build.zig.zon` now have an
  explicit write-once contract (Rendering pipeline step 7) that removes the clobbering risk
  for those two files, but that same write-once treatment means `.name` is derived from
  `--registermap-name` only on the first invocation and never revisited. `root.zig` itself is
  still fully regenerated every invocation (per that same step), so a second `export-map ...
  zig <output>` invocation under a different `--module-prefix` targeting an output tree that
  already has a `root.zig` from a prior invocation needs to merge re-exports rather than
  overwrite them. Both are the same underlying "what happens when a second map targets an
  already-initialized output tree" question — left as a `tasks.md`/implementation-level
  decision, the same class of carried-forward gap Rust's own approved design left open for
  `lib.rs`'s analogous multi-crate-in-one-tree question (`009-rust-export/design.md`'s "exact
  flag name is a judgment call" note), not a new category of risk.
- **Which Zig release to pin.** requirements.md's Open Questions already flags Zig's pre-1.0
  instability generally; `design.md` narrows it to a concrete implementation obligation:
  `tasks.md` must pin an exact Zig release (0.16 is the latest tracked release as of this
  writing) for both the exporter's generated-code assumptions (packed-struct/bitcast semantics,
  `build.zig` option API shape) and the CI toolchain image (`registermap-zig-build`'s
  `Dockerfile`), and record that pin somewhere durable (this spec directory or `AGENTS.md`)
  rather than leaving it implicit in whatever `zig` binary happens to be on a given machine.
- **CI toolchain image — resolved, not left to `tasks.md`.** Unlike Rust's own design (which
  left this genuinely open), the answer here is already established by an existing,
  independently-verified convention: `registermap-rust-build`/`registermap-gpp-build`/
  `registermap-python-build` are each a separate sibling repo publishing one versioned Docker
  image (`Dockerfile` extending the shared `python-build` base image plus that language's
  toolchain, a two-stage `build-image`/`release-image` `.gitlab-ci.yml`, released via git
  tags), referenced from this repo's `.gitlab-ci.yml` `variables:` as `<LANG>_IMAGE_PATH`
  (confirmed: `RUST_IMAGE_PATH: .../rust-build:0.2.0`). `registermap-zig-build` already exists
  as an empty sibling repo, so the pattern to follow is settled — what's still open is only
  the Dockerfile's actual content (which Zig toolchain install method, matching whichever
  version gets pinned above) and its own repo's `tasks.md`-equivalent work, which is out of
  scope for this spec's `tasks.md` (see Affected components).
- **`output/filters.py` casing coverage is wider than Rust's.** Rust's `pascal_case` filter
  (`export/rust/output/filters.py`) was the only casing filter Rust needed, because Rust's own
  snake_case method/field convention already matches `registermap`'s internal naming. Zig's
  FR-5 requires camelCase methods/fields *and* PascalCase types *and*
  SCREAMING_SNAKE_CASE constants — three filters, not one — so `export/zig/output/filters.py`
  is a larger surface than its Rust counterpart from the start; implementation should budget
  unit-test coverage accordingly rather than assuming Rust's single-filter precedent scales
  directly.
- **Derived-identifier validity/collisions**, the same class of risk Rust's design flagged and
  which only surfaced during Rust's actual implementation (`009-rust-export/design.md`'s
  "Casing-derived identifier collisions" addendum): nothing about Zig's casing conversion is
  inherently safer than Rust's `pascal_case` helper was — the same validation gap (two distinct
  `registermap` names folding to the same derived Zig identifier, or an identifier Zig itself
  rejects, e.g. one starting with a digit) should be designed for explicitly during
  implementation rather than rediscovered the same way.
