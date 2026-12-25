#!/usr/bin/env python3
"""Measure borrow D: classified borrow/lifetime bugs caught by Heimdall M3.

Each case is a safe program plus a bug mutant.  The mutant line is marked
`// BUG`; it is caught when a diagnostic with the expected code (L0120 borrow
conflict, L0101 move-state, L0140 lifetime) is reported on that line.  The
safe program must be clean.  Bugs outside the model are listed separately as
unclassified, not hidden in D.

Run:
    python research/measure_borrow.py
    python research/measure_borrow.py --json
"""
import json
import sys

HERE = __import__('pathlib').Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import heimdall_l1 as h  # noqa: E402

CASES = [
    {
        'name': 'move_while_borrowed',
        'class': 'borrow-conflict',
        'code': 'L0120',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& r = n.v;
    int32 x = r;
    move(n);
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& r = n.v;
    move(n); // BUG
    int32 x = r;
}
''',
    },
    {
        'name': 'invalidating_read_mut_borrow',
        'class': 'borrow-conflict',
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
    int32 y = n.v; // BUG
    int32 x = r;
}
''',
    },
    {
        'name': 'invalidating_write_shared_borrow',
        'class': 'borrow-conflict',
        'code': 'L0120',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    const int32& r = n.v;
    int32 x = r;
    n = make();
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    const int32& r = n.v;
    n = make(); // BUG
    int32 x = r;
}
''',
    },
    {
        'name': 'invalidating_drop_ref_live',
        'class': 'borrow-conflict',
        'code': 'L0120',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& r = n.v;
    int32 x = r;
    drop(n);
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& r = n.v;
    drop(n); // BUG
    int32 x = r;
}
''',
    },
    {
        'name': 'double_mut_borrow_live',
        'class': 'borrow-conflict',
        'code': 'L0120',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& r = n.v;
    int32 x = r;
    int32& s = n.v;
    s = 1;
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& r = n.v;
    int32& s = n.v; // BUG
    int32 x = r + s;
}
''',
    },
    {
        'name': 'mut_reborrow_from_shared',
        'class': 'borrow-conflict',
        'code': 'L0120',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& s = n.v;
    s = 1;
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    const int32& r = n.v;
    int32& s = n.v; // BUG
    int32 x = r + s;
}
''',
    },
    {
        'name': 'if_move_ref_live_after',
        'class': 'borrow-conflict',
        'code': 'L0120',
        'safe': '''struct Node { int32 v; };
void f(bool c) {
    Node n = make();
    int32& r = n.v;
    int32 x = r;
    if (c) { move(n); }
}
''',
        'bug': '''struct Node { int32 v; };
void f(bool c) {
    Node n = make();
    int32& r = n.v;
    if (c) { move(n); } // BUG
    int32 x = r;
}
''',
    },
    {
        'name': 'for_move_ref_live',
        'class': 'borrow-conflict',
        'code': 'L0120',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& r = n.v;
    int32 x = r;
    for (int32 i = 0; i < 2; i = i + 1) {
        move(n);
    }
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    int32& r = n.v;
    for (int32 i = 0; i < 2; i = i + 1) {
        int32 x = r;
        move(n); // BUG
    }
}
''',
    },
    {
        'name': 'if_join_use_after_move',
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
        'name': 'for_use_after_move',
        'class': 'use-after-move',
        'code': 'L0101',
        'safe': '''struct Node { int32 v; };
void f() {
    Node n = make();
    for (int32 i = 0; i < 2; i = i + 1) {
        int32 x = n.v;
    }
}
''',
        'bug': '''struct Node { int32 v; };
void f() {
    Node n = make();
    for (int32 i = 0; i < 2; i = i + 1) {
        int32 x = n.v; // BUG
        move(n);
    }
}
''',
    },
    {
        'name': 'return_local_ref',
        'class': 'dangling-return',
        'code': 'L0140',
        'safe': '''lifetime<$a>
const int32& $a get(const int32& $a x) { return x; }
''',
        'bug': '''int32& bad() {
    int32 x = 1;
    return x; // BUG
}
''',
    },
    {
        'name': 'return_alias_local_ref',
        'class': 'dangling-return',
        'code': 'L0140',
        'safe': '''lifetime<$a>
const int32& $a get(const int32& $a x) { return x; }
''',
        'bug': '''int32& bad() {
    int32 x = 1;
    int32& r = x;
    return r; // BUG
}
''',
    },
    {
        'name': 'return_param_mismatch',
        'class': 'lifetime-mismatch',
        'code': 'L0140',
        'safe': '''lifetime<$a, $b where $a: $b>
const int32& $b get(const int32& $a x, const int32& $b y) { return x; }
''',
        'bug': '''lifetime<$a, $b>
const int32& $b get(const int32& $a x, const int32& $b y) { return x; } // BUG
''',
    },
    {
        'name': 'return_param_unknown',
        'class': 'lifetime-mismatch',
        'code': 'L0140',
        'safe': '''lifetime<$a>
const int32& $a get(const int32& $a x) { return x; }
''',
        'bug': '''lifetime<$a>
const int32& $a get(const int32& x) { return x; } // BUG
''',
    },
    {
        'name': 'return_param_ambiguous',
        'class': 'lifetime-mismatch',
        'code': 'L0140',
        'safe': '''lifetime<$a>
const int32& $a get(const int32& $a x) { return x; }
''',
        'bug': '''int32& get(int32& x) { return x; } // BUG
''',
    },
    {
        'name': 'return_this_explicit_lifetime',
        'class': 'lifetime-mismatch',
        'code': 'L0140',
        'safe': '''struct Box { int32 v; int32& get() { return this.v; } };
''',
        'bug': '''struct Box { int32 v; lifetime<$a> const int32& $a get() { return this.v; } }; // BUG
''',
    },
]

UNCLASSIFIED = [
    ('raw_pointer_use_after_free', 'box C raw pointers are outside safe model'),
    ('copy_ctor_alias', 'L0170 copy-constructor alias not implemented yet'),
    ('interior_mutability', 'R7 mutable field is unverified by design'),
    ('ownership_cycle', 'R9 ownership cycle is unverified by design'),
    ('variance_nested_ref', 'variance / nested-reference region solver not modeled (M3 limit)'),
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
        line = marker_line(case['bug'])
        diags = h.check_source(case['bug'])
        hit = [d for d in diags if d['code'] == case['code'] and d['line'] == line]
        rows.append({
            'name': case['name'],
            'class': case['class'],
            'expect_code': case['code'],
            'bug_line': line,
            'safe_clean': not safe_diags,
            'safe_diags': safe_diags,
            'diags': [(d['code'], d['line'], d['col']) for d in diags],
            'caught': bool(hit),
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
    print(f'{"case":32} {"class":20} {"want":6} {"safe":5} caught')
    for r in result['rows']:
        print(f'{r["name"]:32} {r["class"]:20} {r["expect_code"]:6} '
              f'{"yes" if r["safe_clean"] else "NO":5} '
              f'{"yes" if r["caught"] else "no"}')
    print(f'D = {result["caught"]}/{result["total_classified"]} = '
          f'{result["D"]:.2f} (classified borrow/lifetime bugs; target 1.00)')
    print(f'unclassified: {len(result["unclassified"])} (documented separately)')
    return 0 if result['D'] == 1.0 else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
