#!/usr/bin/env python3
"""Measure M5 reference lowering: D_m5 mutation detection and F_m5 false positives.

D_m5 is measured on a safe/mutant pair set covering the four required bug
classes (dangling, double-move, use-after-move, wrong-field), plus runtime
obligations that the M1-M4 checker accepts but C++17 emission must trap:
bounds/modulo/division (`L0190`) and contracts/invariants (`L0183`).

A checker-class case is caught when the mutant reports the expected diagnostic
code on the line marked `// BUG`; lowering is never entered for rejected
mutants.  A runtime-class case is caught when the mutant is accepted by the
checker, lowers, compiles, and traps with the expected code on the marked line.
The safe half of every case must be checker-clean and, when a C++17 compiler is
available, compile and run without a trap.

F_m5 is measured on all accepted fixtures (the same 29 fixtures used by M5):
it counts accepted fixtures that fail to lower, compile, or run (or trap)
in the emitted harness.  If no C++17 compiler is available, runtime cases are
reported as skipped rather than silently counted as caught.

Run:
    python research/measure_lowering.py
    python research/measure_lowering.py --json
"""
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import heimdall_l1 as h  # noqa: E402
import lowering  # noqa: E402

POSITIVE_DIRS = ('borrow', 'lifecycle', 'nll', 'contracts')
EXPECTED_POSITIVE = 29
TRAP_RE = re.compile(r'LOKI-TRAP (\w+) @ (\d+):(\d+):')

CASES = [
    {
        'name': 'dangling_return_local',
        'class': 'dangling',
        'mode': 'checker',
        'expect': 'L0140',
        'safe': '''int32 f() { return 1; }
''',
        'bug': '''int32& f() { int32 x = 1; return x; } // BUG
''',
    },
    {
        'name': 'double_move',
        'class': 'double-move',
        'mode': 'checker',
        'expect': 'L0101',
        'safe': '''struct Node { int32 v; };
void f() { Node n = make(); move(n); }
''',
        'bug': '''struct Node { int32 v; };
void f() { Node n = make(); move(n); move(n); } // BUG
''',
    },
    {
        'name': 'use_after_move',
        'class': 'use-after-move',
        'mode': 'checker',
        'expect': 'L0101',
        'safe': '''struct Node { int32 v; };
void f() { Node n = make(); move(n); }
''',
        'bug': '''struct Node { int32 v; };
void f() { Node n = make(); move(n); int32 y = n.v; } // BUG
''',
    },
    {
        'name': 'wrong_field_borrow_alias',
        'class': 'wrong-field',
        'mode': 'checker',
        'expect': 'L0120',
        'safe': '''struct Rect { int32 w; int32 h; };
void grow(Rect& r) { int32& w = r.w; int32& h = r.h; w = w + 1; h = h + 1; }
''',
        'bug': '''struct Rect { int32 w; int32 h; };
void grow(Rect& r) { int32& w = r.w; int32& h = r.w; w = w + 1; } // BUG
''',
    },
    {
        'name': 'wrong_field_after_move',
        'class': 'wrong-field',
        'mode': 'checker',
        'expect': 'L0101',
        'safe': '''struct Pair { int32 a; int32 b; };
void f() { Pair p = make(); int32 m = move(p.a); int32 x = p.b; }
''',
        'bug': '''struct Pair { int32 a; int32 b; };
void f() { Pair p = make(); int32 m = move(p.a); int32 x = p.a; } // BUG
''',
    },
    {
        'name': 'requires_static_false',
        'class': 'contract-static',
        'mode': 'checker',
        'expect': 'L0181',
        'safe': '''requires(n > 0)
int32 f(int32 n) { return n; }
''',
        'bug': '''requires(false) // BUG
int32 f(int32 n) { return n; }
''',
    },
    {
        'name': 'drop_after_move',
        'class': 'drop-error',
        'mode': 'checker',
        'expect': 'L0101',
        'safe': '''struct Node { int32 v; };
void f() { Node n = make(); drop(n); }
''',
        'bug': '''struct Node { int32 v; };
void f() { Node n = make(); move(n); drop(n); } // BUG
''',
    },
    {
        'name': 'bounds_index',
        'class': 'runtime-bounds',
        'mode': 'runtime',
        'expect': 'L0190',
        'safe': '''int32 get(vector<int32>& v) { return v[0]; }
''',
        'bug': '''int32 get(vector<int32>& v) { return v[5]; } // BUG
''',
    },
    {
        'name': 'division_by_zero',
        'class': 'runtime-divzero',
        'mode': 'runtime',
        'expect': 'L0190',
        'safe': '''int32 quot(int32 a, int32 b) { return a / b; }
''',
        'bug': '''int32 quot(int32 a, int32 b) { return a / (b - 1); } // BUG
''',
    },
    {
        'name': 'modulo_by_zero',
        'class': 'runtime-divzero',
        'mode': 'runtime',
        'expect': 'L0190',
        'safe': '''int32 rem(int32 a, int32 b) { return a % b; }
''',
        'bug': '''int32 rem(int32 a, int32 b) { return a % (b - 1); } // BUG
''',
    },
    {
        'name': 'predicate_division_by_zero',
        'class': 'runtime-contract',
        'mode': 'runtime',
        'expect': 'L0183',
        'safe': '''requires(10 / n > 0)
int32 f(int32 n) { return n; }
''',
        'bug': '''requires(10 / (n - 1) > 0) // BUG
int32 f(int32 n) { return n; }
''',
    },
    {
        'name': 'requires_runtime',
        'class': 'runtime-contract',
        'mode': 'runtime',
        'expect': 'L0183',
        'safe': '''requires(n > 0)
int32 f(int32 n) { return n; }
''',
        'bug': '''requires(n < 0) // BUG
int32 f(int32 n) { return n; }
''',
    },
    {
        'name': 'ensures_runtime',
        'class': 'runtime-contract',
        'mode': 'runtime',
        'expect': 'L0183',
        'safe': '''ensures(result <= n)
int32 f(int32 n) { return n; }
''',
        'bug': '''ensures(result <= 0) // BUG
int32 f(int32 n) { return n; }
''',
    },
    {
        'name': 'invariant_runtime',
        'class': 'runtime-contract',
        'mode': 'runtime',
        'expect': 'L0183',
        'safe': '''struct C {
    invariant(count >= 0)
    int32 count;
    int32 get() { return this.count; }
};
''',
        'bug': '''struct C {
    invariant(count > 0) // BUG
    int32 count;
    int32 get() { return this.count; }
};
''',
    },
]

