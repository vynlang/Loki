# Issue draft 0003 — Spec delta + proposed ownership/lifecycle/contract fixtures

> **Status**: ACKNOWLEDGED UPSTREAM — FROZEN HANDOFF (2026-12-26; not an open
> issue). Vyn opened `0.7.1` from `c2914b2` (tag `0.7.0` = `3cb3c78`
> unchanged), acknowledged this spec delta + 56-fixture proposal, and will run
> the frozen fixture pack on `0.7.1` after I4/I5 and report back. Package
> frozen at manifest SHA-256
> `f273a148faf0772854cd3cd7fa0ed22fb42adb076edf36a7b1442103aef92ccb`
> (see `FINAL-REPORT.md` and `fixtures/proposed-upstream/FREEZE.sha256`).
> Issues 0001 and 0002 are resolved upstream (`c2914b2` and `0.7.1`
> respectively). Initially written by Loki research (read-only) against
> `106d8d24d9d1cfd9f0d8a2a8f0bc89a8ea959801` (Vyn 0.7.0 / Olympia,
> 2026-12-23); not filed as an upstream issue.
> Suggested labels: `specification`, `safety`, `tests`.

## Summary

Loki proposes a concrete **spec delta** for Vyn's ownership/borrow model and a
paired set of **56 fixtures** (28 `ok` / `bad` pairs) for maintainers to review
and, if accepted, place into new `selfhost/corpus/` directories. The delta is
in `SPEC-DELTA.md`; the fixtures and a tab-separated manifest are in
`fixtures/proposed-upstream/`. This is a proposal, not a patch: Loki did not
edit `D:\project\Ivy\ivyc`, did not write into `selfhost/corpus/`, and did not
touch any golden file.

The delta covers the gaps visible in the 0.7.0 source (G1–G6 in Loki's M0
baseline) and keeps Vyn's two explicit boundaries, `unsafe` and `unverified`,
with no third escape hatch. It is written in Vyn 0.7 syntax plus proposed
attributes `[[vyn::requires(...)]]`, `[[vyn::ensures(...)]]`,
`[[vyn::invariant(...)]]`, and `[[vyn::outlives(...)]]`.

## Evidence at `106d8d2` (source-read)

Line numbers are 1-based in `D:\project\Ivy\ivyc` at `106d8d2`; full evidence is
in `research/baseline-vyn.md`.

| Gap | Current code/spec evidence | Delta section |
|---|---|---|
| G1/G2 borrow by name, no place path | `selfhost/mir/mir_builder.vyn:45` (`BorrowState { name, shared_count, mutable_depth }`), `:1368` (`check_borrow`) | `SPEC-DELTA.md` D-M1-1..D-M1-3 |
| G3/G4 statement-list last-use, no CFG point-set | `spec/ownership.md` §3.3.1 (NLL-lite) and §3.4 (lifetime annotation); `check_borrow:1368`, `check_return:2301` | D-M3-1..D-M3-5 |
| G5 move-state by name, no owned place/drop plan | HIR `mark_moved_out` `selfhost/hir/hir_builder.vyn:3528`; MIR `:2244`; operand move only bare identifier (`:3140–3148`); `spec/ownership.md` §2.4/§3.5 leave value lifecycle open | D-M2-1..D-M2-7 |
| G6 no contracts/invariant/Liskov | No native contract/invariant syntax or Tier 0 check in 0.7.0; Loki lab model in `research/m4-contracts.md` | D-M4-1..D-M4-7 |
| C1 move-guard hole in `unsafe` | `mir_builder.vyn:2822`, `:3148` gate C1 on `unsafe_depth_ == 0`; spec §7.1/§7.4 acknowledge the hole. See draft issue 0002 | D-M2-6, D-M3-5, D-M4-7 |
| G9 spec line drift | §7.1–§7.5 line references differ from `106d8d2`; see draft issue 0001 | issues 0001 + this draft |
| Lowering/reference runtime | No checked lowering contract for bounds/body div-mod/contract traps in the proposed shape | D-M5-1..D-M5-5; `L0190` decision in `SPEC-DELTA.md` §1 |

The claim that these are gaps is based on reading the 0.7.0 source and spec. The
proposed fixtures were **not** run through the upstream Vyn parser/compiler or
golden corpus; only Loki's read-only syntax front-end was run (below).

## Delta and fixture inventory

- **28 delta IDs**: M1 = 4, M2 = 7, M3 = 5, M4 = 7, M5 = 5. M6 adds no language
  delta ID; it is a narrow Lean 4 core proof of M2's drop elaboration/drop
  flag rule (`lean/M6DropElaboration.lean`, 491 lines,
  `dropElaboration_sound`, no `sorryAx`) with an explicit not-modeled list.
- **56 fixtures**: `D-Mx-y_ok.vyn` and `D-Mx-y_bad.vyn` for every delta ID.
  `D-M4-1_ok.vyn` combines the two valid shapes from the spec example
  (function contract and type/method invariant + contract).
- **Manifest**: `fixtures/proposed-upstream/manifest.tsv` has exactly
  `delta_id`, `fixture`, `expect`, `error_code`, `syntax_status`, `destination`.
