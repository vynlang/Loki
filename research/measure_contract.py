#!/usr/bin/env python3
"""Measure contract D: classified contract bugs caught by M4.

Each case has a safe program (must be clean, and must not trap when a runtime
invocation is supplied) and a bug mutant.  Static/diagnostic mutants are caught
when the expected diagnostic code is reported on the line marked `// BUG`;
runtime mutants are caught when the contract plan produces a deterministic
L0183 trap for the supplied call values.  Diagnosed size is caught / classified.
Cases outside the Tier 0 model are listed separately, not hidden in D.

Run:
    python research/measure_contract.py
    python research/measure_contract.py --json
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import heimdall_l1 as h  # noqa: E402
from contract_runtime import ContractRuntime  # noqa: E402

CASES = [
    {
        'name': 'requires_static_false',
        'class': 'requires-static',
        'mode': 'diag',
        'expect': 'L0181',
        'safe': '''requires(n > 0)
int32 f(int32 n) { return n; }
''',
        'bug': '''requires(false) // BUG
int32 f(int32 n) { return n; }
''',
    },
    {
        'name': 'requires_constant_expression',
        'class': 'requires-static',
        'mode': 'diag',
        'expect': 'L0181',
        'safe': '''requires(2 > 1)
int32 f(int32 n) { return n; }
''',
        'bug': '''requires(1 > 2) // BUG
int32 f(int32 n) { return n; }
''',
    },
    {
        'name': 'call_site_requires_constant',
        'class': 'requires-call-site',
        'mode': 'diag',
        'expect': 'L0181',
        'safe': '''requires(n > 0)
int32 f(int32 n) { return n; }
void g() { int32 x = f(2); }
''',
        'bug': '''requires(n > 0)
int32 f(int32 n) { return n; }
void g() { int32 x = f(0); } // BUG
''',
    },
    {
        'name': 'method_call_site_requires',
        'class': 'requires-call-site',
        'mode': 'diag',
        'expect': 'L0181',
        'safe': '''struct Box {
    int32 v;
    requires(x > 0)
    int32 plus(int32 x) const { return this.v + x; }
};
void g() { Box b; int32 y = b.plus(1); }
''',
        'bug': '''struct Box {
    int32 v;
    requires(x > 0)
    int32 plus(int32 x) const { return this.v + x; }
};
void g() { Box b; int32 y = b.plus(0); } // BUG
''',
    },
    {
        'name': 'ensures_static_result_mismatch',
        'class': 'ensures-static',
        'mode': 'diag',
        'expect': 'L0181',
        'safe': '''ensures(result == 1)
int32 f() { return 1; }
''',
        'bug': '''ensures(result == 1) // BUG
int32 f() { return 2; }
''',
    },
    {
        'name': 'ensures_runtime_post',
        'class': 'ensures-runtime',
        'mode': 'runtime',
        'expect': 'L0183',
        'safe': '''ensures(result <= n)
int32 f(int32 n) { return n; }
''',
        'safe_runtime': {'fn': 'f', 'args': {'n': 5}, 'result': 5},
        'bug': '''ensures(result <= n)
int32 f(int32 n) { return n + 1; }
''',
        'bug_runtime': {'fn': 'f', 'args': {'n': 5}, 'result': 6},
    },
    {
        'name': 'requires_runtime_violation',
        'class': 'requires-runtime',
        'mode': 'runtime',
        'expect': 'L0183',
        'safe': '''requires(n > 0)
int32 f(int32 n) { return n; }
''',
        'safe_runtime': {'fn': 'f', 'args': {'n': 1}, 'result': 1},
        'bug_runtime': {'fn': 'f', 'args': {'n': 0}, 'result': 0},
    },
    {
        'name': 'invariant_static_false',
        'class': 'invariant-static',
        'mode': 'diag',
        'expect': 'L0181',
        'safe': '''struct Account {
    invariant(balance >= 0)
    int64 balance;
};
''',
        'bug': '''struct Account {
    invariant(false) // BUG
    int64 balance;
};
''',
    },
    {
        'name': 'invariant_runtime_violation',
        'class': 'invariant-runtime',
        'mode': 'runtime',
        'expect': 'L0183',
        'safe': '''struct Account {
    invariant(balance >= 0)
    int64 balance;
};
''',
        'safe_runtime': {'invariant': 'Account', 'fields': {'balance': 5}},
        'bug_runtime': {'invariant': 'Account', 'fields': {'balance': -1}},
    },
    {
        'name': 'method_ensures_runtime',
        'class': 'ensures-runtime',
        'mode': 'runtime',
        'expect': 'L0183',
        'safe': '''struct Counter {
    invariant(count >= 0)
    int64 count;
    requires(delta > 0)
    ensures(result == delta)
    int64 add(int64 delta) { return this.count + delta; }
};
''',
        'safe_runtime': {
            'method': 'Counter::add', 'args': {'delta': 2},
            'this_fields': {'count': 1}, 'after_fields': {'count': 3},
            'result': 2,
        },
        'bug_runtime': {
            'method': 'Counter::add', 'args': {'delta': 2},
            'this_fields': {'count': 1}, 'after_fields': {'count': 3},
            'result': 9,
        },
    },
    {
        'name': 'liskov_pre_mismatch',
        'class': 'liskov',
        'mode': 'diag',
        'expect': 'L0182',
        'safe': '''struct Shape {
    requires(x > 0)
    ensures(result >= x)
    int32 area(int32 x) const { return x; }
};
struct Square : Shape {
    requires(x > 0)
    ensures(result >= x)
    int32 area(int32 x) const override { return x; }
};
''',
        'bug': '''struct Shape {
    requires(x > 0)
    ensures(result >= x)
    int32 area(int32 x) const { return x; }
};
struct Square : Shape {
    requires(x > 1)
    ensures(result >= x)
    int32 area(int32 x) const override { return x; } // BUG
};
''',
    },
    {
        'name': 'liskov_post_mismatch',
        'class': 'liskov',
        'mode': 'diag',
        'expect': 'L0182',
        'safe': '''struct Shape {
    requires(x > 0)
    ensures(result >= x)
    int32 area(int32 x) const { return x; }
};
struct Square : Shape {
    requires(x > 0)
    ensures(result >= x)
    int32 area(int32 x) const override { return x; }
};
''',
        'bug': '''struct Shape {
    requires(x > 0)
    ensures(result >= x)
    int32 area(int32 x) const { return x; }
};
struct Square : Shape {
    requires(x > 0)
    ensures(result >= 0)
    int32 area(int32 x) const override { return x; } // BUG
};
''',
    },
    {
        'name': 'liskov_dropped_contract',
        'class': 'liskov',
        'mode': 'diag',
        'expect': 'L0182',
        'safe': '''struct Shape {
    requires(x > 0)
    int32 area(int32 x) const { return x; }
};
struct Square : Shape {
    requires(x > 0)
    int32 area(int32 x) const override { return x; }
};
''',
        'bug': '''struct Shape {
    requires(x > 0)
    int32 area(int32 x) const { return x; }
};
struct Square : Shape {
    int32 area(int32 x) const override { return x; } // BUG
};
''',
    },
    {
        'name': 'invalid_fragment_call',
        'class': 'fragment',
        'mode': 'diag',
        'expect': 'L0180',
        'safe': '''requires(n > 0)
int32 f(int32 n) { return n; }
''',
        'bug': '''requires(n > check(n)) // BUG
int32 f(int32 n) { return n; }
''',
    },
    {
        'name': 'invalid_fragment_old',
        'class': 'fragment',
        'mode': 'diag',
        'expect': 'L0180',
        'safe': '''ensures(result > 0)
int32 f(int32 n) { return n; }
''',
        'bug': '''ensures(old(n) > 0) // BUG
int32 f(int32 n) { return n; }
''',
    },
    {
        'name': 'invalid_fragment_result_in_requires',
        'class': 'fragment',
        'mode': 'diag',
        'expect': 'L0180',
        'safe': '''requires(n > 0)
int32 f(int32 n) { return n; }
''',
        'bug': '''requires(result > 0) // BUG
int32 f(int32 n) { return n; }
''',
    },
    {
        'name': 'contract_does_not_mask_mutable_borrow',
        'class': 'borrow-boundary',
        'mode': 'diag',
        'expect': 'L0120',
        'safe': '''struct Box {
    int32 value;
    requires(value >= 0)
    void set(int32 v) { this.value = v; }
};
void f() {
    Box b;
    b.set(1);
}
''',
        'bug': '''struct Box {
    int32 value;
    requires(value >= 0)
    void set(int32 v) { this.value = v; }
};
void f() {
    Box b;
    const int32& r = b.value;
    b.set(1); // BUG
    int32 y = r;
}
''',
    },
    {
        'name': 'unverified_does_not_suppress_contract',
        'class': 'o3-boundary',
        'mode': 'diag',
        'expect': 'L0181',
        'safe': '''requires(n > 0)
int32 check_pos(int32 n) { return n; }
void f() {
    unverified {
        int32 x = check_pos(1);
    }
}
''',
        'bug': '''requires(n > 0)
int32 check_pos(int32 n) { return n; }
void f() {
    unverified {
        int32 x = check_pos(0); // BUG
    }
}
''',
    },
    {
        'name': 'unsafe_does_not_disable_contract',
        'class': 'o3-boundary',
        'mode': 'diag',
        'expect': 'L0181',
        'safe': '''requires(n > 0)
int32 check_pos(int32 n) { return n; }
void f() {
    unsafe {
        int32 x = check_pos(1);
    }
}
''',
        'bug': '''requires(n > 0)
int32 check_pos(int32 n) { return n; }
void f() {
    unsafe {
        int32 x = check_pos(0); // BUG
    }
}
''',
    },
]

UNCLASSIFIED = [
    'const-method calls inside predicates (e.g. requires(bounds.contains(i)))',
    'array/slice length and indexing predicates (requires(i < a.length))',
    'old-state expressions (old(this.balance) or pre/post state pairs)',
    'quantifiers and recursive/inductive predicates',
    'contract propagation through arbitrary nested calls or virtual dispatch',
    'Tier 1 verified branch: end-to-end proof without runtime trap',
]


def run_runtime(src, spec):
    plan = h.analyze_source(src)['contract_plan']
    rt = ContractRuntime(plan)
    if 'fn' in spec:
        return rt.call_function(spec['fn'], spec.get('args', {}),
                                result=spec.get('result'))
    if 'method' in spec:
        tname, mname = spec['method'].split('::', 1)
        return rt.call_method(tname, mname, spec.get('args', {}),
                              this_fields=spec.get('this_fields'),
                              after_fields=spec.get('after_fields'),
                              result=spec.get('result'))
    if 'invariant' in spec:
        return rt.check_invariant(spec['invariant'], spec.get('fields', {}))
    return []


def evaluate(case):
    notes = []
    safe_res = h.analyze_source(case['safe'])
    safe_diags = safe_res['diagnostics']
    safe_ok = not safe_diags
    if safe_diags:
        notes.append('safe program has diagnostics: '
                     + ', '.join(d['code'] for d in safe_diags))
    if case.get('safe_runtime'):
        safe_traps = run_runtime(case['safe'], case['safe_runtime'])
        if safe_traps:
            safe_ok = False
            notes.append('safe runtime trapped: '
                         + ', '.join(t['code'] for t in safe_traps))
    bug_src = case.get('bug', case['safe'])
    bug_res = h.analyze_source(bug_src)
    bug_ok = False
    evidence = 'none'
    if case['mode'] == 'runtime':
        if bug_res['diagnostics']:
            notes.append('runtime mutant has static diagnostic(s): '
                         + ', '.join(d['code'] for d in bug_res['diagnostics']))
        traps = run_runtime(bug_src, case['bug_runtime'])
        hit = [t for t in traps if t['code'] == case['expect']]
        if hit:
            bug_ok = True
            evidence = f"{hit[0]['code']} @ {hit[0]['line']}:{hit[0]['col']}"
        else:
            evidence = 'no trap'
    else:
        bug_lines = [i + 1 for i, line in enumerate(bug_src.splitlines())
                     if '// BUG' in line]
        want_line = bug_lines[0] if bug_lines else 0
        hit = [d for d in bug_res['diagnostics']
               if d['code'] == case['expect'] and d['line'] == want_line]
        if hit:
            bug_ok = True
            evidence = f"{hit[0]['code']} @ {hit[0]['line']}:{hit[0]['col']}"
        elif bug_res['diagnostics']:
            d = bug_res['diagnostics'][0]
            evidence = f"{d['code']} @ {d['line']}:{d['col']}"
        else:
            evidence = 'no diagnostic'
    return {
        'name': case['name'], 'class': case['class'], 'mode': case['mode'],
        'expect': case['expect'], 'safe_ok': safe_ok, 'bug_ok': bug_ok,
        'violation': bug_ok and safe_ok, 'evidence': evidence,
        'notes': notes,
    }


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    as_json = '--json' in argv
    results = [evaluate(c) for c in CASES]
    caught = sum(1 for r in results if r['violation'])
    total = len(results)
    d = caught / total if total else 0.0
    static_caught = sum(1 for r in results if r['violation'] and r['mode'] == 'diag')
    runtime_caught = sum(1 for r in results if r['violation'] and r['mode'] == 'runtime')
    if as_json:
        print(json.dumps({
            'caught': caught, 'classified': total, 'D': d,
            'static_caught': static_caught, 'runtime_caught': runtime_caught,
            'results': results, 'unclassified': UNCLASSIFIED,
        }, ensure_ascii=False, indent=2))
    else:
        print(f'{"case":38} {"class":16} {"mode":7} {"expect":7} {"evidence":20} verdict')
        for r in results:
            verdict = 'CAUGHT' if r['violation'] else 'MISS'
            print(f'{r["name"]:38} {r["class"]:16} {r["mode"]:7} '
                  f'{r["expect"]:7} {r["evidence"]:20} {verdict}')
            for note in r['notes']:
                print(f'{"":38} ! {note}')
        print(f'D_contract = {caught}/{total} = {d:.2f} '
              f'(static/borrow={static_caught}, runtime={runtime_caught})')
        print(f'unclassified (outside model, {len(UNCLASSIFIED)}):')
        for item in UNCLASSIFIED:
            print(f'  - {item}')
    return 0 if caught == total else 1


if __name__ == '__main__':
    sys.exit(main())
