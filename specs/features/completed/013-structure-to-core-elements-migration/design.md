# Design: `structure/elements/` → `core/elements/` Migration

Status: Reviewed
Implements: `requirements.md` in this directory

## Summary

Move `Field`, `Register`/`RegisterInstance`, and `Module` from `structure/elements/` into
`core/elements/`, in that order (bottom-up, following the actual import dependency graph — see
below, and note it runs *opposite* to `006`'s top-down `structured_name` assignment order,
which could otherwise be a confusing coincidence between the two paused/adjacent specs). Each
class's module is renamed to a private, underscore-prefixed file with its public name
re-exported from its package `__init__.py`, matching the convention every other `core/`
subpackage already uses (`core/bits/_bitmap.py`, `core/memory/_configuration.py`,
`core/elements/base/_element.py`, ...). No behavior changes; this is relocation plus a style
pass, done as three independently reviewable steps rather than one large commit.

## Dependency graph (determines migration order)

Confirmed by reading every `structure/elements/*/*.py` import block:

```
field/          (no dependency on register or module)
  ↑
register/       imports field (register/parameters.py: `from ..field import Field`)
  ↑
module/         imports register (module/module.py, module/parameters.py:
                 `from ..register import RegisterInstance`)
```

`field` is the leaf — it can move first with no cross-package import to fix on its own side.
Once `field` has moved (step 1) but before `register` has (step 2), `structure/elements/
register/parameters.py`'s `from ..field import Field` (a relative sibling-package import, valid
only while both live under the same parent) breaks, since `..` from `structure/elements/
register/` now resolves to `structure/elements/`, which no longer has a `field/` package under
it. Step 1 must therefore also rewrite that one line to the absolute
`from ....core.elements.field import Field` as part of the same commit — a temporary form that
exists only for the duration of the step-1→step-2 window. When `register` itself moves in
step 2, that import becomes a relative sibling import again (`from ..field import Field`, now
resolving under `core/elements/`), so the *net* diff across both steps, compared end-to-end,
looks unchanged (see the Affected components table) even though step 1's own commit does touch
that line. Same pattern applies to `module/{module.py,parameters.py}`'s
`from ..register import RegisterInstance` once `register` moves in step 2 — step 2 must rewrite
it to an absolute import as part of relocating `register`, and step 3 (`module` itself moving)
turns it back into a relative one.

This is the opposite direction from `006`'s `structured_name` assignment order
(`Module` → `Register` → `Field`, driven by which class's counter another class's creation
needs). The two are unrelated axes — one is "what data does creation need" or `006`, this one
is "what does the Python import graph require" — but worth stating explicitly since both specs
touch the same three classes and a reader skimming both could otherwise assume one order.

## Naming convention (per constitution.md §7, applied to bring these files into the `core/`
convention rather than preserve their old one)

Every existing `core/` subpackage follows the same shape: a private, underscore-prefixed
implementation module, with the public name re-exported from `__init__.py`:

| Existing precedent | Public name | Private file |
|---|---|---|
| `core/bits/` | `BitMap` | `_bitmap.py` |
| `core/memory/` | `MemoryConfiguration` | `_configuration.py` |
| `core/elements/base/` | `Parameter` | `_parameter.py` |
| `core/elements/base/` | `IdentityElement` | `_identity.py` |
| `core/` | `RegisterMap` | `_registermap.py` |

This migration applies the same shape:

| Old (`structure/elements/`) | New (`core/elements/`) |
|---|---|
| `field/field.py` (`Field`) | `field/_field.py` (`Field`) |
| `field/parameters.py` | `field/_parameters.py` |
| `register/register.py` (`Register`) | `register/_register.py` (`Register`) |
| `register/instance.py` (`RegisterInstance`) | `register/_instance.py` (`RegisterInstance`) |
| `register/interface.py` (`RegisterInterface`) | `register/_interface.py` (`RegisterInterface`) |
| `register/parameters.py` | `register/_parameters.py` |
| `module/module.py` (`Module`) | `module/_module.py` (`Module`) |
| `module/instance.py` (`ModuleInstance`) | `module/_instance.py` (`ModuleInstance`) |
| `module/interface.py` (`ModuleInterface`) | `module/_interface.py` (`ModuleInterface`) |
| `module/parameters.py` | `module/_parameters.py` |

Each package's `__init__.py` keeps the same re-export shape it already has today (e.g.
`structure/elements/register/__init__.py`'s `from .instance import RegisterInstance` /
`from .register import Register`), just pointed at the renamed private files.