UNCLASSIFIED = [
    'runtime moved-state trap (move-state is checked before lowering; accepted loop move stays accepted)',
    'dynamic dispatch propagation, overload resolution, templates and operator overloading',
    'contract clauses outside the M4 pure fragment (calls, index, old, quantifiers)',
    'runtime borrow/alias checks (borrow conflicts are checker-only)',
    'ABI-compatible layout, MIR or LLVM code generation',
]


def bug_line(src):
    lines = [i + 1 for i, line in enumerate(src.splitlines()) if '// BUG' in line]
    return lines[0] if lines else 0


def positive_fixtures():
    out = []
    for d in POSITIVE_DIRS:
        for p in sorted((HERE.parent / 'fixtures' / d).glob('*.loki')):
            src = p.read_text(encoding='utf-8')
            if not h.check_source(src):
                out.append((p, src))
    return out


def evaluate(case, compiler_available):
    notes = []
    safe = case['safe']
    safe_diags = h.check_source(safe)
    safe_ok = not safe_diags
    if safe_diags:
        notes.append('safe program has diagnostics: '
                     + ', '.join(d['code'] for d in safe_diags))
    if compiler_available:
        try:
            run = lowering.lower_and_run(safe)
        except Exception as exc:
            safe_ok = False
            notes.append(f'safe lowering failed: {exc}')
        else:
            if not run.get('available'):
                notes.append('toolchain unavailable during safe run')
            elif not run.get('compiled'):
                safe_ok = False
                notes.append('safe program failed to compile')
            elif not run.get('ok'):
                safe_ok = False
                trap = TRAP_RE.search(run.get('stderr') or '')
                notes.append('safe program trapped: '
                             + (trap.group(0) if trap else f"rc={run.get('returncode')}"))
    else:
        notes.append('toolchain unavailable: safe runtime verification skipped')

    bug = case['bug']
    want_line = bug_line(bug)
    bug_res = h.check_source(bug)
    bug_ok = False
    skipped = False
    evidence = 'none'
    if case['mode'] == 'checker':
        hit = [d for d in bug_res if d['code'] == case['expect']]
        if hit:
            d = hit[0]
            if want_line and d['line'] != want_line:
                notes.append(f"diagnostic line {d['line']} != marked BUG line {want_line}")
            else:
                bug_ok = True
                evidence = f"{d['code']} @ {d['line']}:{d['col']}"
        elif bug_res:
            d = bug_res[0]
            evidence = f"{d['code']} @ {d['line']}:{d['col']}"
        else:
            evidence = 'no diagnostic'
    else:
        if bug_res:
            notes.append('runtime mutant has static diagnostic(s): '
                         + ', '.join(d['code'] for d in bug_res))
            evidence = 'rejected before runtime: ' + bug_res[0]['code']
        elif not compiler_available:
            skipped = True
            evidence = 'skipped (no C++17 compiler)'
        else:
            try:
                run = lowering.lower_and_run(bug)
            except Exception as exc:
                notes.append(f'runtime mutant lowering failed: {exc}')
                evidence = 'lowering error'
            else:
                if not run.get('compiled'):
                    notes.append('runtime mutant failed to compile')
                    evidence = 'compile error'
                else:
                    trap = TRAP_RE.search(run.get('stderr') or '')
                    if run.get('ok') or trap is None:
                        evidence = 'no trap'
                    elif trap.group(1) != case['expect']:
                        evidence = f'{trap.group(1)} @ {trap.group(2)}:{trap.group(3)}'
                    elif want_line and int(trap.group(2)) != want_line:
                        evidence = f'{trap.group(1)} @ {trap.group(2)}:{trap.group(3)}'
                        notes.append(f"trap line {trap.group(2)} != marked BUG line {want_line}")
                    else:
                        bug_ok = True
                        evidence = f'{trap.group(1)} @ {trap.group(2)}:{trap.group(3)}'

    return {
        'name': case['name'], 'class': case['class'], 'mode': case['mode'],
        'expect': case['expect'], 'safe_ok': safe_ok, 'bug_ok': bug_ok,
        'violation': bug_ok and safe_ok, 'skipped': skipped,
        'evidence': evidence, 'notes': notes,
    }


