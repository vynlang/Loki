# Issue drafts — Loki → `vynlang/vyn`

Drafts written by Loki for upstream maintainers. **Loki only writes the drafts
here; it does not open, edit, or comment on upstream issues or pull requests.**

Every draft must:

- cite the Vyn commit (`106d8d2` for the 0.7.0 baseline) and `path:line` evidence;
- state whether the claim is source-read, spec-quoted, or actually run;
- propose an action for maintainers without editing `D:\project\Ivy\ivyc`.

| Draft | Topic | Baseline | Status |
|---|---|---|---|
| [0001-ownership-spec-line-refs.md](0001-ownership-spec-line-refs.md) | `spec/ownership.md` §7 line references drifted from code (G9) | `106d8d2` | **resolved upstream in `c2914b2`; Loki verified 2026-12-25** |
| [0002-unsafe-c1-move-guard.md](0002-unsafe-c1-move-guard.md) | `unsafe` still bypasses MIR C1 move guard (D30) | `106d8d2` | **acknowledged upstream 2026-12-25; decision pending** |
| [0003-spec-delta-fixtures-proposal.md](0003-spec-delta-fixtures-proposal.md) | Spec delta + 56 proposed ownership/lifecycle/contract fixtures; `L0190`/`L0183` split | `106d8d2` | **draft, revised 2026-12-25 — ready to resend** |

When a draft is actually filed by a maintainer, record the upstream issue
number here and keep the draft text unchanged (append a “Filed as …” line).
