# Issue draft 0002 — `unsafe` still bypasses the MIR C1 move-state guard

> **Status**: RESOLVED UPSTREAM (Vyn 0.7.1, 2026-12-26) — upstream chose
> option 1 (close the hole): the MIR move guard C1 now runs inside `unsafe`
> too. Commits on branch `0.7.1`: `493eac2` (drop the `unsafe_depth_`
> bypass in `ex_ident`/`ex_call` and the audit-only C1 branch), `4f45937`
> (pin both the `unverified` and `unsafe` forms in
> `selfhost/corpus/mir/lifetime/o3_move_c1_rejected.vyn` and update goldens),
> `14f7020` (docs/spec/changelog). Verified read-only by Loki at `14f7020`
> on 2026-12-26. Earlier status: acknowledged upstream 2026-12-25 at
> `c2914b2`. Initially written by Loki research (read-only) against
> `106d8d24d9d1cfd9f0d8a2a8f0bc89a8ea959801` (Vyn 0.7.0 / Olympia,
> 2026-12-23); not filed as an upstream issue.
> Suggested labels: `safety`, `specification`.

## Summary

After O3, `unsafe` grants only **A + C2**: B1/B2 run inside `unsafe`, and
`unverified` suppresses only the B1 message while keeping C1. However, the MIR
**C1 move-state guard is still skipped inside `unsafe`**. The spec acknowledges
this as a known hole (§7.1, §7.4), and the code still gates the guard on
`unsafe_depth_ == 0`.

Loki does not patch upstream. This issue asks maintainers to decide whether the
hole should be closed or kept as an explicit, pinned boundary.

## Evidence at `106d8d2`

- MIR use check: `selfhost/mir/mir_builder.vyn:2822` runs only when
  `unsafe_depth_ == 0 || audit_ != 0`; the audit branch is `:2827`.
- MIR call-argument check: `selfhost/mir/mir_builder.vyn:3148` has the same
  gate; audit branch `:3153`; `mark_moved_out` in that branch sits at `:3173`.
- `unverified` does not disable C1 (`check_borrow` / `in_unverified()` affects
  B1 diagnostics only; `selfhost/mir/mir_builder.vyn:1358`, `:3831`).
- HIR checks use-after-move unconditionally at
  `selfhost/hir/hir_builder.vyn:6317–6318`, but §7.4 explains that the `for`
  increment is built before the loop body, so HIR misses the move inside the
  body and the MIR guard is the only backstop.

Spec §7.4 gives the consequence and the existing `unverified` control fixture:

```vyn
void f() {
    int32 i = 0;
    for (i = 0; i < 3; i = i + 1) { unsafe { move(i); } }
}
```

According to §7.4, this compiles in `unsafe`; with `--audit-unsafe` it is
rejected at `3:28`, and the equivalent `unverified { move(i); }` fixture
`selfhost/corpus/mir/lifetime/o3_move_c1_rejected.vyn` is rejected at `3:28`.
The HIR-side ordering case is tracked by
`selfhost/corpus/hir/move/39_for_var_out_of_scope.vyn`.

## Why this matters

`unsafe` is supposed to be the boundary for raw capabilities (A) and the C2
array-bounds check, while the move-state guard is C1. A reader of the O3 table
may reasonably expect `unsafe` not to disable C1, especially because
`unverified` explicitly keeps it. Today the code and spec agree that it does
disable C1, but that exception is easy to miss and is not a capability the
programmer explicitly asked for by writing `unsafe`.

## Options for maintainers

1. **Close the hole**: run the C1 move-state guard (and its `mark_moved_out`
   bookkeeping) inside `unsafe` as well; keep `--audit-unsafe` reporting only
   for the capabilities `unsafe` actually grants. This would make the O3
   statement “`unsafe` = A + C2” true without exceptions.
2. **Keep the current behavior** and make it explicit in the user-facing
   contract: document that `unsafe` also bypasses C1, add/keep a fixture that
   pins the current behavior, and list it alongside A/C2 wherever `unsafe` is
   described.

Either way, a test pinning the chosen behavior for the `for`-increment case
would prevent an accidental later change from changing semantics silently.

## Reproduction

```text
git -C <vyn> rev-parse HEAD
rg -n "unsafe_depth_ == 0|unsafe_depth_ > 0|mark_moved_out|is_moved_out" selfhost/mir/mir_builder.vyn
```

Note: this report is based on source/spec reading at `106d8d2`; the example's
compiler behavior is quoted from spec §7.4 and was not re-run by Loki.

## Verification after upstream fix (Vyn 0.7.1, `14f7020`, 2026-12-26)

- `493eac2` ("I3b (issue 0002): run the MIR move guard (C1) inside unsafe
  too") removes `unsafe_depth_ == 0 || audit_ != 0` from both `ex_ident` and
  `ex_call` in `selfhost/mir/mir_builder.vyn`; the audit-only
  `unsafe_depth_ > 0` branches are gone. A moved-out read or by-value operand
  is rejected in safe, `unverified` and `unsafe` alike.
- `4f45937` extends
  `selfhost/corpus/mir/lifetime/o3_move_c1_rejected.vyn` with both the
  `unverified { move(i); }` and `unsafe { move(j); }` `for`-increment cases
  and updates the linux/win64 golden files in the same commit.
- `14f7020` updates `spec/ownership.md`,
  `docs/Ownership/Unsafe_vs_Unverified.md`, `CHANGELOG.md`, `PLAN.md` and
  notes to state `unsafe` = A + C2 (C1 runs).
- Result: issue resolved via option 1 (close the hole); no open issue remains.
