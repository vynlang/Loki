#!/usr/bin/env python3
"""M2 tests: owned place, place move-state, drop flags/drop elaboration, O3.

Run:
    python research/test_m2.py
"""
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
FIXTURES = HERE.parent / 'fixtures' / 'lifecycle'
sys.path.insert(0, str(HERE))

import heimdall_l1 as h  # noqa: E402


def check(src):
    return h.check_source(src)


def codes(diags):
    return [d['code'] for d in diags]


def drop_flags(src):
    plan = h.analyze_source(src)['drop_plan']
    return [(d['place'], d['flag']) for d in plan]


class LifecycleFixtureTests(unittest.TestCase):
    def test_required_fixtures_present(self):
        names = {p.name for p in FIXTURES.glob('*.loki')}
        for name in ('double_move.loki', 'move_field_disjoint.loki',
                     'use_after_move.loki', 'drop_after_move.loki',
                     'drop_branch_if.loki'):
            self.assertIn(name, names)

    def test_double_move_rejected(self):
        src = (FIXTURES / 'double_move.loki').read_text(encoding='utf-8')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0101'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (10, 14))

    def test_move_field_then_use_other_field_ok(self):
        src = (FIXTURES / 'move_field_disjoint.loki').read_text(encoding='utf-8')
        self.assertEqual(check(src), [])

    def test_move_field_then_use_moved_field_rejected(self):
        src = (FIXTURES / 'move_field_then_use_moved.loki').read_text(encoding='utf-8')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0101'])
        self.assertIn('p.a', diags[0]['msg'])

    def test_drop_after_move_explicit_rejected(self):
        src = (FIXTURES / 'drop_after_move.loki').read_text(encoding='utf-8')
        self.assertEqual(codes(check(src)), ['L0101'])

    def test_drop_branch_if_ok(self):
        src = (FIXTURES / 'drop_branch_if.loki').read_text(encoding='utf-8')
        self.assertEqual(check(src), [])

    def test_o3_fixtures(self):
        for name in ('o3_unsafe_still_checks.loki',
                     'o3_unverified_move_still_checked.loki'):
            with self.subTest(name=name):
                src = (FIXTURES / name).read_text(encoding='utf-8')
                self.assertEqual(codes(check(src)), ['L0101'])


class MovePlaceTests(unittest.TestCase):
    STRUCT = 'struct Pair { int32 a; int32 b; };\n'

    def test_double_move_same_place(self):
        diags = check(self.STRUCT +
                      'void f() {\n'
                      '    Pair p = make();\n'
                      '    move(p.a);\n'
                      '    move(p.a);\n'
                      '}\n')
        self.assertEqual(codes(diags), ['L0101'])
        self.assertIn('already moved', diags[0]['msg'])

    def test_move_whole_then_use_field_rejected(self):
        diags = check(self.STRUCT +
                      'void f() {\n'
                      '    Pair p = make();\n'
                      '    move(p);\n'
                      '    int32 x = p.a;\n'
                      '}\n')
        self.assertEqual(codes(diags), ['L0101'])

    def test_copy_is_not_move(self):
        diags = check('struct Node { int32 v; };\n'
                      'void f() {\n'
                      '    Node n = make();\n'
                      '    Node m = n;\n'
                      '    use(n);\n'
                      '    use(m);\n'
                      '}\n')
        self.assertEqual(diags, [])

    def test_reinit_whole_place_allows_use(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    move(n);\n'
               '    n = make();\n'
               '    use(n);\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_move_branch_then_use_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f(bool c) {\n'
               '    Node n = make();\n'
               '    if (c) { move(n); }\n'
               '    use(n);\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0101'])
        self.assertIn('n', diags[0]['msg'])

    def test_move_in_both_branches_then_reinit_ok(self):
        src = ('struct Node { int32 v; };\n'
               'void f(bool c) {\n'
               '    Node n = make();\n'
               '    if (c) { move(n); } else { move(n); }\n'
               '    n = make();\n'
               '    use(n);\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_loop_move_is_conservative(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    while (c) { move(n); }\n'
               '    use(n);\n'
               '}\n')
        self.assertEqual(codes(check(src)), ['L0101'])

    def test_non_owned_reference_cannot_be_moved(self):
        diags = check('struct Node { int32 v; };\n'
                      'void f(Node& r) {\n'
                      '    move(r);\n'
                      '}\n')
        self.assertEqual(codes(diags), ['L0101'])
        self.assertIn('non-owned', diags[0]['msg'])

    def test_move_while_borrowed_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    move(n);\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertIn('borrowed', diags[0]['msg'])

    def test_move_disjoint_field_while_borrowed_ok(self):
        src = ('struct Pair { int32 a; int32 b; };\n'
               'void f() {\n'
               '    Pair p = make();\n'
               '    int32& r = p.b;\n'
               '    int32 m = move(p.a);\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_borrow_after_move_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    move(n);\n'
               '    int32& r = n.v;\n'
               '}\n')
        self.assertEqual(codes(check(src)), ['L0101'])


