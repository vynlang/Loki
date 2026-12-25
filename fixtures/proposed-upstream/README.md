# Proposed upstream fixtures — M7

This directory holds the **proposal** part of the Loki M7 deliverable: 56 Vyn
0.7-shaped fixture programs (28 delta pairs) extracted from
[`SPEC-DELTA.md`](../../SPEC-DELTA.md), plus a manifest and placement notes.

Loki did **not** edit `D:\project\Ivy\ivyc`, did not write into
`selfhost/corpus/`, and did not regenerate any upstream golden file. These
fixtures were **not run on upstream Vyn 0.7.0**. Their syntax was checked only
with Loki's read-only front-end `research/vyn_front.py` (`parse_source`, 0
recovered statements); semantics are the proposed delta.

## Contents

| Path | What |
|---|---|
| `D-Mx-y_ok.vyn` | Program that must be accepted (or, for `stage: lowering`, accepted and lowered) |
| `D-Mx-y_bad.vyn` | Program that must be rejected by the checker, trap deterministically at runtime, or fail lowering, depending on `//@ stage` |
| `manifest.tsv` | Machine-readable index; columns are exactly `delta_id`, `fixture`, `expect`, `error_code`, `syntax_status`, `destination` (tab-separated) |
| `README.md` | This placement and harness guide |

All 28 delta IDs from `SPEC-DELTA.md` have one `ok` and one `bad` fixture.
`D-M4-1_ok.vyn` combines the two valid examples (function `requires`/`ensures`
and type/method `invariant` + `requires`/`ensures`) because that delta has two
valid shapes.

## Fixture headers

```text
//@ delta: D-Mx-y
//@ expect: ok | reject
//@ expect-error: Lxxxx | UnsupportedFeature   (reject only)
//@ syntax: native | proposed-attr | proposed-builtin | lowering
//@ stage: checker | runtime | lowering
```

`expect: reject` means:

- `stage: checker` — the checker must emit `error_code` (an `Lxxxx` code);
- `stage: runtime` — the program passes the checker, and the test harness must
  trigger and observe `error_code` as a deterministic trap when the program
  runs (not undefined behaviour);
- `stage: lowering` — the reference lowering / translator must fail with
  `UnsupportedFeature` (or another explicit lowering error where documented).

There is no silent skip: every reject fixture names a stage and an expected
error or trap.

## Syntax status and destination

| `syntax_status` | Count | Meaning | Proposed destination |
|---|---:|---|---|
| `native` | 28 | Vyn 0.7.0 syntax; the semantics/checks are the delta | `selfhost/corpus/mir/ownership_delta/` |
| `proposed-attr` | 16 | Proposed attributes `[[vyn::requires(...)]]`, `[[vyn::ensures(...)]]`, `[[vyn::invariant(...)]]`, `[[vyn::outlives(...)]]` | `selfhost/corpus/parser/ownership_delta/` |
| `proposed-builtin` | 2 | Proposed `drop(p)` builtin (currently a Loki-lab spelling) | `selfhost/corpus/parser/ownership_delta/` |
| `lowering` | 10 | Reference-lowering checks (M5), not new language syntax | `selfhost/corpus/mir/ownership_delta/` |

The 16 `proposed-attr` fixtures are the ones whose syntax needs an upstream
parser-whitelist decision before they can enter a normal Vyn corpus. The 2
`proposed-builtin` fixtures need a decision on whether `drop(p)` is exposed in
the language or kept lab-only. `lowering` fixtures exercise reference lowering,
not a new surface syntax.

## Placement instructions for upstream maintainers

Apply these steps in a **Vyn branch**, not from this Loki working tree:

1. Create two new directories in the Vyn checkout:
   - `selfhost/corpus/mir/ownership_delta/` for every manifest row whose
     `syntax_status` is `native` or `lowering`;
   - `selfhost/corpus/parser/ownership_delta/` for every manifest row whose
     `syntax_status` is `proposed-attr` or `proposed-builtin`.
2. Copy each fixture named in `manifest.tsv` into the directory given by its
   `destination` column, preserving the file name.
3. Do **not** add these files to `selfhost/corpus/negative/manifest.txt`. That
   index is frozen for O0 and its header says new entries require a real bug id
   and must not be added inside the campaign that uses it as its acceptance
   gate. These are proposed delta fixtures in new directories.
4. Do **not** hand-edit golden files. If upstream chooses to bless these
   fixtures, follow the upstream golden process (`freeze_golden.ps1` /
   `update_golden.ps1`) and review the resulting diff. Loki does not run or
   modify that process.
5. Run the upstream parser/checker corpus, then add the runtime/lowering
   harness described below before expecting all `reject` rows to be executable.

## Harness work required upstream

The fixture files are self-contained programs, but several `reject` rows cannot
be observed by a compile-only corpus runner:

- `D-M4-4_bad.vyn` (`runtime`, `L0183`): calls the contracted function through
  `zero()` so the call-site `requires(n > 0)` is not statically refuted. The
  harness must evaluate the call and expect the deterministic `L0183` trap
  (predicate false / missing required runtime value).
- `D-M5-2_bad.vyn` (`runtime`, `L0190`): reads `a[5]` on an `int32 a[2]`; the
  harness must execute the emitted body and expect the `L0190` bounds trap.
- `D-M5-3_bad.vyn` (`runtime`, `L0190`): calls `bad(1, zero())`; the harness
  must execute it and expect the `L0190` division-by-zero trap, not a checker
  diagnostic.
- `D-M5-5_bad.vyn` (`lowering`, `UnsupportedFeature`): calls `unknown_fn(1)`
  with no known function-pointer signature. A lowering/translation step must
  report the explicit `UnsupportedFeature` error rather than inventing a body or
  dropping the call.

The runtime traps use the proposed format
`LOKI-TRAP <code> @ <line>:<col>: <message>` followed by `std::abort()`; see
`SPEC-DELTA.md` §1 and §7. `L0190` (emitted-code body trap) and `L0183`
(contract/invariant boundary trap) are distinct codes.

The existing Vyn corpus driver accepts functions without a `main`; a runtime
driver still needs to call the target function/method with the values named in
the fixture (or add a small harness entry point). Loki's own `research/lowering.py`
does this for `.loki` fixtures; it was not run on these `.vyn` files.

## What was checked in Loki

- Every `.vyn` file parses with `research/vyn_front.py` with 0 recovered
  statements.
- Every `proposed-attr` fixture exposes at least one proposed `[[vyn::...]]`
  attribute; `native` fixtures expose none.
- `manifest.tsv` contains 56 rows, covers all 28 delta IDs twice (ok/bad), and
  every listed file exists.
- The example fences in `SPEC-DELTA.md` (57 fences: 56 plus the extra valid
  `D-M4-1` example) also parse with 0 recovery.

These are syntax/index checks, **not** evidence that upstream Vyn 0.7.0 accepts
or rejects the programs. Do not quote them as upstream test results.
