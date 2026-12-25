#!/usr/bin/env python3
"""Measure D: fraction of injected lifecycle bugs caught by Heimdall M2.

Each case is a safe program plus a bug mutant.  The mutant line is marked
`// BUG`; it is caught when a diagnostic with the expected code is reported on
that line.  The safe program must be clean.  Cases that are outside the M2
model (dangling references, raw pointers, copy constructors, unverified
interior mutability) are listed separately as not classified, not hidden in D.

Run:
    python research/measure_d.py
    python research/measure_d.py --json
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import heimdall_l1 as h  # noqa: E402


CASES = [
    {
        'name': 'double_move',
        'class': 'double-move',
        'code': 'L0101',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    Node m = move(n);
    use(m);
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    Node m = move(n);
    Node k = move(n); // BUG
}
''',
    },
    {
        'name': 'use_after_move',
        'class': 'use-after-move',
        'code': 'L0101',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32 r = n.v;
    move(n);
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    move(n);
    int32 r = n.v; // BUG
}
''',
    },
    {
        'name': 'move_field_then_use_moved_field',
        'class': 'wrong-field-after-move',
        'code': 'L0101',
        'safe': '''struct Pair { int32 a; int32 b; };
void f() {
    Pair p = make();
    int32 m = move(p.a);
    int32 x = p.b;
}
''',
        'bug': '''struct Pair { int32 a; int32 b; };
void f() {
    Pair p = make();
    int32 m = move(p.a);
    int32 x = p.a; // BUG
}
''',
    },
    {
        'name': 'use_whole_after_partial_move',
        'class': 'wrong-field-after-move',
        'code': 'L0101',
        'safe': '''struct Pair { int32 a; int32 b; };
void f() {
    Pair p = make();
    int32 m = move(p.a);
    int32 y = p.b;
}
''',
        'bug': '''struct Pair { int32 a; int32 b; };
void f() {
    Pair p = make();
    int32 m = move(p.a);
    Pair q = p; // BUG
}
''',
    },
    {
        'name': 'drop_after_move',
        'class': 'drop-error',
        'code': 'L0101',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    move(n);
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    move(n);
    drop(n); // BUG
}
''',
    },
    {
        'name': 'double_drop',
        'class': 'drop-error',
        'code': 'L0101',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    drop(n);
    n = make();
    drop(n);
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    drop(n);
    drop(n); // BUG
}
''',
    },
    {
        'name': 'use_after_drop',
        'class': 'drop-error',
        'code': 'L0101',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    drop(n);
    n = make();
    use(n);
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    drop(n);
    use(n); // BUG
}
''',
    },
    {
        'name': 'branch_maybe_move_then_use',
        'class': 'use-after-move',
        'code': 'L0101',
        'safe': '''struct Node { int32 v; };
void f(bool c) {
    Node n = make();
    if (c) { move(n); } else { move(n); }
    n = make();
    use(n);
}
''',
        'bug': '''struct Node { int32 v; };
void f(bool c) {
    Node n = make();
    if (c) { move(n); }
    use(n); // BUG
}
''',
    },
    {
        'name': 'loop_move_then_use',
        'class': 'use-after-move',
        'code': 'L0101',
        'safe': '''struct Node { int32 v; };
void f(bool c) {
    Node n = make();
    while (c) { use(n); }
}
''',
        'bug': '''struct Node { int32 v; };
void f(bool c) {
    Node n = make();
    while (c) { move(n); }
    use(n); // BUG
}
''',
    },
    {
        'name': 'move_while_borrowed',
        'class': 'dangling',
        'code': 'L0120',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& r = n.v;
    int32 x = r;
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& r = n.v;
    move(n); // BUG
}
''',
    },
    {
        'name': 'borrow_after_move',
        'class': 'dangling',
        'code': 'L0101',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& r = n.v;
    use(r);
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    move(n);
    int32& r = n.v; // BUG
}
''',
    },
    {
        'name': 'drop_while_borrowed',
        'class': 'dangling',
        'code': 'L0120',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& r = n.v;
    use(r);
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& r = n.v;
    drop(n); // BUG
}
''',
    },
    {
        'name': 'drop_branch_then_use',
        'class': 'drop-error',
        'code': 'L0101',
        'safe': '''struct Node { int32 v; };
void f(bool c) {
    Node n = make();
    if (c) { drop(n); } else { drop(n); }
    n = make();
    use(n);
}
''',
        'bug': '''struct Node { int32 v; };
void f(bool c) {
    Node n = make();
    if (c) { drop(n); }
    use(n); // BUG
}
''',
    },
    {
        'name': 'double_move_field',
        'class': 'double-move',
        'code': 'L0101',
        'safe': '''struct Pair { int32 a; int32 b; };
void f() {
    Pair p = make();
    int32 x = move(p.a);
    int32 y = move(p.b);
}
''',
        'bug': '''struct Pair { int32 a; int32 b; };
void f() {
    Pair p = make();
    move(p.a);
    move(p.a); // BUG
}
''',
    },
]

UNCLASSIFIED = [
    ('dangling_return_ref', 'return reference to local: L0140 not implemented yet (M3/borrow)'),
    ('raw_pointer_use_after_free', 'box C raw pointers are outside safe model'),
    ('copy_ctor_alias', 'L0170 copy-constructor alias not implemented yet'),
    ('interior_mutability', 'R7 mutable field is unverified by design'),
    ('ownership_cycle', 'R9 ownership cycle is unverified by design'),
]


def marker_line(src):
    for i, line in enumerate(src.splitlines(), 1):
        if '// BUG' in line:
            return i
    return None


def evaluate():
    rows = []
    for case in CASES:
        safe_diags = [d['code'] for d in h.check_source(case['safe'])]
        bug_src = case['bug']
        line = marker_line(bug_src)
        diags = h.check_source(bug_src)
        hit = [d for d in diags if d['code'] == case['code'] and d['line'] == line]
        caught = bool(hit)
        rows.append({
            'name': case['name'],
            'class': case['class'],
            'expect_code': case['code'],
            'bug_line': line,
            'safe_clean': not safe_diags,
            'safe_diags': safe_diags,
            'diags': [(d['code'], d['line'], d['col']) for d in diags],
            'caught': caught,
        })
    total = len(rows)
    caught = sum(1 for r in rows if r['caught'] and r['safe_clean'])
    return {
        'total_classified': total,
        'caught': caught,
        'D': caught / total if total else 0.0,
        'rows': rows,
        'unclassified': [{'name': n, 'reason': r} for n, r in UNCLASSIFIED],
    }


def main(argv):
    result = evaluate()
    if '--json' in argv:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    print(f'{"case":32} {"class":24} {"want":6} {"safe":5} caught')
    for r in result['rows']:
        print(f'{r["name"]:32} {r["class"]:24} {r["expect_code"]:6} '
              f'{"yes" if r["safe_clean"] else "NO":5} '
              f'{"yes" if r["caught"] else "no"}')
    print(f'D = {result["caught"]}/{result["total_classified"]} = '
          f'{result["D"]:.2f} (classified lifecycle bugs; target 1.00)')
    print(f'unclassified: {len(result["unclassified"])} (documented separately)')
    return 0 if result['D'] == 1.0 else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
