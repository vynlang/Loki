# Proposal to Vyn: five asks, measured against 0.7

> **Revision 2** of the Loki proposal. Revision 1 was written against a corpus of C++ and a subset of a
> language that does not exist; this one is measured against `vynlang/vyn@a1fac03` (2026-12-04), read
> only. Three of the four original asks rested on assumptions that checking upstream disproved. One was
> right. Two new ones replace them.
>
> Every number below carries its tier: **measured** (a command reproduces it), **inferred** (an argument
> over measured numbers, could be wrong), **unknown** (no measurement exists in the read-only scope).

## 0. What changed

| Rev 1 ask | Status now | Why |
|---|---|---|
| 1. checked shared-ownership type | **ACCEPT** | Vyn ships `unique_ptr` only; 0 shared ownership in `std/` or `selfhost/`; the 7.x roadmap has no entry for it |
| 2. RAII guard for locks | **CLOSE** | Vyn already has RAII (`~T()` runs at scope exit, `docs/Ownership/Ownership_Model.md:10`), and `std/` has **0** `Mutex`/`Atomic`/`thread`, so there is nothing to guard. The lock problem was an artefact of Loki’s subset |
| 3. `this` through a C trampoline | **DEFER to 7.x** | blocked twice over: `spec/deferred.md` §2.2 (no function pointers) and §2.3 (0.7 deliberately locks no ABI; virtual calls across Vyn↔C++ do not work today) |
| 4. must-use error channel | **NARROW** to `expected` | exceptions are dropped (`spec/dropped.md` §2.3); `std/expected.vyn` exists with 14 uses and **0** `must_use` |
| — | **NEW: `unverified` migration contract** | 1 724 `unsafe` blocks have to become `unverified` (I3b), and `has_mutable` is a boolean, so migrating can silently erase a live borrow (spec §7.3 documents the trap) |

## 1. What the measurement actually says

Read-only run at `a1fac03`, stage 1 built from the same commit (driver SHA-256 `C93637A7…C9EE`):

| | sites | A | B1 | B2 | C1 | C2 | files |
|---|---|---|---|---|---|---|---|
| `selfhost/` (compiler) | 5 608 | 5 481 | 109 | 0 | 0 | 30 | 31 |
| `std/` | 179 | 179 | 0 | 0 | 0 | 0 | 13 |
| **total** | **5 787** | 5 660 | 109 | 0 | 0 | 30 | 44 |

**Measured.** A is 97.8% of sites, and 99.3% of A is one thing — going through a pointer: indexing
3 128, C-style cast 1 536, declaration 577, arithmetic 127, `reinterpret_cast` 76. **Inferred:** the
leverage is a checked way to reach memory (slice / index / arena), not a stronger borrow checker; a
borrow checker that sees 1 663 `unsafe` blocks has nothing to say about code *inside* them.
**Unknown:** how many of those 5 444 sites a Vyn-level abstraction could actually absorb.

Two corrections to revision 1, because they change what may be claimed:

- **The corrected `A%` of C++ is 49–59%, not “≈49%”.** Weighting each corpus by its own audited
  precision gives 54.3%; applying the pooled precision gives 59.1%; using only the two older Poco samples
  gives 49.1%. The 50% kill threshold sits *inside* that range, so the kill test is **inconclusive**, not
  passed. What survives: syntax-only labelling over-calls `A` by at least 10 points, and the misses are
  type-level.
- **The 4 missed bugs were 3 of 4 `Local`, not 2 of 4.** `b06`, `b07`, `b10` are all `Local<Value>`;
  only `b09` is an unrelated temporary-binding case.

None of the five asks below depends on the kill test. That is deliberate: they rest on the Vyn
measurement, not on the C++ one.

## 2. The five asks

### Ask 1 — ACCEPT: a shared-ownership handle

**Spec text (proposed, for `spec/ownership.md`):**

