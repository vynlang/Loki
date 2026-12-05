# 🛡️ `unsafe` vs `unverified`

> **Status.** `unverified` is an **accepted design, not a shipped keyword**. It ships in **0.7.0**
> (`I3` in `PLAN.md`), together with the breaking change that takes borrow checking off the list
> of things `unsafe` switches off (`I3b`). Provenance notes and `--warn-unverified-escape` land later, in **0.7.2**
> (`I8`) — §4 and the release table in §9 are the only parts of this page that are not 0.7.0.
>
> **Two versions on one page.** Every table column marked **today** describes the compiler as
> of 0.6 (what you can run now). Columns marked **0.7** describe the target this page designs.
> Where the two differ, the row says so in words. Nothing marked 0.7 is available today.

---

## 0. The rule this page is built on

**The compiler must never claim more than it knows.**

That rule is the reason this page exists at all. A diagnostic that guesses where a value came
from is worse than no diagnostic: it moves the programmer's attention to the wrong line. So
every note described in §4 is attached only when the compiler can prove the path, and is
dropped silently when it cannot.

---

## 1. Two keywords, two different jobs

`unsafe` and `unverified` are **not two severity levels of the same escape hatch**. They answer
different questions, and neither implies the other.

| The question you are actually asking | Keyword |
| :--- | :--- |
| "I need a raw pointer / `nullptr` / deref / `reinterpret_cast` here." | `unsafe` |
| "I have an ownership contract I believe is valid, but Vyn cannot express or check it here." | `unverified` |
| "Both." | Nest them explicitly, one per job. |

### Decision tree

```
Do you need to touch memory the type system does not describe?
  (raw pointer arithmetic, nullptr, deref, reinterpret_cast)
  ├─ yes → unsafe { ... }
  │        (and if you ALSO need borrow-check relief, wrap that part
  │         in unverified { ... } inside it, explicitly)
  └─ no  → Do you have a valid ownership contract Vyn cannot check?
            (arena, FFI handle, refcounted storage, C callback)
            ├─ yes → unverified { ... }
            └─ no  → stay in safe code; do not use either keyword
```

The important consequence: **`unverified` never grants a raw pointer, and `unsafe` is not a
general-purpose "stop checking ownership" switch.** Today it happens to behave like one in
the borrow checker — that is the overloading this design removes (see §5).

### What nesting does, and does not, change

The two flags are **independent**, and either nesting order means the same thing — pick the
one that reads better:

- A keyword covers its **whole lexical extent**, including blocks nested inside it. An
  expression inside `unverified { unsafe { ... } }` is inside both, and so is one inside
  `unsafe { unverified { ... } }`.
- Nesting `unverified` in another `unverified` adds nothing: the inner region was already
  covered. You are not doubling the promise, and you are not doubling the risk either.
- `unsafe` anywhere up the lexical chain grants the raw operations; `unverified` never does.

---

## 2. `unverified` is a promise, not immunity

```vyn
unverified {
    // code
}
```

is the programmer saying: *"I understand the ownership assumptions here. They are mine to
prove, and I take responsibility for them."* It is a **trust boundary**: verification for a
specific set of checks moves from the compiler to the author, for a specific region.

It is **not** a claim that the values inside are safe, and it does not turn a value into an
unconditionally safe value once it leaves the block.

### What you are risking

`unverified` silences the **message**, not the machinery. Drop calls and destructors are still
emitted exactly as before, and code generation is unchanged. The compiler still tracks every
borrow that passes its checks; when a check would fail inside `unverified`, it suppresses that
diagnostic and does **not** register the rejected borrow — a borrow the compiler refused is
never counted later as if it were live. So if your promise is wrong, nothing stops the program:
you get a real **double-free** or **use-after-free** at runtime, or a confusing diagnostic later
in unrelated safe code. Either way the compiler will not point at the line where you broke the
rule. **This cost applies from 0.7.0, with or without any provenance note.**

### What stays true inside the block

- A reference may still escape the block. Escape is allowed; the invariants that keep it
  valid are the author's.
- If the invariants are wrong, the compiler may not report it at the line you broke. It
  reports nothing, or reports somewhere else — see §4.
- Everything in §3 keeps running.

---

