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
| **[EXTENSION.md](EXTENSION.md)** | The design that makes the asks measurable: front-end grammar gap (now closed — 44/44 files of `selfhost/`+`std/` parse, 0 statements recovered), capability mapping, H1–H6, the read-only CI gate, and the issue/PR checklist |
| `docs/` | Vyn user documentation, kept as reference (copied verbatim from `vynlang/vyn`) |
| `research/port/` | Three modules ported by hand into the subset — no FFI, function pointers, and pthread FFI — each measured |
| **[research/code-memory.html](research/code-memory.html)** | Step-through of three scenes: the Vyn code on the left, and on the right the stack, heap, loans and C pointers it creates at that line |
| **[research/safe-c.md](research/safe-c.md)** | Study of Safe C / Safe C++: what it is, why Vyn is **not** a safe subset of C++, and which rule lessons are still worth reading |
| `spec/` | Vyn ownership / lifetime / type specification (copied verbatim) |
| `research/` | **Heimdall** — `classify_cpp.py` (A/B/C boxes), `heimdall_l1.py` (places, loans, `L0120`/`L0150`), `vyn_front.py` (Vyn 0.7 lexer + parser, read only: 44/44 files), `ast_diff.py` (token-for-token comparison against the upstream driver: 282 042/282 042), `measure_vyn.py` (read-only measurement of a Vyn checkout), `audit.py` (blind audit harness), `report_d.py` + `bugs/` (bug catch rate), `METRICS.md`, worked-example pages |
| `fixtures/` | One program per rule: positive and negative, each with a machine-checked header |

Eight fixtures run today, and three diagnostics are implemented for real:

```text
python research/classify_cpp.py --fixtures fixtures/borrow   # syntax -> box A/B/C
python research/heimdall_l1.py  --fixtures fixtures/borrow   # rules  -> L0101 / L0120 / L0150
```

The box tool decides *whether* a function can be checked; the L1 checker decides *what is wrong*
with it. A fixture header carries both expectations, so a rule change that breaks a case fails
a command instead of an argument.

## Status

| Phase | Scope | State |
|---|---|---|
| L0 | Semantic delta table, ten OOP patterns, success metrics | ✅ done ([METRICS.md](METRICS.md) M0–M10) |
| G1–G6 | Instrument gates: oracle audit, ports, blind audit, bug catch rate | ✅ G1 39/40 · G2 +6.1 pts `A%` on the data path · G4 blind audits 89% stratified, 83% on Poco · G5 `D` = 76% of bugs caught, `F` = 1/19 · **G6 the FFI port drops `A%` to 24%, and it loses RAII** ([METRICS.md](METRICS.md) M5–M10) |
| L1 | Heimdall frontend, places, CFG | 🚧 subset parser + places + loans; CFG and regions ⏳ |
| L2 | Borrow core (places, field-disjoint, `mutable`) | 🚧 declaration-time conflicts done; point-set regions ⏳ |
| L3 | `this`, reborrow, upcast, two-phase calls | ⏳ |
| L4 | Temporaries, lifetime extension, `T&&` move effects | ⏳ |
| L5 | Foreign handles, GC scopes, FFI boundary | ⏳ |
| L6 | Emit C++17, mutation tests, metrics, spec delta | ⏳ |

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