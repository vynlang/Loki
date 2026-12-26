<div align="center">

# 🎭 Vyn Loki Research

**Loki breaks the rules. Heimdall watches.**

</div>

A research lab for features that may one day land in
[Vyn](https://github.com/vynlang/vyn): Rust-style ownership, borrowing and
lifetime checking on top of C++-shaped object-oriented semantics — no garbage
collector, no runtime overhead, native C++ ABI.

**Repository:** <https://github.com/vynlang/Loki>

> **Important note — Vyn is not a safe subset of C++, and will not become one.**
> That road was taken and abandoned, for many reasons (see
> [research/safe-c.md](research/safe-c.md)). Making C++ memory-safe — from the
> ground up, or from the compiler — is not possible without forcing its users.
> C++ has grown too large and too complex over many years; making it safe while
> keeping so many features is close to impossible. It is already big enough to
> stop patching. Ivy/Vyn will not go back to fixing C++.
>
> Vyn instead defines its own rules and can add syntax C++ cannot: native
> `lifetime<$a, $b>` on signatures, and no implicit `switch` fallthrough — a
> non-empty case must end in `break`, `return`, `continue` or an explicit
> `nextcase`. C/C++ cannot ban implicit fallthrough without breaking existing
> programs; Vyn can.

---

## Why this repository exists

Vyn is fully self-hosted and its compiler is pinned by a byte-exact golden gate:
1114 fixtures × 10 modes. Changing one rule there means re-blessing golden output
and risking the bootstrap chain. Research needs the opposite: cheap experiments,
rules that are allowed to be wrong, and code that can be thrown away.

So this lab keeps its own small checker and never edits `selfhost/`. Results go
back to Vyn as a **spec delta plus fixtures**, not as a patch to the compiler.

## Why "Loki"?

Loki is the trickster: he tests the rules of the gods by breaking them. This
repository does the same to Vyn's safety model on purpose. It writes the code that
*should* be rejected, the aliasing that *looks* fine, and the FFI edges where the
rules run out.

The checker's codename is **Heimdall**, the watchman who sees every road — and in
the myths Loki's nemesis. Loki proposes, Heimdall watches.

## The three questions

| # | Question | Where it is answered |
|---|---|---|
| **2.1** | How do ownership and borrows apply to plain OOP structures — `this`, inheritance, upcasts, field-disjoint borrows, callbacks? | [DESIGN.md](DESIGN.md) §4 |
| **2.2** | How do they apply to lvalues *and* rvalues — temporaries, lifetime extension, `T&&`, moves that happen inside a callee? | [DESIGN.md](DESIGN.md) §5 |
| **2.3** | What about foreign types owned by an external runtime — V8 handles under a `HandleScope`, GC heap, FFI? | [DESIGN.md](DESIGN.md) §6 |

## Layout

| Path | What |
|---|---|
| **[REPORT.md](REPORT.md)** | **The whole experiment in one self-contained report** — questions, method, numbers, what transfers, what does not, error bars |
| **[PROPOSAL.md](PROPOSAL.md)** | **The part addressed to `vynlang/vyn`**: five asks (accept / close / defer / narrow / new), each with the measurement behind it, the fixture, the projected site delta and what cannot be measured |
| **[PLAN.md](PLAN.md)** | **Plan v2 (2026-12-23) - safe OOP for Vyn**: source-review baseline of Vyn 0.7.0 against the research notes, milestones M0-M7, gates and kill criteria, decisions D23-D31. Supersedes the archived L0-L6 roadmap |
| **[FINAL-REPORT.md](FINAL-REPORT.md)** | **Final frozen handoff report (2026-12-26)**: final status of issues 0001–0003 (no open issues), frozen manifest/fixture checksums, measured numbers, known limitations, and the "Để sau" list; no new findings after this report |
| **[HANDOFF-VYN.md](HANDOFF-VYN.md)** | **Handoff package for upstream Vyn**: file list, local/GitHub paths, 56-fixture inventory, response to Vyn 2026-12-25/26, and freeze status |
| **[EXTENSION.md](EXTENSION.md)** | The design that makes the asks measurable: front-end grammar history (2026-12-04 at `a1fac03`: 44/44 files of `selfhost/`+`std/` parse, 0 statements recovered; M7 on 0.7.0 baseline `106d8d2`: 39/51 clean, 258 recovered), capability mapping, H1–H6, the read-only CI gate, and the issue/PR checklist |
| `docs/` | Vyn user documentation, kept as reference (copied verbatim from `vynlang/vyn`) |
| `research/port/` | Three modules ported by hand into the subset — no FFI, function pointers, and pthread FFI — each measured |
| **[research/code-memory.html](research/code-memory.html)** | Step-through of three scenes: the Vyn code on the left, and on the right the stack, heap, loans and C pointers it creates at that line |
| **[research/interactive/index.html](research/interactive/index.html)** | Interactive explainers (Vietnamese UI): code on the left and the lifetime tree of each variable on the right, stepping through five lab scenarios - M2 partial move (`L0101`), M1 field-disjoint vs alias borrow (`L0120`), M3 NLL last-use, M4 runtime `requires` trap (`L0183`), M5/M7 lowering bounds/div traps (`L0190`) |
| **[research/safe-c.md](research/safe-c.md)** | Study of Safe C / Safe C++: what it is, why Vyn is **not** a safe subset of C++, and which rule lessons are still worth reading |
| **[research/contracts.md](research/contracts.md)** | Contracts in Vyn: C++26 contracts vs Rattle-style proofs - a 3-tier model (runtime contracts, verified branch with Lean, long-term end-to-end), what not to do, open questions |
| **[research/safe-cpp-draft.md](research/safe-cpp-draft.md)** | Study of Safe C++ proposal D3390 (`safecpp.org`): how its safety is implemented - safe context, borrow checker on MIR (7 passes), explicit mutation, relocation object model, `choice`, interior mutability, `send`/`sync`, open issues; compared against Vyn 0.7.0 |
| **[research/baseline-vyn.md](research/baseline-vyn.md)** | **M0 baseline** (2026-12-24): Vyn 0.7.0 source (`106d8d2`) checked against `spec/ownership.md` and the research notes - line evidence, gaps G1-G9, spec doc drift, and the C1-in-`unsafe` hole |
| **[research/m1a-type-place.md](research/m1a-type-place.md)** | **M1a** (2026-12-24): minimal `TypeTable` (struct/field/base/method/`const`/reference), `Place` `root.field`, `overlaps()`; 16 unit tests + fixture gate 8/8 |
| **[research/m1b-receiver-reborrow.md](research/m1b-receiver-reborrow.md)** | **M1b** (2026-12-24): place-based L0120 conflict rules + method receiver reborrow (R2/R3/R6); 15 unit tests, M1a 16 tests, fixture gate 8/8 |
| **[research/m1c-fixtures-mutation.md](research/m1c-fixtures-mutation.md)** | **M1c** (2026-12-24): 2 new `this` fixtures (positive const/disjoint, negative alias+mutable method) and rename-mutation test; fixture gate 10/10 |
| **[research/m1d-s-measurement.md](research/m1d-s-measurement.md)** | **M1d** (2026-12-24): first `S` on 10 DESIGN/L0 OOP patterns (`research/m1d-patterns/`, `measure_s.py`): **7/10 = 0.70**; M1 gate passes; METRICS M14 v2 |
| **[research/m2-lifecycle.md](research/m2-lifecycle.md)** | **M2** (2026-12-24): owned place, place move-state, drop flags/drop elaboration, `move()`/`drop()` (lab), O3 `unsafe`/`unverified`; 13 lifecycle fixtures, 31 unit tests, `D = 14/14 = 1.00` on classified lifecycle bugs; METRICS M15 v2 |
| **[research/m2-lifecycle-spec-delta.md](research/m2-lifecycle-spec-delta.md)** | **M2 spec-delta draft**: owned place, explicit move/drop, drop flag/elaboration, `L0101`/`L0120`, O3 boundary, copy semantics kept, not-modeled list (final `SPEC-DELTA.md` at M7) |
| **[research/m3-nll.md](research/m3-nll.md)** | **M3** (2026-12-24): NLL-lite on statement-level CFG (reverse liveness for reference locals), active loans, invalidating actions, loop-carried move-state, lifetime params/outlives/`L0140` minimal, B/A/U notes; 28 NLL fixtures, 42 unit tests, `D = 16/16 = 1.00` on classified borrow/lifetime bugs; METRICS M16 v2 |
| **[research/m3-nll-spec-delta.md](research/m3-nll-spec-delta.md)** | **M3 spec-delta draft**: NLL-lite region/loan liveness, invalidating action/reborrow, lifetime params/outlives/free-region minimal, `L0140`, B/A/U diagnostics, O3 boundary, explicit not-modeled list (variance/SCC/constraint solver, free-region inference, statement-level liveness, `for` header) |
| **[research/m4-contracts.md](research/m4-contracts.md)** | **M4** (2026-12-24): contracts Tier 0 (`requires`/`ensures`, optional named result, `invariant`), pure/decidable predicate fragment (`L0180`), minimal static proofs + constant call-site `requires` (`L0181`), Liskov ordered syntactic identity (`L0182`), deterministic runtime trap (`L0183`) via `contract_runtime.py`, borrow-boundary intersection table; 22 contract fixtures, 38 unit tests, `D_contract = 19/19 = 1.00`; METRICS M17 v2 |
| **[research/m4-contracts-spec-delta.md](research/m4-contracts-spec-delta.md)** | **M4 spec-delta draft**: lab-only contract/invariant syntax (Vyn 0.7.0 has no native contract syntax yet), pure/decidable fragment, static/runtime split, Liskov syntactic identity, contract × borrow/lifetime boundary, `L0180`–`L0183`, explicit not-modeled list and open questions (const-method calls/index/`old`/quantifiers, full proof engine, `verified`) |
| **[research/m5-lowering.md](research/m5-lowering.md)** | **M5** (2026-12-24): Python→C++17 reference lowering (`research/lowering.py`), runtime traps bounds/body div-mod (`L0190`) + contracts/invariants/predicate div-mod (`L0183`), generated harness with funcptr stubs, 29/29 positive fixtures compiled and run, 44/44 rejected fixtures refused before lowering, 14 mutation cases caught (`D_m5 = 14/14 = 1.00`, `F_m5 = 0/29`), 23 unit tests; METRICS M19 v2 |
| **[research/m5-lowering-spec-delta.md](research/m5-lowering-spec-delta.md)** | **M5 spec-delta draft**: checker-gated lower-or-reject contract, C++17 type/expression mapping, `L0190`/`L0183` trap format, no implicit `unsafe`, fixture-only extern/placeholder + harness rules, explicit non-modeled list and M7 open questions |
| **[research/m6-lean-spike.md](research/m6-lean-spike.md)** | **M6** (2026-12-24): Lean 4.37.1 narrow spike for drop elaboration/drop flags (`lean/M6DropElaboration.lean`, 491 lines, no mathlib); proves `dropElaboration_sound` conservation theorem (abstract soundness, epilogue availability/drop safety, moved-or-dropped exactly once); explicit `not modeled` list; 7 unit tests; METRICS M20 v2 |
| **[lean/README.md](lean/README.md)** | M6 Lean spike scope, run command, theorem list, axioms (no `sorryAx`), line budget, and **explicitly not modeled** list (not a proof of the whole Loki safety model) |
| **[SPEC-DELTA.md](SPEC-DELTA.md)** | **M7 final spec delta** in Vyn 0.7 syntax + proposed `[[vyn::...]]` attributes: 28 delta IDs, each with valid/invalid examples and error code; `L0190`/`L0183` split; not-modeled lists; 57 ```vyn fences parse with 0 recovery via `research/vyn_front.py` |
| **[fixtures/proposed-upstream/](fixtures/proposed-upstream/README.md)** | **M7 proposed upstream fixtures, frozen 2026-12-26**: 56 `.vyn` files (28 ok/bad pairs), `manifest.tsv` (exactly 6 columns), `FREEZE.sha256` (58 checksums, `sha256sum -c`), placement guide for `selfhost/corpus/mir/ownership_delta/` and `selfhost/corpus/parser/ownership_delta/`; **not run on upstream Vyn**, no upstream files/golden touched |
| **[issues/](issues/README.md)** | Issue drafts for `vynlang/vyn` (not filed): spec line-reference drift 0001 (resolved `c2914b2`); `unsafe` bypassing the MIR C1 move guard 0002 (resolved on Vyn 0.7.1); spec delta + 56 proposed fixtures + `L0190` split 0003 (acknowledged, frozen for 0.7.1); no open issues |
| **[research/safe-oop-report.md](research/safe-oop-report.md)** | **M7 report v2**: questions → method → numbers with commits/tool hashes → what transfers → error bars → mandatory "not measured / not modeled" list |
| `spec/` | Vyn ownership / lifetime / type specification (copied verbatim) |
| `research/` | **Heimdall** — `classify_cpp.py` (A/B/C boxes), `heimdall_l1.py` (places, loans, lifecycle move/drop state, statement-level CFG + reverse liveness/NLL-lite, active-loan invalidating actions, lifetime params/`L0140`, contracts Tier 0 `requires`/`ensures`/`invariant` + `L0180`–`L0182`, `L0101`/`L0120`/`L0150`), `contract_runtime.py` (M4 deterministic boundary evaluator/trap `L0183`), `lowering.py` (M5 Python→C++17 reference lowering, runtime trap prelude, harness + compile/run), `test_m5.py`, `measure_lowering.py` (M5 mutation/positive measurement), `vyn_front.py` (Vyn 0.7 lexer + parser, read only: 44/44 at `a1fac03`; 39/51 clean on `106d8d2` at M7), `ast_diff.py` (token-for-token comparison against the upstream driver: 282 042/282 042), `measure_vyn.py` (read-only measurement of a Vyn checkout), `audit.py` (blind audit harness), `report_d.py` + `bugs/` (bug catch rate), `measure_s.py` (M1d `S`), `measure_d.py` (M2 `D`), `measure_borrow.py` (M3 borrow/lifetime `D`), `measure_contract.py` (M4 contract `D`), `METRICS.md`, worked-example pages |
| `fixtures/` | One program per rule: positive and negative, each with a machine-checked header — `borrow/` (10 M1 files), `lifecycle/` (13 M2 files), `nll/` (28 M3 files) and `contracts/` (22 M4 files) |

Seventy-three `.loki` fixtures run today (10 borrow + 13 lifecycle + 28 nll + 22 contracts), and diagnostics are implemented for real: `L0101`, `L0120`, `L0140`, `L0150`, plus contract `L0180`–`L0182` in the checker and deterministic runtime trap `L0183` in `contract_runtime.py`. The 56 M7 `.vyn` files in `fixtures/proposed-upstream/` are a separate **proposal** fixture set, not part of `run_fixtures.py` and not run on upstream Vyn:

```text
python research/classify_cpp.py --fixtures fixtures          # syntax -> box A/B/C
python research/heimdall_l1.py  --fixtures fixtures          # rules  -> L0101 / L0120 / L0140 / L0150 / L0180-L0182
python research/run_fixtures.py                              # gate: header + box + diagnostic (all 73; borrow + lifecycle + nll + contracts)
python research/run_fixtures.py --fixtures fixtures/borrow   # M0/M1 borrow fixtures only (10)
python research/run_fixtures.py --fixtures fixtures/lifecycle # M2 lifecycle fixtures only (13)
python research/run_fixtures.py --fixtures fixtures/nll      # M3 NLL/lifetime fixtures only (28)
python research/run_fixtures.py --fixtures fixtures/contracts # M4 contract fixtures only (22)
python research/test_m1a.py                                  # M1a: TypeTable + Place + overlaps
python research/test_m1b.py                                  # M1b: L0120 place rules + receiver reborrow
python research/test_m1c.py                                  # M1c: this fixtures + rename mutation test
python research/test_m2.py                                   # M2: move-state, drop elaboration, O3 (31 tests)
python research/test_m3.py                                   # M3: CFG/NLL, invalidating actions, lifetimes (42 tests)
python research/test_m4.py                                   # M4: contracts Tier 0, Liskov, runtime traps (38 tests)
python research/measure_s.py                                 # M1d: S on 10 DESIGN/L0 OOP patterns (v2 M14)
python research/measure_d.py                                 # M2: D on classified lifecycle bugs (v2 M15; historical 14/14)
python research/measure_borrow.py                            # M3: D on classified borrow/lifetime bugs (v2 M16; 16/16)
python research/measure_contract.py                          # M4: D on classified contract bugs (v2 M17; 19/19)
python research/test_m5.py                                   # M5: lowering + traps + mutation (23 tests; compiles fixtures with clang++ if available)
python research/measure_lowering.py                          # M5: mutation D_m5 and positive F_m5 (v2 M19; 14/14, 0/29)
python research/lowering.py --file fixtures/borrow/field_disjoint.loki --harness --run  # lower one fixture to C++17 and run
python research/test_m6.py                                   # M6: Lean narrow spike checks (7 tests; compiles Lean if lean is on PATH)
lean lean/M6DropElaboration.lean                             # M6: compile the drop-elaboration model and print axioms
python research/test_m7.py                                   # M7: SPEC-DELTA fences, 56 proposed fixtures, manifest, issues/report (10 tests)
python research/vyn_front.py --up D:\project\Ivy\ivyc        # M7: read-only Vyn 0.7 syntax gate (no writes upstream)
```

The box tool decides *whether* a function can be checked; the L1 checker decides *what is wrong*
with it. A fixture header carries both expectations, so a rule change that breaks a case fails
a command instead of an argument.

## Status

| Phase | Scope | State |
|---|---|---|
| L0 | Semantic delta table, ten OOP patterns, success metrics | ✅ done ([METRICS.md](METRICS.md) M0–M10) |
| G1–G6 | Instrument gates: oracle audit, ports, blind audit, bug catch rate | ✅ G1 39/40 · G2 +6.1 pts `A%` on the data path · G4 blind audits 89% stratified, 83% on Poco · G5 `D` = 76% of bugs caught, `F` = 1/19 · **G6 the FFI port drops `A%` to 24%, and it loses RAII** ([METRICS.md](METRICS.md) M5–M10) |
| L1 | Heimdall frontend, places, CFG | 🚧 subset parser + places + loans + statement-level CFG/liveness (M3); full expression CFG ⏳ |
| L2 | Borrow core (places, field-disjoint, `mutable`) | 🚧 declaration-time conflicts + NLL-lite active-loan invalidating actions done (M3); variance/free-region inference ⏳ |
| L3 | `this`, reborrow, upcast, two-phase calls | ⏳ |
| L4 | Temporaries, lifetime extension, `T&&` move effects | ⏳ |
| L5 | Foreign handles, GC scopes, FFI boundary | ⏳ |
| L6 | Emit C++17, mutation tests, metrics, spec delta | ⏳ |

The L0-L6/G1-G6 work above is archived on `archive/loki-l0-l6`; the active
direction is Plan v2 in [PLAN.md](PLAN.md) (safe OOP, starting with the type
table and place model in Heimdall):

| Plan v2 milestone | Scope | State |
|---|---|---|
| M0 | v2 baseline, fixture runner, G9 issue draft | ✅ done |
| M1 | type table, places, receiver reborrow, first `S` | ✅ done (`S = 7/10 = 0.70`, METRICS M14) |
| M2 | owned place, place move-state, drop flags/elaboration, O3 | ✅ done (`D = 14/14 = 1.00`, 23/23 fixtures, METRICS M15) |
| M3 | NLL-lite on CFG + loans/regions, `L0140` minimal | ✅ done (`D = 16/16 = 1.00`, 28 NLL fixtures, 51/51 total at M3, METRICS M16) |
| M4 | contracts Tier 0 (`requires`/`ensures`/`invariant`), Liskov, runtime trap | ✅ done (`D_contract = 19/19 = 1.00`, 22 contract fixtures, 73/73 total, 38 tests, METRICS M17) |
| M5 | Python→C++17 reference lowering, runtime traps, mutation tests | ✅ done (`D_m5 = 14/14 = 1.00`, `F_m5 = 0/29`, 29/29 positive fixtures compile/run, 23 tests, METRICS M19) |
| M6 | Lean narrow spike (drop elaboration / drop flags), `not modeled` list | ✅ done (491 Lean lines, `dropElaboration_sound`, no `sorryAx`, 7 tests, METRICS M20) |
| M7 | Final spec delta + proposed fixtures + Vyn syntax check | ✅ done (28 delta IDs, 56 proposed `.vyn` fixtures, 57 spec fences parse clean, 10 tests, 190 total M1–M7, METRICS M21) |

Box A is measured from syntax, and blind audits ([METRICS.md](METRICS.md) M7, M8, M11) say
exactly how far that gets: the classifier agrees with a semantic rubric on **89.0%** of a stratified
3-corpus sample (Wilson 85.0–92.1), and **83.0%** on Poco (the corpus that matters), where it
over-calls A on **18%** of units. Correcting the pooled 66.0% of C++ as written by that precision gives
**54.3%** (per-corpus weighting) to **59.1%** (pooled precision); using only the two older Poco samples
gives **49.1%**. The 50% kill threshold sits *inside* that range, so the retrofit verdict is
**inconclusive**, not decided — what survives is that syntax-only labelling inflates `A%` by at least
10 points. The hand-ported module keeps 90.9% because porting removes the categories the rubric
punishes. Every number is quoted with its revision and its correction factor.

## Principles

1. **Measure before building.** Every rule is judged by a number, not by taste.
2. **One rule, one fixture.** A rule without a failing fixture is a wish.
3. **No third escape hatch.** The lab uses Vyn's two: `unsafe` and `unverified`.
4. **The lab never edits upstream.** Vyn's `selfhost/` is read-only from here.
5. **Wrong is allowed, silent is not.** A rejected design is a result, too.

## Related documents

- **[REPORT.md](REPORT.md)** — the single document to read or send: the four questions answered with numbers, the error bars, and what Vyn would have to accept to use the result.
- **[PROPOSAL.md](PROPOSAL.md)** — the five asks addressed to `vynlang/vyn`, each tied to a measurement, a fixture and a test.
- **[EXTENSION.md](EXTENSION.md)** — the extension design behind those asks (grammar, capability mapping, hypotheses, read-only gate).
- **[PLAN.md](PLAN.md)** — roadmap, metrics, kill criteria, decision log.
- **[DESIGN.md](DESIGN.md)** — the semantic delta, rules R1–R9, `T&&` effects, GC model.
- **[SUBSET.md](SUBSET.md)** — what real C++ modules (`http_parser`, a dispatch loop, `Poco::Thread`) cost to rewrite in the target subset.
- **[vynlang/vyn](https://github.com/vynlang/vyn)** — the upstream language and compiler.
- **[spec/ownership.md](spec/ownership.md)** — the rules Vyn ships today.

## License

Apache License 2.0. `docs/` and `spec/` are copied from
[vynlang/vyn](https://github.com/vynlang/vyn) and remain under the same license.