## 3. What the compiler still protects inside `unverified`

A common and dangerous misconception: *"inside `unverified`, the compiler stops protecting me."*
It does not. The keyword suppresses **one** group of diagnostics.

| Capability | `safe` | `unsafe` (today) | `unsafe` (0.7) | `unverified` (0.7) |
| :--- | :--- | :--- | :--- | :--- |
| Raw pointer / `nullptr` / deref / `reinterpret_cast` | ✗ | ✓ | ✓ | ✗ |
| Borrow & lifetime messages (`B1`) | ✓ | **off** | **✓ runs** | **suppressed, message only** |
| Borrow bookkeeping that later checks rely on (`B2`) | ✓ | **off** | **✓ runs** | **still runs** |
| Use-after-move rejection (HIR check) | ✓ | ✓ | ✓ | ✓ |
| Runtime bounds check on fixed-size arrays (`C2`) | ✓ | **off** | **off** (named debt) | still emitted |

Before 0.7, `unsafe` switched `B1` and `B2` off with an early return; that is the breaking
change in `PLAN.md` `I3b`. Code that relied on it must say `unverified { }` — and code that
relied on the bookkeeping being skipped cannot be converted at all (§6).

`A`, `B1`, `B2`, `C1` and `C2` are the labels `--audit-unsafe` prints per site (0.7.0). They are
audit labels, not language terms — the table above names what you observe, and only mentions a
label where the label is the useful handle. Inside `unverified`, drop and destructors are still
emitted, code generation is unchanged, bounds checks are still emitted, and the use-after-move
check still fires.

The table row for use-after-move names the first of the two checks, because that is the one you
normally see: `selfhost/hir/hir_builder.vyn:5369`, which runs on the tree before any lowering
(`app/main.vyn:627`, `app/pipeline.vyn:1147` — the `compile()` entry that
`codegen/cgdrive.vyn:72` calls — and `mir/mirdrive.vyn:133`) and rejects the program there.
The audit label `C1` names a second check that runs later; it is not redundant, and it is not
only parity — see below.

### What the audit calls `C1`

The second move check lives in the lowering stage (`selfhost/mir/mir_builder.vyn:2149`, `:2411`).
The first check builds the increment before the body (`hir_builder.vyn:5260` vs `:5267`), so a
move in the body is invisible to it. So
`selfhost/corpus/hir/move/39_for_var_out_of_scope.vyn` with the trailing
`int32 y = i;` replaced by `int32 y = 0;` still builds a complete tree (the `--hir` run prints
the whole thing) and then fails at `3:34: use of moved-out variable 'i'` — the second check is
the only one that rejects it.

Inside `unsafe` that check is off, together with its bookkeeping (`:2149`, `:2411`, and the
`mark_moved_out` at `:2436` are all inside the `unsafe_depth_ == 0` test), so this compiles
today:

```vyn
void f() {
    int32 i = 0;
    for (i = 0; i < 3; i = i + 1) {
        unsafe {
            move(i);
        }
    }
}
```

With `--audit-unsafe` the same file fails at `3:28`. A use written inside the block is still
rejected, by the first check: `int32 x = 1; unsafe { move(x); int32 y = x; }` gives `5:19`.

Practical meaning for you: `unverified` keeps the move check and turns its bookkeeping back on
inside the block. A program that moves a value inside `unsafe` and then reads it in a `for`
increment compiles today and will be **rejected** after migration — a tightening, not a
leniency, and `I3b` has to account for it. Do not rely on `unverified` to make a move check
lenient; it does not, and it is not supposed to. The audit itself runs the check, so an audited
file can exit non-zero where a plain compile exits zero: the audit reports what migration will
do, not what the current compiler does.

And a warning about what 0.7 does **not** fix: after the migration, `unsafe` still leaves this
second move check off. The release takes the borrow/lifetime powers away from `unsafe`, so it
becomes **A + C2** — raw operations and suppressed bounds checks — but the `for`-increment hole
above stays compilable inside `unsafe`. Only `unverified` runs the check.

---

## 4. The provenance note (not in 0.7.0)