- **Syntax status**: 28 `native`, 16 `proposed-attr`, 2 `proposed-builtin`
  (`drop(p)`), 10 `lowering`.
- **Stage**: 48 `checker`, 6 `runtime`, 2 `lowering`.

Proposed placement (see `fixtures/proposed-upstream/README.md` for exact
instructions):

- `native` + `lowering` rows → new
  `selfhost/corpus/mir/ownership_delta/`;
- `proposed-attr` + `proposed-builtin` rows → new
  `selfhost/corpus/parser/ownership_delta/`;
- do **not** add these to the frozen `selfhost/corpus/negative/manifest.txt`,
  and do not hand-edit golden files.

The proposed fixture headers are:

```text
//@ delta: D-Mx-y
//@ expect: ok | reject
//@ expect-error: Lxxxx | UnsupportedFeature   (reject only)
//@ syntax: native | proposed-attr | proposed-builtin | lowering
//@ stage: checker | runtime | lowering
```

The `runtime`/`lowering` rows are deliberately not static reject cases:

- `D-M4-4_bad.vyn` calls `bad(zero())`, where `zero()` returns `0`; it should
  pass static call-site checking and trap deterministically with `L0183`.
- `D-M5-2_bad.vyn` reads `a[5]` on `int32 a[2]`; it should trap with `L0190`
  through the bounds check in the emitted body.
- `D-M5-3_bad.vyn` calls `bad(1, zero())`; it should trap with `L0190` for
  division by zero in the emitted body (not the contract-boundary code
  `L0183`).
- `D-M5-5_bad.vyn` calls `unknown_fn(1)` with no known function-pointer
  signature; lowering should report explicit `UnsupportedFeature`.

These require upstream corpus driver/harness support to invoke the target
entry point and observe a deterministic trap for the three `runtime` rows, and
a lowering/translation step for the one `lowering` row; a compile-only corpus
run cannot prove them. The proposed trap format is
`LOKI-TRAP <code> @ <line>:<col>: <message>` followed by `std::abort()`.
`SPEC-DELTA.md` §1 proposes keeping `L0190` as the official emitted-code body
trap code (bounds and body div/mod 0), distinct from `L0183` for
contract/invariant boundaries (including div/mod 0 inside a contract predicate).
Neither is a checker diagnostic, and neither is suppressed by `unverified`.

## Syntax check performed in Loki

- `research/vyn_front.py` (`parse_source`, read-only) parses all 57 ```vyn
  examples in `SPEC-DELTA.md` with **0 recovered statements** (56 paired
  examples plus the second valid `D-M4-1` example).
- All 56 `.vyn` fixtures parse with 0 recovery; the 16 `proposed-attr` fixtures
  expose proposed `[[vyn::...]]` attributes; native fixtures expose none.
- Running `python research/vyn_front.py --up D:\project\Ivy\ivyc` after the M7
  parser additions reports **39/51** upstream files clean (27/37 `selfhost/`,
  12/14 `std/`), 258 recovered statements. Before the M7 edits it was 35/51
  clean with 307 recovered. This is Loki's read-only front-end, not a Vyn
  compiler build.

## Suggested action for maintainers

1. Review `SPEC-DELTA.md` (in particular the proposed `[[vyn::...]]`
   attribute spelling/whitelist, `[[vyn::outlives(a, b)]]` vs. another native
   outlives syntax, whether `drop(p)` is exposed or kept lab-only, and the
   `L0190`/`L0183` split).
2. If accepted in principle, add the new `ownership_delta` corpus directories
   and land fixtures in reviewable batches (M1–M3 semantics first, M4
   contract attributes, then M5 lowering rows).
3. Extend the corpus harness for the four runtime/lowering reject rows (three
   `runtime`, one `lowering`) and the four triggers described above, or state
   which rows should be compile-time-only fixtures instead.
4. Confirm whether the syntactic-identity Liskov rule (`L0182`) and the pure
   predicate fragment (`L0180`) are the intended Tier 0 baseline before
   investing in a semantic subtyping prover.
5. Keep issue 0002 (C1 move guard inside `unsafe`) separate; issue 0001
   (spec line drift G9) was fixed upstream in `c2914b2` and verified by Loki.

## Impact

- **Specification**: gives maintainers one reviewable delta with valid/invalid
  examples and error codes instead of prose-only gaps.
- **Tests**: supplies a proposed corpus addition with machine-readable
  expectations and a clear destination split between native and
  attribute-dependent syntax; no existing upstream corpus or golden bytes are
  changed by Loki.
- **Risk if ignored**: the current 0.7.0 name-based borrow/move checks remain
  unable to distinguish field-disjoint places, place moves, drop flags, or
  contract/invariant boundaries. (The `unsafe` C1 hole was closed upstream on
  `0.7.1`; issue 0002 is resolved.)
- **Not claimed**: these fixtures are not upstream acceptance evidence, and
  M6's theorem is not a proof of the whole Loki/Vyn safety model. The
  not-modeled lists in `SPEC-DELTA.md` §8–§9 and `lean/README.md` remain part
  of the proposal.