> `shared<T>` is an owner of a heap `T` whose lifetime is the number of live `shared<T>` handles. Copy
> increments, the last drop decrements to zero and calls `~T()`. `shared<T>` is a **declared** capability:
> the ownership graph is known statically, and the audit class reports it as `G`, never as `A`.
> `shared_ptr` and `AutoPtr` spellings are not introduced; this is a std type with a declared capability,
> not a new keyword.

**Fixture (lives in Loki, `fixtures/shared/`):** a handle stored into a struct field, passed to a callee
with unknown effect, and returned out of its scope token — the three shapes that defeated Loki’s
classifier (`b06`, `b07`, `b10`). Each must check; each fails today when the handle is spelled without a
qualified type name.

**Projected site delta: measured basis, projection, caveat.** On Vyn itself the delta is ≈0 today:
`std/` + `selfhost/` contain 0 shared-ownership declarations and 6 refcount-ish identifiers (**measured**).
The ask is not about existing sites; it is about code that cannot be written at all.
**Unknown:** how many future FFI call sites would need it.

**What cannot be claimed:** that 109 B1 sites or 5 660 A sites would drop. They would not.

### Ask 2 — CLOSE: the RAII lock guard

Closed because it is already true. `~T()` runs at scope exit
(`docs/Ownership/Ownership_Model.md:10`, `docs/Standard_Modules/UniquePtr.md:126`,
`docs/Standard_Modules/IO.md:177`), and a guard is a two-line `unique_ptr` wrapper — no language support
needed. The blocker in Loki’s port was that its subset had no destructors and no mutex: the port
hand-rolled `pthread_mutex_lock`/`unlock` across 8 exits and the checker stayed silent. **Measured:**
`selfhost/` + `std/` contain 0 occurrences of `Mutex`, `Atomic`, `thread` or `pthread`. There is no lock
in Vyn 0.7 to guard.

If 7.x adds threads, reopen it as a **std** question, not a language one: ship `sync::Mutex` with an RAII
guard and a safe `lock() -> Guard`.

**What cannot be claimed:** that Vyn is data-race safe. It is single-threaded by absence, not by design.

### Ask 3 — DEFER to 7.x: `this` through a C callback

Two upstream decisions block it, both deliberate:

- `spec/deferred.md` §2.2: function pointers are not parsed (`int32 (*fp)(int,int) = add;` is a parse
  error, and there are 0 such declarations in `selfhost/`). Without a function pointer there is no
  callback to hand to C.
- `spec/deferred.md` §2.3: 0.7 locks no ABI on purpose. Vtable symbols are Itanium-shaped names over an
  MSVC-shaped signature, with no RTTI pair and no `this`-adjustment thunks, and the spec states that
  passing a class with virtuals, or calling virtuals across Vyn↔C++, **does not work today**.

Reopen condition, quoted from the spec: an FFI use case that needs a virtual call or a polymorphic object
in a C/C++ library, plus one committed ABI pinned by an ABI fixture.

**Measured:** 0 `pthread` sites in `selfhost/` + `std/`; the whole ask comes from one C++ module.
**Unknown:** everything about the calling convention — that is exactly what §2.3 defers.

### Ask 4 — NARROW: `must_use` on `expected`

**Spec text (proposed):**

> A value of type `expected<T, E>` must not be discarded. `e;` as a statement is a diagnostic; the
> explicit form is `discard e;`, a compile-time no-op that records the intent. Existing diagnostic kind,
> no new mechanism.

**Fixture (Loki):** one rule, `L0160` — an `expected` returned by a call and dropped; the positive twin
binds it or `discard`s it. Loki’s checker already has the shape (`L0150` unused place), so this costs one
rule, not a new pass.

**Projected site delta.** 14 `expected<` uses in `std/` + `selfhost/`, 0 of them `must_use`
(**measured**); the projection is ≤14 new diagnostics, all fixable by `discard`. That is an **upper
bound, not a promise**: a discarded result may also be pointless and simply deleted.

**What cannot be claimed:** that this finds real bugs. It prevents a silent drop; whether a given drop is
a bug is context.

### Ask 5 — NEW: make the `unverified` migration safe before it happens

