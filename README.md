<div align="center">

# 🎭 Vyn Loki Research

**Loki breaks the rules. Heimdall watches.**

</div>

A research lab for features that may one day land in
[Vyn](https://github.com/vynlang/vyn): Rust-style ownership, borrowing and
lifetime checking on top of C++-shaped object-oriented semantics — no garbage
collector, no runtime overhead, native C++ ABI.

**Repository:** <https://github.com/vynlang/Loki>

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
| `docs/` | Vyn user documentation, kept as reference (copied verbatim from `vynlang/vyn`) |
| `spec/` | Vyn ownership / lifetime / type specification (copied verbatim) |
| `research/` | **Heimdall** — the lab checker (planned; see [PLAN.md](PLAN.md)) |
| `fixtures/` | One program per rule: positive and negative (planned) |

Nothing under `research/` or `fixtures/` exists yet. Phase **L0** is paper only.

## Status

| Phase | Scope | State |
|---|---|---|
| L0 | Semantic delta table, ten OOP patterns, success metrics | 🚧 in progress |
| L1 | Heimdall frontend, places, CFG | ⏳ |
| L2 | Borrow core (places, field-disjoint, `mutable`) | ⏳ |
| L3 | `this`, reborrow, upcast, two-phase calls | ⏳ |
| L4 | Temporaries, lifetime extension, `T&&` move effects | ⏳ |
| L5 | Foreign handles, GC scopes, FFI boundary | ⏳ |
| L6 | Emit C++17, mutation tests, metrics, spec delta | ⏳ |

## Principles

1. **Measure before building.** Every rule is judged by a number, not by taste.
2. **One rule, one fixture.** A rule without a failing fixture is a wish.
3. **No third escape hatch.** The lab uses Vyn's two: `unsafe` and `unverified`.
4. **The lab never edits upstream.** Vyn's `selfhost/` is read-only from here.
5. **Wrong is allowed, silent is not.** A rejected design is a result, too.

## Related documents

- **[PLAN.md](PLAN.md)** — roadmap, metrics, kill criteria, decision log.
- **[DESIGN.md](DESIGN.md)** — the semantic delta, rules R1–R9, `T&&` effects, GC model.
- **[vynlang/vyn](https://github.com/vynlang/vyn)** — the upstream language and compiler.
- **[spec/ownership.md](spec/ownership.md)** — the rules Vyn ships today.

## License

Apache License 2.0. `docs/` and `spec/` are copied from
[vynlang/vyn](https://github.com/vynlang/vyn) and remain under the same license.