## Affected components

| Component | Change |
|---|---|
| `registermap/structure/elements/field/{field.py,parameters.py}` | → `registermap/core/elements/field/{_field.py,_parameters.py}`, PEP-8 pass (snake_case locals/methods, type annotations) |
| `registermap/structure/elements/field/__init__.py` | → `registermap/core/elements/field/__init__.py`, import path updated |
| `registermap/structure/elements/register/{register.py,instance.py,interface.py,parameters.py}` | → `registermap/core/elements/register/{_register.py,_instance.py,_interface.py,_parameters.py}`. `_parameters.py`'s `from ..field import Field` ends up textually unchanged comparing the two *final* locations (both `field/` and `register/` are siblings under `core/elements/`, exactly as they were under `structure/elements/`) — but see the note below on the step-1→step-2 window, where this import is temporarily *not* `from ..field import Field` |
| `registermap/structure/elements/register/__init__.py` | → `registermap/core/elements/register/__init__.py`, import paths updated |
| `registermap/structure/elements/module/{module.py,instance.py,interface.py,parameters.py}` | → `registermap/core/elements/module/{_module.py,_instance.py,_interface.py,_parameters.py}`; same before/after-only note as `register/` above for `from ..register import RegisterInstance` |
| `registermap/structure/elements/module/__init__.py` | → `registermap/core/elements/module/__init__.py`, import paths updated |
| `registermap/core/elements/__init__.py` | Gains the re-exports `structure/elements/__init__.py` used to provide: `Field`, `Module`, `Register`, `RegisterInstance` |
| `registermap/core/_registermap.py` | `from ..structure.elements.module import Module` (`:36`) → `from .elements.module import Module` (shorter, since `elements` is now a direct child of `core/`, the package `_registermap.py` itself lives in) |
| `registermap/core/_parameters.py` | `from ..structure.elements.module import Module` (`:16`) → `from .elements.module import Module` |
| `registermap/structure/` (whole package: `__init__.py` + `elements/`) | Deleted once empty (Goal 6) |
| `tests/ci/unit/structure/elements/base/{test_id.py,test_parameter.py,__init__.py}` | → `tests/ci/unit/core/elements/base/` (the leftover gap from `2168115`, folded into this migration per Goal 2) |
| `tests/ci/unit/structure/elements/field/**` (including `parameters/test_*.py`) | → `tests/ci/unit/core/elements/field/**`, imports updated |
| `tests/ci/unit/structure/elements/register/**` (including `common/*.py` shared mixins, per CLAUDE.md) | → `tests/ci/unit/core/elements/register/**`, imports updated |
| `tests/ci/unit/structure/elements/module/**` | → `tests/ci/unit/core/elements/module/**`, imports updated |
| `tests/ci/unit/structure/` (whole tree) | Deleted once empty |
| `specs/system/001-domain-model-and-propagation/design.md` | `structure/elements/...` paths corrected to `core/elements/...` (retroactive spec — bring in line with reality) |
| `specs/system/004-io-model-migration/design.md`, `requirements.md` | Same path correction |
| `specs/features/completed/006-legacy-layer-structured-name-wiring/design.md`, `tasks.md` | Same path correction, needed before that paused work resumes |
| ~~`specs/features/007-cmsis-svd-import-export/design.md`~~ | **Stale (spec-reviewer audit)**: 007 no longer exists — it was later retired and split into `specs/features/completed/014-cmsis-svd-export/` and `specs/features/015-cmsis-svd-import/`, both authored after this migration landed and already using `core/elements/...` paths throughout, so neither needed this correction |
| `specs/features/008-pdf-datasheet-register-import/design.md` | Same path correction |
| `[[specs/features/010-register-field-data-type]]` | Same path correction |
| `specs/features/011-register-value-assignment-block-write/design.md` | Same path correction |
| `specs/templates/design-template.md` | Example paths updated to `core/elements/...` |
| `CLAUDE.md` | "Architecture" and "Mixed naming/style conventions" sections updated: `structure/elements/` references become `core/elements/`; the "older/camelCase vs. newer/snake_case" framing is retired for these classes since they're now on the newer side (though the *public method* naming caveat from Open Questions may still apply — see below) |

## Domain model changes

None. `__coreData`'s `Parameter`-dict structure, the Observer/Observable wiring, and every
class's public property API are unchanged in shape — this migration is orthogonal to `004`'s
pydantic-wrap direction (per Non-goal 1) and to `006`/`012`'s in-progress work.