> **Not in 0.7.0.** `unverified { }` ships in 0.7.0 with suppression only. The note described
> here is **0.7.2** (`I8`): 7.x opens one language package per release, and provenance is not
> one of the three closures 0.7.0 must ship. Its first version covers only paths it can prove
> **directly**, inside one function; paths through calls need callee summaries, which come
> after it, not before. If you are on 0.7.0, this whole section does not apply to you — §2
> already told you the cost.

### What the compiler gives back

When a diagnostic in safe code involves a value that passed through an `unverified` block, the
compiler attaches a **note** to it — never a warning of its own, never an error of its own:

```text
error: cannot borrow `buf` as mutable — it is already immutably borrowed
note: this value passed through an `unverified` block at src/arena.vyn:42
note: the ownership assumptions made there are the programmer's responsibility
```

Rules that make the note trustworthy:

1. **Only when provable.** The first release attaches the note only for path shapes it can
   follow cheaply: direct identifier-to-identifier assignment within the same function,
   initialization from an expression containing the `unverified` block, and direct escape from
   the block. A call needs a **callee summary** — that is exactly why the note is not in 0.7.0,
   and why the whitelist starts without calls. Field access, element access, calls without a
   summary, casts and pointers: **no note** — the compiler stays silent rather than guesses.
2. **All hops, in dataflow order.** If a value crossed several `unverified` blocks, every
   position is listed; the compiler does not pick the nearest one.
3. **A note is context, never a diagnostic.** It cannot fail a build on its own.
4. **Deterministic.** Provenance metadata is collected on every build; only the *display* is
   gated by a flag. That costs a little memory in every build, not only in flagged builds, and
   the cost is accepted so that two builds of the same input can never disagree.
5. **Silence is not a safety certificate.** No note means "not provable", not "came through
   safe code".

### When the note does not appear

A concrete shape, so you do not read rule 5 as boilerplate:

1. A value comes out of an `unverified` block in function `f`.
2. It is passed to `g`, and `g` has no callee summary yet.
3. The compiler loses the path there.
4. Later, in safe code, a borrow diagnostic appears on that value.
5. **No note is printed** — the compiler cannot prove the path, and rule 1 forbids guessing.

The diagnostic is real, and it may well be the consequence of the assumptions you made in `f`.
With no note, your move is to audit the `unverified` blocks the value could have come through,
not to conclude that the value came from safe code.

---

## 5. What `unsafe` really does today

`unsafe` currently overloads five independent capabilities (raw-pointer privilege; borrow and
lifetime diagnostics; borrow bookkeeping; MIR move-state guards; and runtime bounds-check
relaxation). Only the first is the reason the keyword exists. The rest is history being
grandfathered.

**0.7 changes this** (`PLAN.md` `I3b`): `unsafe` keeps only the raw-pointer privilege and
keeps the bounds-check relaxation (still named debt, still not part of its definition).
Borrow and lifetime messages — `B1` — and borrow bookkeeping — `B2` — stop being suppressed by
`unsafe`; code that relied on that must say `unverified { }`.

Two of the old behaviours are worth knowing as a user (both still true **before** 0.7):

- **Borrow checking is off inside `unsafe`** — not merely quieter: the bookkeeping that later
  diagnostics depend on is skipped too, which is why escaping a borrow out of an `unsafe` block
  can silently disarm a later check.
- **`unsafe` disables the runtime bounds check on fixed-size array indexing.** This is a named
  technical debt, not part of the definition of `unsafe`
  (`codegen/emitter.vyn:974`, reached from `:2515`; only fixed-size arrays are affected).
  **Do not use `unsafe` to obtain faster array indexing.** That behaviour is an implementation
  accident, not a language guarantee, and it may change independently of your code (`I10`
  exists to change it).

---

## 6. Migrating code that already uses `unsafe`

Do not `sed` `unsafe` into `unverified`. The two keywords grant different things, and a block
that was written under the old rules may have been relying on the extra relaxation.

The audit (`--audit-unsafe`) ships with 0.7.0 (`I2`); until then, classify each site by hand.
The audit prints one line per class that applies to a site — **a site can carry several**,
because the capabilities are independent. The classes are `A` raw operation, `B1` borrow
message, `B2` borrow bookkeeping, `C1` MIR move guard, `C2` bounds-check relaxation. Seeing `A`
on a site does not mean `B1` or `B2` is irrelevant there. The audit prints the classes, not a
recommendation — this table is the recommendation:

