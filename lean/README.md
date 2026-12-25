# Loki M6 Lean narrow spike — drop elaboration / drop flags

This directory holds the M6 **narrow** Lean spike from [PLAN.md](../PLAN.md) §5:
one rule from the Loki M2 lifecycle model, proved in Lean 4 core without
mathlib.

- **Model / proof:** [`M6DropElaboration.lean`](M6DropElaboration.lean)
- **Lines:** 491 (gate: ≤ ~2,000)
- **Lean:** 4.37.1 (`lean --version`, x86_64-w64-windows-gnu)
- **Axioms:** `propext`, `Classical.choice`, `Quot.sound`; **no `sorryAx`**
- **Scope:** **not** a proof of the whole Loki safety model, Vyn, or the M5
  C++17 lowering. It models only the narrow drop-elaboration rule below.

## How to run

```text
lean lean/M6DropElaboration.lean
```

The file ends with `#print axioms` for the main theorems. It must exit 0 and
must not report `sorryAx`. The Python check `research/test_m6.py` verifies the
line budget, the declared "not modeled" list, theorem names, absence of
`sorry`/`axiom` declarations, and (when `lean` is on `PATH`) a clean compile.

## Narrow rule modeled

A single lexical scope with owned places (modeled as `Var := Nat`), an explicit
move/drop statement language, and an abstract two-way branch:

- `Stmt`: `skip`, `move v`, `drop v`, `seq s1 s2`, `ite s1 s2`
- Static state per place: `knownInit`, `maybeInit`, `knownUninit`
- Static transfer `execStatic`: moving/dropping requires `knownInit` on all
  paths; branches merge pointwise (`knownInit ∧ knownInit = knownInit`,
  `knownUninit ∧ knownUninit = knownUninit`, otherwise `maybeInit`)
- Runtime state per place: availability bit plus `moved` / `dropped` counters
- Runtime `Run` relation: a move/drop requires the place to be available, then
  clears availability and increments its counter; an `ite` chooses a branch
- Drop elaboration at scope exit: `knownInit → always`, `maybeInit → maybe`
  (conditional on the drop flag / availability bit), `knownUninit → none`
- Epilogue: clears all availability, emits the planned drops, keeps counters

This matches the M2 drop-elaboration semantics in
[`research/m2-lifecycle.md`](../research/m2-lifecycle.md) and the branch cases
`fixtures/lifecycle/drop_branch_if.loki` and
`fixtures/lifecycle/drop_flag_after_move.loki`.

## Main theorems

| Theorem | Statement (informal) |
|---|---|
| `mergeAbs_left`, `mergeAbs_right` | Branch merge preserves a guarantee carried by either branch. |
| `mergeEnv_sound_left`, `mergeEnv_sound_right` | Merged abstract environment is sound for a runtime state matching either branch. |
| `stepVar_sound` | After a checked move/drop, the abstract post-state remains sound. |
| `checked_run_sound` | If `execStatic` accepts a statement, any run preserves the abstract-state soundness invariant. |
| `dropPlan_matches_avail` | Under soundness, the elaborated drop flag equals the runtime availability bit. |
| `epilogue_drop_safe` | No conditional epilogue drop fires on an unavailable place. |
| `epilogue_avail_false` | After the epilogue no scope-owned place remains available. |
| `run_balanced` | A run conserves `availability + moved + dropped` per place. |
| `epilogue_balanced` | The epilogue conserves the same invariant. |
| `epilogue_accounts_exactly_once` | After the epilogue, `moved + dropped` equals the starting owned-value count. |
| `dropElaboration_sound` | **Main conservation theorem**: for any checked statement accepted from the initial state and any path run, the post-state matches the static state, the epilogue leaves no place available, conditional drops are safe, and each initially owned place is moved or dropped exactly once. |

Two `example` checks show the M2 branch results:
`ite (move 0) skip` gives `maybeInit` for place `0` (so `maybe` drop), and a
sequence where both branches move place `0` then place `1` is moved gives
`knownUninit` for both (so `none` drop), while untouched places stay
`knownInit` (`always`).

## Explicitly not modeled

The following are deliberately **outside** this spike and remain open at the
Loki/Lean level. None of them is claimed by the theorem above:

- loops, back-edges, and CFG-level fixpoints; the branch construct is a single
  abstract two-way `ite`, not a full CFG
- reinitialization after move / assignment after drop
- partial moves: fields, indices, slices, nested place paths, field-disjoint
  reasoning (`a.x` vs `a.y`), and drop of partially moved values
- borrow checking, loans, exclusivity, NLL/liveness, lifetimes/outlives (M3),
  and borrow conflicts with drop elaboration
- nested lexical scopes, early returns, `break`/`continue`, exceptional exits,
  scope ordering, and multiple variables with different drop orders (places
  are independent in the model; drop order is not modeled)
- destructor semantics, `drop()` ABI, side effects, panics/traps, and
  interaction with the M5 runtime trap machinery
- `unsafe` / `unverified` boundaries, pin/relocation, `T&&` and move
  declarations, value lifecycle contracts
- contracts (`requires`/`ensures`/`invariant`), static proof obligations, and
  Liskov checks (M4)
- generics, OOP dispatch, methods/`this`, function calls, and control flow
  beyond the modeled statement language
- Vyn syntax/type checking, HIR/CFG construction, and the M5 Python→C++17
  reference lowering / generated harness
- any claim about the whole Loki safety model, Vyn 0.7.0, or production
  codegen/LLVM

## M6 gate check (PLAN §5)

- One narrow rule chosen: **drop elaboration / drop flags** (preferred option).
- Proven conservation theorem: `dropElaboration_sound`.
- "Not modeled" list: this README and the header of the Lean file.
- Size: 491 Lean lines, well under the ~2,000-line limit, with no mathlib or
  extra dependencies.