class DropTests(unittest.TestCase):
    def test_explicit_drop_then_use_rejected(self):
        diags = check('struct Node { int32 v; };\n'
                      'void f() {\n'
                      '    Node n = make();\n'
                      '    drop(n);\n'
                      '    use(n);\n'
                      '}\n')
        self.assertEqual(codes(diags), ['L0101'])

    def test_drop_then_reinit_ok(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    drop(n);\n'
               '    n = make();\n'
               '    use(n);\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_double_drop_rejected(self):
        diags = check('struct Node { int32 v; };\n'
                      'void f() {\n'
                      '    Node n = make();\n'
                      '    drop(n);\n'
                      '    drop(n);\n'
                      '}\n')
        self.assertEqual(codes(diags), ['L0101'])

    def test_drop_while_borrowed_rejected(self):
        diags = check('struct Node { int32 v; };\n'
                      'void f() {\n'
                      '    Node n = make();\n'
                      '    int32& r = n.v;\n'
                      '    drop(n);\n'
                      '}\n')
        self.assertEqual(codes(diags), ['L0120'])

    def test_drop_plan_always_explicit_maybe_none(self):
        always = ('struct Node { int32 v; };\n'
                  'void f() {\n'
                  '    Node n = make();\n'
                  '}\n')
        self.assertEqual(drop_flags(always), [('n', 'always')])

        explicit = ('struct Node { int32 v; };\n'
                    'void f() {\n'
                    '    Node n = make();\n'
                    '    drop(n);\n'
                    '}\n')
        self.assertEqual(drop_flags(explicit), [('n', 'explicit'), ('n', 'none')])

        maybe = ('struct Node { int32 v; };\n'
                 'void f(bool c) {\n'
                 '    Node n = make();\n'
                 '    if (c) { drop(n); }\n'
                 '}\n')
        self.assertEqual(drop_flags(maybe), [('n', 'explicit'), ('n', 'maybe')])

        moved = ('struct Node { int32 v; };\n'
                 'void f() {\n'
                 '    Node n = make();\n'
                 '    move(n);\n'
                 '}\n')
        self.assertEqual(drop_flags(moved), [('n', 'none')])

    def test_drop_plan_reverse_declaration_order(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node a = make();\n'
               '    Node b = make();\n'
               '}\n')
        self.assertEqual(drop_flags(src), [('b', 'always'), ('a', 'always')])

    def test_drop_plan_both_branches_moved_is_none(self):
        src = ('struct Node { int32 v; };\n'
               'void f(bool c) {\n'
               '    Node n = make();\n'
               '    if (c) { move(n); } else { move(n); }\n'
               '}\n')
        self.assertEqual(drop_flags(src), [('n', 'none')])

    def test_nested_scope_drop(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    {\n'
               '        Node n = make();\n'
               '    }\n'
               '}\n')
        self.assertEqual(drop_flags(src), [('n', 'always')])


class O3Tests(unittest.TestCase):
    BORROW = ('struct Rect { int32 w; int32 h; };\n'
              'void f(Rect& r) {\n'
              '    int32& a = r.w;\n'
              '    int32& b = r.w;\n'
              '}\n')

    def test_unsafe_keeps_borrow_check(self):
        src = ('struct Rect { int32 w; int32 h; };\n'
               'void f(Rect& r) {\n'
               '    unsafe {\n'
               '        int32& a = r.w;\n'
               '        int32& b = r.w;\n'
               '    }\n'
               '}\n')
        self.assertEqual(codes(check(src)), ['L0120'])

    def test_unverified_suppresses_borrow_only(self):
        src = ('struct Rect { int32 w; int32 h; };\n'
               'void f(Rect& r) {\n'
               '    unverified {\n'
               '        int32& a = r.w;\n'
               '        int32& b = r.w;\n'
               '    }\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_unverified_keeps_move_check(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    unverified {\n'
               '        move(n);\n'
               '        use(n);\n'
               '    }\n'
               '}\n')
        self.assertEqual(codes(check(src)), ['L0101'])

    def test_unverified_keeps_foreign_escape_check(self):
        src = ('void f() {\n'
               '    v8::Local<Value> v = get();\n'
               '    unverified {\n'
               '        store(v);\n'
               '    }\n'
               '}\n')
        self.assertEqual(codes(check(src)), ['L0150'])

    def test_unverified_outer_state_restored(self):
        src = ('struct Rect { int32 w; int32 h; };\n'
               'void f(Rect& r) {\n'
               '    int32& a = r.w;\n'
               '    unverified {\n'
               '        int32& b = r.w;\n'
               '    }\n'
               '    int32& c = r.w;\n'
               '}\n')
        self.assertEqual(codes(check(src)), ['L0120'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