| What the site actually needs | What to write |
| :--- | :--- |
| Raw operation only (`A`) | keep `unsafe { }` |
| Borrow message only (`B1`) | convert to `unverified { }`, then **re-run the tests** |
| Raw operation **and** borrow relief | nest both, one per job, either order (§1) |
| Relied on the bookkeeping being skipped (`B2`) | **no keyword reproduces that** — it was a latent bug; fix the code |
| Only silencing a message you did not understand | do not convert; understand it first |

Why "only `B1`" is still worth converting: the bookkeeping stays on, so a borrow that escapes
the block remains visible to later checks **while the reference is live**. It is not a claim
that the borrow outlives the block: when the reference's own scope ends, the borrow is released
as usual. That is the benefit and the warning at once — a previously silent escape can now
report at a later line. That report is the compiler working, not `unverified` failing.

```vyn
// today: the borrow is taken inside unsafe, so it is never recorded
int32 x = 1;
unsafe {
    const int32& b = x;   // check_borrow returns early: no borrower registered
}
x = 2;                    // silent — measured: compiles clean today
```

```vyn
// after 0.7: the same code with the contract stated instead
int32 x = 1;
unverified {
    const int32& b = x;   // bookkeeping runs; the borrow is recorded
}
x = 2;                    // now reports: cannot assign to 'x' — it is immutably borrowed
```

That new error is exactly the class of report that shows up after migration. It is not
`unverified` misbehaving: with the old `unsafe`, the borrow was invisible to every later check,
which is the latent bug the migration exposes. (Measured on the current compiler: the first
block compiles clean, and the same borrow written in safe code reports `cannot assign to 'x' —
it is immutably borrowed`. Once bookkeeping runs inside the block, that is the diagnostic you
get.)

---

## 7. When not to use `unverified`

- You need a raw pointer, `nullptr`, pointer arithmetic, or `reinterpret_cast` → `unsafe`.
- You want the compiler to stop warning you about something you have not reasoned about.
  That is the case this keyword is designed to make visible, not to hide.
- You need a per-function marker on a public API. `unverified fn` is **not scheduled**: it is
  considered for 0.7.1 (`I7`) only if a real public-API/FFI case appears, and it is not
  committed. Use the block for now.
- **The ownership model can express your case.** Before reaching for the keyword, check the
  model: `expected<T, E>` for a fallible result, `optional<T>` for a maybe-value, a lifetime
  annotation when the only problem is that a borrow's validity is not visible to the caller.
  If a plain type says what you mean, use it: the compiler then checks it, instead of you.

---

## 8. A wrapper that legitimately needs `unverified`

> **Sketch.** This does not compile **today** (0.6), because `unverified` ships in 0.7.0.
> Everything except the `unverified { }` wrapper — including the input checks below — compiles
> on the current compiler and was checked against it.

```vyn
#pragma vyn cnumber

extern "C" void __vyn_panic(const char* msg, int line);

struct Arena {
    char* base;   // points at `cap` bytes of live storage, owned elsewhere
    long used;    // bytes handed out so far, kept in [0, cap]
    long cap;     // bytes the storage really holds

    // Reserves `n` bytes and returns a reference to the first one.
    // The arena never reallocates, so a returned reference stays valid as long
    // as the arena lives. Invariants — yours to keep, the compiler cannot check them:
    //   1. `base` points at `cap` bytes of live storage (non-null is checked).
    //   2. `base` is not freed while any returned reference is alive.
    //   3. Nothing else writes the reserved bytes while the reference is alive.
    //   4. The arena itself outlives every reference it handed out.
    //   5. `__vyn_panic` does not return.
    const char& alloc(long n) {
        // Reject what can be rejected. With n > 0 and used in [0, cap], the
        // bounds test below cannot overflow: it is `n > cap - used`.
        if (n <= 0) {
            unsafe { __vyn_panic("arena: n must be positive", 0); }
        }
        if (this.used < 0 || this.used > this.cap) {
            unsafe { __vyn_panic("arena: used out of range", 0); }
        }
        if (n > this.cap - this.used) {
            unsafe { __vyn_panic("arena overflow", 0); }
        }
        unverified {
            // SAFETY: (1)-(5) above. The pointer work below is `unsafe`; the
            // borrow contract is what `unverified` covers. One keyword per job.
            unsafe {
                if (this.base == nullptr) {
                    __vyn_panic("arena: base is null", 0);
                }
                const char& r = this.base[this.used];
                this.used = this.used + n;
                return r;
            }
        }
    }
};
```