This is the only ask about a *defect*, not an absence. I3b moves 1 724 `unsafe` blocks to `unverified`,
and `spec/ownership.md` §7.3 already documents how that can go wrong:

> `has_mutable` is a **boolean**, not a counter. If `check_borrow` ran fully and passed, it would set
> `has_mutable = 1` over a live mutable borrow in an outer scope; when the block exits, release sets it to
> 0 — the outer borrow disappears from the analysis and a later assignment is no longer caught.

**Ask:** (a) turn `has_mutable` into a depth counter *before* the migration, not after; (b) have
`--audit-unsafe` report every `unverified` block as a site, so the migration budget is visible and cannot
shrink silently; (c) announce the C1 tightening (§7.4) as a breaking change for code that moves a
variable inside `unsafe` today — `unverified` keeps the MIR guard, so programs that compile now will be
rejected after migration.

**Fixture (Loki, mirrors upstream `hir/move/`):** the spec’s own example —
`for (i = 0; i < 3; i = i + 1) { unsafe { move(i); } }` compiles today and is rejected under
`--audit-unsafe` at `3:28`.

**Projected site delta:** 1 724 blocks, 109 B1 sites surface, 0 B2 sites (**measured** at `a1fac03`).
**Unknown:** how many of the 109 are real bugs rather than the conservatism that produces 85 of them.

## 3. What this proposal does not ask for

- **No C++ retrofit.** Retrofitting was measured (49–59% corrected) and the result is inconclusive; it is
  the reason for none of the asks here.
- **No GC or V8 change.** Handles are one instance of Ask 1, not a special case.
- **No new syntax.** Every ask is a std type with a declared capability (1), a diagnostic (4), or a
  correctness fix inside an existing mechanism (5).
- **No change to `unsafe` semantics.** Ask 5 keeps `unverified` = B1-only, as specified.

## 4. Acceptance gate

A feature is accepted when, on a pinned commit and a pinned driver:

1. the spec text lands with a fixture the compiler rejects in the negative case and accepts in the
   positive case — in upstream’s own corpus, not ours;
2. `--audit-unsafe` shows the projected delta and no class regresses;
3. the migration cost is written down before any flag changes meaning.

`diagnostics=2` (the two files upstream does not parse) stays as the arithmetic threshold of the audit
gate; a change in that number is a deliberate commit, never a silent drift.

## 5. Companion issue (process, not language)

Three defects found while reading at `a1fac03`, none of which need a patch from us:

| # | Defect | Evidence |
|---|---|---|
| 1 | The audit table in `selfhost/I_NOTES.md` does not reproduce at HEAD | same command, same commit: 5 608 sites for `selfhost/` (+50 vs 5 558), corpus 413 (+85 vs 328). `std/` 179 reproduces exactly |
| 2 | The documented audit command uses a flag that does not exist | `I_NOTES.md:825-827` says `-IvmDir`; `audit_unsafe.ps1` declares `-VymDir` (PowerShell: *A parameter cannot be found that matches parameter name* `IvmDir`) |
| 3 | `-VymDir` is load-bearing and easy to omit | without it: 396 sites for `selfhost/`; with it: 5 608 |

Each line carries command, commit and driver SHA, so it reproduces in one line. Opened as
[vynlang/vyn#3](https://github.com/vynlang/vyn/issues/3) (documentation only; no code change requested, no
change to `selfhost/`).

## 6. If only one ask can be built this cycle

**Ask 5.** It is the only one where the status quo is a documented defect rather than an absence, the fix
is inside an existing mechanism, and the measurement that justifies it (1 724 blocks, 109 B1 sites) is
already in the tree. Ask 1 is the better long-term bet; Ask 5 is the one that is wrong *today*.

---

Reproduce every number above with `research/measure_vyn.py --up <vyn checkout>` (source patterns) and the
three `audit_unsafe.ps1` runs listed in `EXTENSION.md` §2.1. Nothing in this repository writes to the Vyn
checkout; see `EXTENSION.md` §1.