## Decision: public method naming (`requirements.md` Open Question 1)

Resolved for this spec: **do not rename** `Module.addRegister`/`Register.addField`/
`RegisterInstance.addField` as part of this migration. Reasoning: this migration's whole value
is being a low-risk, behavior-preserving move (Non-goal 1/2) reviewable as pure code motion;
bundling a breaking Python-API rename into the same change conflates two different kinds of
risk and two different kinds of review (does the move preserve behavior? vs. is breaking public
callers acceptable?). The PEP-8 pass in Goal 4 applies to locals, private methods
(`__decodeModule` → `_decode_module`-style, matching `_parameter.py`'s existing
`from_yaml_data`/`to_yaml_data` cascade), and constructor parameter names
(`memorySpace` → `memory_space`) — not to already-public method names. If
`addRegister`/`addField` renaming is wanted, it should be its own follow-up spec so it can be
reviewed and released as the breaking change it is, on its own.

## Alternatives considered

1. **One large commit moving all three classes at once.** Rejected: even though this is pure
   code motion (no behavior change), the dependency-graph analysis above shows each step also
   requires fixing the *next* package's import of the one just moved — three smaller, ordered,
   independently-green commits (field → register → module) are easier to review and bisect than
   one large diff, and match `004`/`006`'s established per-class incremental philosophy even
   though the underlying risk profile (motion vs. behavior change) differs.
2. **Keep `structure/elements/` as a re-export shim** (empty modules that just
   `from ...core.elements.module import Module`) instead of deleting it outright, to avoid
   breaking any external code importing the old path directly. Rejected: `registermap/__init__.py`
   does not export any element class from `registermap.structure.elements.*` (only `RegisterMap`/
   `load`/`save`), and no docs reference the internal path — per Problem statement, this was
   never part of the documented public API, so a compatibility shim would preserve an
   accidental, undocumented surface at the cost of leaving the deprecated package around
   indefinitely (Goal 6 explicitly wants it gone).

## Export impact

None — confirmed by inventory (see `requirements.md` Problem statement / this spec's own
research): `registermap/export/` does not import `structure.elements` in any production file.
`export/base/*` view classes duck-type against whatever `Module`/`Register`/`Field` instances
they're handed; nothing there needs updating.

## Test plan

- After each of the three ordered steps (field, then register, then module — see Dependency
  graph), the full `tests/ci/unit` suite must import cleanly and pass before moving to the next
  step — this is the practical enforcement of "tree is import-valid after every step."
- `tests/ci/unit/core/elements/{base,field,register,module}/` exists, mirrors
  `registermap/core/elements/{base,field,register,module}/`, and every test that existed under
  the old `tests/ci/unit/structure/elements/` path still exists and passes (relocated, not
  rewritten — this is not the place to also rewrite test assertions).
- `tests/ci/unit/structure/` and `registermap/structure/` are both absent after the final step.
- `ruff format --check`, `ruff check`, `mypy registermap` clean; `pytest --cov=registermap
  --cov-report=term-missing tests/ci/unit tests/ci/integration` at or above the 90% floor.
- `make -C tests/ci/export/c all` and `make -C tests/ci/export/cpp all` pass unchanged (Export
  impact: none, but verified, not assumed, since these build against a packaged wheel).
- Spot-check: every file:line reference in the spec-doc list under Affected components
  resolves to a real file at that path after migration (mirrors `requirements.md`'s own
  acceptance criterion for `006`).

## Open questions / risks

- `ModuleInstance` (`module/instance.py` → `module/_instance.py`) appears unused outside its
  own tests today (confirmed: only `tests/ci/unit/structure/elements/module/test_module_instance.py`/
  `test_module_multiple_instances.py` reference it in current code, plus `007`'s draft design
  naming it as "a promising fit" for future SVD work). Per Non-goal 4, it moves as-is; this is
  flagged, not acted on, in case whoever implements `tasks.md` wants to raise it separately.
- The naming-convention table above (public name → `_private_file.py`) is proposed to match
  existing `core/` precedent exactly; if implementation surfaces a reason a particular file
  shouldn't follow it (e.g. `interface.py`'s `abc.ABCMeta` classes, which arguably aren't
  "private implementation" the same way `_configuration.py` is), that's a legitimate deviation
  to make explicitly in `tasks.md`, not a reason to abandon the convention for the rest.
- Confirmed via `git mv`-style moves (not delete+recreate) so `git log --follow`/blame remain
  usable — stated as a firm implementation requirement for `tasks.md`, not left open.