Why this shape, and not a shorter one:

- `this.base[this.used]` is pointer indexing. Outside `unsafe` the compiler says *pointer
  indexing requires an `unsafe` block* — `unverified` does not lift that. Both keywords are
  present because there are two jobs.
- `n` is a **byte** count: the reference points at the first reserved byte, and `used` advances
  by `n`. If you need `n` objects, compute the byte count at the call site.
- The three input checks are part of the contract, not boilerplate: `n <= 0` would hand out a
  reference to nothing (or move `used` backwards); `used` outside `[0, cap]` means the struct
  was corrupted elsewhere; and `n > cap - used` is the overflow-free way to say
  `used + n > cap`. `used + n` is never computed directly.
- What the code **cannot** check is that `base` really points at `cap` live bytes: only the
  caller knows that. That is invariant 1, and `base == nullptr` is checked only because null is
  the one failure the struct can see.
- There is no `reserve` method here on purpose. A growing arena reallocates, and reallocating
  would invalidate every reference it already returned — an invariant this struct cannot
  enforce. If you add one, state that it may only be called while no reference is alive.
- `#pragma vyn cnumber` is required: `char` and `long` are C number types in Vyn, and fields
  using them do not parse without it.

Two things to notice. First, the reference **escapes** the block, which §2 says is allowed. The
bookkeeping registers the borrow while it is live, but it does not establish that the arena
outlives it — that relation is the invariant you wrote down. If the arena is destroyed while
the reference is still alive, the program can read freed storage: keep the arena longer than
every reference, or return a value instead of a reference.

Second, the `// SAFETY:` comment is not checked by the compiler; **your reviewers** check it. It
is the only thing they can check against.

---

## 9. What to expect, and when

| Version | What you get |
| :--- | :--- |
| **0.7.0** | `--audit-unsafe` classification and `--audit-mir-after-hir-error`; `unverified { }` blocks, suppression limited to `B1`; **breaking**: `unsafe` loses `B1`/`B2`; this page goes *shipped* |
| **0.7.1** (`I7`) | `unverified fn` — only if real public-API/FFI demand appears; not committed |
| **0.7.2** (`I8`) | provenance notes for provable paths, `--warn-unverified-escape` |
| **later 0.7.x** | provenance through callee summaries, wider path shapes |
| **0.8** | libraries only: no new syntax, no language design changes |

Two honest caveats:

- **0.7.0 does not wait for the notes.** It ships with suppression only; adoption does not
  depend on `I8`.
- **A version in this table is a plan, not a commitment.** A package ships when its gate is
  green, and it may slip to a later 0.7.x. Do not schedule work that requires a feature this
  table places in a future release without checking `PLAN.md` first.

---

## 10. Where the rules live

- Normative semantics, capability table and schedule: `spec/ownership.md` §7 (§7.1 capabilities,
  §7.2 `unverified` semantics, §7.6 provenance, §7.7 schedule).
- Implementation anchors, with the guard line separated from the function that owns it:
  `hir/hir_builder.vyn:1185` `require_unsafe` (guard `:1186`);
  `mir/mir_builder.vyn:1272` `check_borrow` (guard `:1273`), `:1368` `check_assign_borrow`
  (`:1369`), `:1631` `check_return` (`:1643`), `:1754` `check_ref_binding` (`:1755`) — the four
  live `B1` diagnostics; `:1429` `register_borrower` (`:1431`), `:1467`
  `release_borrows_in_scope` — the bookkeeping; `:2149` and `:2411` — MIR move guards, with the
  HIR check at `hir_builder.vyn:5369`; `codegen/emitter.vyn:974` (`C2`), single call `:2515`.
- `docs/Ownership/Unsafe_and_Casts.md` — what counts as a raw operation (`A`).