def measure_positives(compiler_available, positives):
    failures = []
    if not compiler_available:
        return {'total': len(positives), 'ok': 0, 'failures': [], 'skipped': True}
    ok = 0
    for p, src in positives:
        try:
            run = lowering.lower_and_run(src)
        except Exception as exc:
            failures.append({'fixture': str(p.relative_to(HERE.parent)),
                             'reason': f'lowering error: {exc}'})
            continue
        if not run.get('available'):
            failures.append({'fixture': str(p.relative_to(HERE.parent)),
                             'reason': 'toolchain unavailable'})
            continue
        if not run.get('compiled'):
            failures.append({'fixture': str(p.relative_to(HERE.parent)),
                             'reason': 'compile error'})
            continue
        if not run.get('ok') or 'LOKI-TRAP' in (run.get('stderr') or ''):
            failures.append({'fixture': str(p.relative_to(HERE.parent)),
                             'reason': 'runtime trap or non-zero exit'})
            continue
        ok += 1
    return {'total': len(positives), 'ok': ok, 'failures': failures, 'skipped': False}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    as_json = '--json' in argv
    compiler = lowering.find_compiler()
    compiler_available = compiler is not None
    results = [evaluate(c, compiler_available) for c in CASES]
    classified = [r for r in results if not r['skipped']]
    caught = sum(1 for r in classified if r['violation'])
    total = len(classified)
    d = caught / total if total else 0.0
    static_caught = sum(1 for r in classified
                        if r['violation'] and r['mode'] == 'checker')
    runtime_caught = sum(1 for r in classified
                         if r['violation'] and r['mode'] == 'runtime')
    pos = measure_positives(compiler_available, positive_fixtures())
    f_count = len(pos['failures'])
    f_rate = (f_count / pos['total']) if (pos['total'] and not pos['skipped']) else None
    if as_json:
        print(json.dumps({
            'toolchain': compiler, 'compiler_available': compiler_available,
            'caught': caught, 'classified': total, 'D_m5': d,
            'static_caught': static_caught, 'runtime_caught': runtime_caught,
            'skipped': sum(1 for r in results if r['skipped']),
            'positive': pos, 'F_m5': f_rate,
            'results': results, 'unclassified': UNCLASSIFIED,
        }, ensure_ascii=False, indent=2))
    else:
        print(f'toolchain: {compiler or "unavailable"}')
        print(f'{"case":26} {"class":17} {"mode":7} {"expect":7} {"evidence":22} verdict')
        for r in results:
            if r['skipped']:
                verdict = 'SKIP'
            else:
                verdict = 'CAUGHT' if r['violation'] else 'MISS'
            print(f'{r["name"]:26} {r["class"]:17} {r["mode"]:7} '
                  f'{r["expect"]:7} {r["evidence"]:22} {verdict}')
            for note in r['notes']:
                print(f'{"":26} ! {note}')
        print(f'D_m5 = {caught}/{total} = {d:.2f} '
              f'(checker={static_caught}, runtime={runtime_caught})')
        if pos['skipped']:
            print(f'F_m5 = skipped (no C++17 compiler; positives={pos["total"]})')
        else:
            print(f'F_m5 = {f_count}/{pos["total"]} = {f_rate:.2f} '
                  f'(positive fixtures compiled/run OK: {pos["ok"]}/{pos["total"]})')
            for fail in pos['failures']:
                print(f'  FAIL {fail["fixture"]}: {fail["reason"]}')
        if pos['total'] != EXPECTED_POSITIVE:
            print(f'  ! expected {EXPECTED_POSITIVE} positive fixtures, found {pos["total"]}')
        print(f'unclassified (outside M5 model, {len(UNCLASSIFIED)}):')
        for item in UNCLASSIFIED:
            print(f'  - {item}')
    if not compiler_available:
        missed_static = [r for r in results
                         if not r['skipped'] and not r['violation']]
        return 0 if not missed_static else 1
    return 0 if (caught == total and f_count == 0) else 1


if __name__ == '__main__':
    sys.exit(main())
