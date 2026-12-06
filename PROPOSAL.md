# Proposal to Vyn: three things the Loki research measured

> **What this is.** The Loki research repo measured whether C++ memory safety can be brought into a
> Vyn-like language, on 36 614 units of real C++ (Poco, Zane, pcg-cpp) plus three hand ports and 36
> bug/handled cases. This document is the part of that work that concerns `vynlang/vyn`: four
> concrete language asks, each with the measurement that motivates it, and the tests that would
> settle whether they are worth building.
>
> **What this is not.** It is not a patch, and it does not touch `selfhost/`. Every number below is
> reproducible from the Loki repo; nothing here was measured against the self-hosted compiler.

## 1. The four measurements the asks rest on

| Measurement | Result | What it says |
|---|---|---|
| Retrofitting safety into existing C++ | **≈49%** of units checkable (raw 66.0%, corrected 0.74) | Statistically indistinguishable from the 50% kill threshold. Retrofitting is not the path |
| Porting a module into the subset, no FFI | **90.9%** (10/11) | Rewriting works when the types are checkable |
| Porting with a function pointer | **66.7%** (8/12) | One indirection costs a quarter of the module |
| Porting with pthread FFI | **23.8%** (5/21) | Crossing a C boundary costs almost everything |
| Checker catch rate `D` | **13/17 = 76.5%** (95% CI 52.7–90.4), false alarms **1/19** | The checker is worth having, on the checked part only |

Grouped as ports (44 units): **52.3% A**, down from 78.3% before the FFI port existed. The unsafe
island in that port was **8 blocks, 23 of 197 code lines (11.7%)**, including exactly one `void*` entry
point for `this`.

## 2. Four asks

### Ask 1 — a shared-ownership type that the checker tracks

**Evidence.** `Poco::ThreadImpl` keeps its state behind `AutoPtr<ThreadData>` because the OS thread must
reach it after `start()` returns. Our port needed `SharedPtr<ThreadState>` for the same reason — and
**Vyn has no such type**: the ownership docs describe owning values and borrows only. Without one, the
only way to cross the boundary is a raw pointer, which lands in the unchecked box by definition.

This is the same class of leak the audit found: 65–91% of the classifier's false "checked" labels were
type-level, and 2 of 4 missed bugs were a handle spelled `Local` instead of `v8::Local`. The language
needs a shared handle whose box is declared, not inferred.

**Ask.** A `SharedPtr<T>`-like type with borrow-checker participation: aliasing may not be unobserved
mutation, `&mut` through a shared handle is a loan, and `is_null` is a checked state rather than a
convention. It must be **the** way to write box B, not one of several.

### Ask 2 — RAII, because the subset is currently *less* safe than C++ here

**Evidence.** The C++ original holds its mutex with `ScopedLock` in 6 places; it cannot forget to unlock.
The port has **7 `lock()` calls and 8 exits**, and the checker says nothing, because it has no notion of
a resource at all. Porting to the subset made this module *less* safe, not more.

**Ask.** Scope-bound cleanup — a destructor, `defer`, or guard type — that the borrow checker understands
well enough to reject a `return` between acquire and release. Without it, every ported module with a
lock, file, or handle carries a class of bug the source language prevented.

### Ask 3 — a legal, typed path for `this` through C

**Evidence.** `pthread_create(&t, &attr, runnableEntry, this)` is the whole problem in one line. Our port
answers with a single `void* thread_entry(void*)` and exactly one cast, and marks 8 blocks `unsafe`.
Every access after the cast is unchecked, and the checker cannot know the pointer outlives the join.

**Ask.** A first-class way to hand a reference to C and get it back with the lifetime still attached —
e.g. a `ForeignArg<T>`/trampoline convention where the compiler emits the cast and ties the lifetime to
the join. It would turn 8 `unsafe` blocks into one typed declaration.

### Ask 4 — an error channel the checker can enforce

**Evidence.** The original has 8 `throw` sites; the port has 5 error codes and a `last_error` field, and
nothing forces a caller to look. The subset has no exceptions, so this is not a hypothetical gap.

**Ask.** If Vyn stays exception-free, a `Result`-like type must be *must-use* and visible to the borrow
checker, otherwise every ported module silently loses its error discipline at exactly the boundary that
matters.

## 3. What the research does **not** ask for

- **Not a C++ annotation pass.** 49% is not a floor that better annotations lift: the blockers are types
  (`T*`, `shared_ptr`, `std::function`), and 51% of real units have at least one.
- **Not a GC or V8 change.** External handles are modelled as a fourth value kind (handle + scope token);
  that work is orthogonal to the four asks above.
- **Not a new syntax.** Every port kept class/method/`this`/inheritance. The asks are about types and
  lifetimes, not shapes.

## 4. How any of this should be judged

The research repo's gate is: **no feature without a port**. A candidate feature is accepted only if

1. a module that previously could not be ported can now be, and
2. the port reaches a stated `A%` with a declared `unsafe` budget (the FFI port is 23.8% A with
   11.7% `unsafe` code — a concrete baseline to beat), and
3. the checker is silent on the ported code (`diagnostics=0`) and still catches the 17 hand-written bug
   cases at no worse than today's 13/17, with no new false alarms beyond 1/19.

Conditions 2 and 3 are why the asks are ranked: Ask 2 (RAII) and Ask 3 (`this`-through-C) are
prerequisites for porting *any* synchronisation or OS-handle module; Ask 1 and Ask 4 are prerequisites
for porting anything with shared state or error paths.

## 5. Limits you should weigh before acting

- **Three ports, one of them with FFI.** One module is not a class of modules; `Thread` was chosen because
  it is small and nasty, not because it is representative.
- **The ports are sketches, not compiled code.** No behaviour was verified; there is no benchmark.
- **`D` was measured on cases written by the instrument's own author** (n=17, CI 52.7–90.4). Treat
  "about three in four" as the unit of that claim, not 76.5%.
- **The measuring instrument has known blind spots**: a handle spelled differently from the expected
  pattern is invisible (three independent sightings), and unbalanced braces silently truncate a file scan
  (11 of 1 756 Poco files, ≈2% of units). Both are recorded, not fixed, so that published numbers stay
  comparable.

## 6. The ask, plainly

Take or reject each of the four items above; if taken, the Loki repo already carries the fixtures, the
three ports, the bug corpus and the scripts that reproduce every figure here (`PLAN.md`, `METRICS.md`
M0–M10, `SUBSET.md` §7). If only one item can be built this cycle, build **Ask 2**: it is the only one
where the current subset is measurably *worse* than the C++ it replaces.

---

Reproduce: `python research/classify_cpp.py --fixtures fixtures/borrow` · `python research/heimdall_l1.py --fixtures fixtures/borrow` ·
`python research/report_d.py` · `python research/audit.py score research/audit-strat.json research/audit-labels-strat.txt`.
