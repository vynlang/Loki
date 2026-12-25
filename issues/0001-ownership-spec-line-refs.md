# Issue draft 0001 — `spec/ownership.md` line references no longer match `main`

> **Status**: RESOLVED UPSTREAM — fixed in `vynlang/vyn` commit
> `c2914b2820a94d739088d110321a7e4b5aa04c56` (`c2914b2`, 2026-12-25,
> documentation only); verified by Loki against `c2914b2`. Initially written
> by Loki research (read-only) against baseline
> `106d8d24d9d1cfd9f0d8a2a8f0bc89a8ea959801` (Vyn 0.7.0 / Olympia,
> 2026-12-23); not filed as an upstream issue.

## Summary

`spec/ownership.md` was last updated on 2026-12-20, but the line references in
§7.1–§7.5 no longer point at the cited functions on `main` (`106d8d2`). Most
references are off by tens to hundreds of lines, so a reader auditing the O3
table lands in the wrong function or the wrong branch.

This is a documentation-only report. Loki does not edit upstream files.

## Evidence

Line numbers below are 1-based, from `D:\project\Ivy\ivyc` at `106d8d2`.
“Spec says” quotes `spec/ownership.md` §7.1–§7.5.

| Spec says | Actual on `106d8d2` |
|---|---|
| `hir_builder.vyn:1142` `require_unsafe` (guard `:1143`) | `selfhost/hir/hir_builder.vyn:1363` (guard `:1364`) |
| `check_borrow:1295` (reject branches `:1324`, `:1340`, `:1368`) | `selfhost/mir/mir_builder.vyn:1368` |
| `check_assign_borrow:1400` (`:1428`, `:1444`) | `selfhost/mir/mir_builder.vyn:1473` |
| `check_return:1684` (`:1736`, `:1765`, `:1785`) | `selfhost/mir/mir_builder.vyn:2301` |
| `check_ref_binding:1810` (`:1838`) | `selfhost/mir/mir_builder.vyn:2427` |
| `register_borrower:1464` | `selfhost/mir/mir_builder.vyn:1537` |
| `release_borrows_in_scope:1499` | `selfhost/mir/mir_builder.vyn:1572` |
| `in_unverified` (`mir_builder.vyn:1285`) | `selfhost/mir/mir_builder.vyn:1358` |
| `check_store` (`mir_builder.vyn:1859`, guard `:1860`) | `selfhost/mir/mir_builder.vyn:2476` (guard `:2477`) |
| move guard C1 `mir_builder.vyn:2205`, `:2466` | `selfhost/mir/mir_builder.vyn:2822`, `:3148` (audit branches `:2827`, `:3153`) |
| `mark_moved_out` `mir_builder.vyn:2491` | `selfhost/mir/mir_builder.vyn:2244` |
| `st_unsafe` `mir_builder.vyn:3077`; `st_unverified` `:3090` | `selfhost/mir/mir_builder.vyn:3818`; `:3831` |
| reset depth `mir_builder.vyn:756`, `:3738` | `selfhost/mir/mir_builder.vyn:829–830`, `:4530–4531` |
| `add_borrow_state` (`:1314`) | `selfhost/mir/mir_builder.vyn:1305` |
| HIR moved-out check `hir_builder.vyn:5687`; mark `:6325` | `selfhost/hir/hir_builder.vyn:6317–6318`; mark `:3528` (called at `:7102`) |
| `emitter.vyn:958` bounds check (guard `:960`, call `:2579`, branch `:2567`) | `selfhost/codegen/emitter.vyn:1276` (guard `:1278`, call `:5017`, branch `:5015`) |

The table is representative, not exhaustive; the rest of §7 contains the same
drift. The prose claims themselves were not checked for semantic change here —
only whether the references resolve to the intended functions/branches.

## Reproduction

```text
git -C <vyn> rev-parse HEAD
rg -n "void require_unsafe|bool check_borrow|void check_assign_borrow|void register_borrower|void release_borrows_in_scope|void check_return|void check_ref_binding|void mark_moved_out|bool is_moved_out|bool in_unverified|void st_unsafe|void st_unverified|void check_store" selfhost/hir/hir_builder.vyn selfhost/mir/mir_builder.vyn
rg -n "void emit_bounds_check|emit_bounds_check\(" selfhost/codegen/emitter.vyn
```

## Suggested fix

Rewrite the line references in `spec/ownership.md` §7.1–§7.5 against
`106d8d2`, and consider citing **function names plus a tag/commit** instead of
bare line numbers so the table stays stable across releases. A short note at
the top of §7 stating which commit the refs were checked against would help
auditors.

## Impact

- Reading the O3 capability table (§7.1) requires guessing which function is
  meant; this makes an independent audit of `unsafe` / `unverified` harder and
  more error-prone.
- No compiler behaviour change is requested in this issue.

## Verification after upstream fix (`c2914b2`, 2026-12-25)

Upstream refreshed `spec/ownership.md` §2.6, §6.2, §7.1–§7.5 and §8 against
`106d8d2` in `c2914b2` (documentation only; `selfhost/` and `std/` are
unchanged from `106d8d2`). Loki re-read the changed spec and checked every
line reference from the table above plus the additional references reported by
upstream against the files in `D:\project\Ivy\ivyc` at `c2914b2`:

- `require_unsafe` (`:1363`, guard `:1364`), `check_borrow` (`:1368`,
  reject branches `:1396`, `:1412`, `:1440`), `check_assign_borrow`
  (`:1473`, `:1500`, `:1516`), `check_return` (`:2301`, `:2353`,
  `:2382`, `:2402`), `check_ref_binding` (`:2427`, `:2455`),
  `register_borrower` (`:1537`), `release_borrows_in_scope` (`:1572`),
  `in_unverified` (`:1358`), `check_store` (`:2476`, guard `:2477`);
- move guards `:2822`, `:3148` (audit branches `:2827`, `:3153`),
  `mark_moved_out` (`:2244`), `st_unsafe` (`:3818`), `st_unverified`
  (`:3831`), reset `:829-830`, `:4530-4531`, `add_borrow_state` (`:1305`),
  caller sites `:3665`, `:3666`, `:3677-3678`;
- HIR check `hir_builder.vyn:6317-6318`, `mark_moved_out` `:3528` (called
  `:7102`); emitter bounds check `emitter.vyn:1276`, guard `:1278`, call
  `:5017`, branch `:5015`;
- upstream extras: `app/main.vyn:767` / `:781`, `app/pipeline.vyn:1370`,
  `codegen/cgdrive.vyn:73`, `mir/mirdrive.vyn:133`, `for` increment
  `hir_builder.vyn:6137` vs `:6144`, pool strides `hir_builder.vyn:431`
  (`HFunction*184`), `:434`, `:437`, `parsing/parser.vyn:400-401`,
  `mir_builder.vyn:759` / `:767`.

**Result:** no remaining line-reference drift found in the scopes checked.
No compiler behaviour change is requested.
