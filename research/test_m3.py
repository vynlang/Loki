#!/usr/bin/env python3
"""M3 tests: NLL-lite on CFG, loans/regions, invalidating actions, L0140.

Run:
    python research/test_m3.py
"""
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
FIXTURES = HERE.parent / 'fixtures' / 'nll'
sys.path.insert(0, str(HERE))

import heimdall_l1 as h  # noqa: E402


def check(src):
    return h.check_source(src)


def codes(diags):
    return [d['code'] for d in diags]


class CFGLivenessTests(unittest.TestCase):
    def test_def_kills_use_and_liveness_stops_after_last_use(self):
        cfg = h.CFG()
        exit_pid = cfg.new_node('exit')
        after_use = cfg.new_node('stmt', succ=[exit_pid])
        use = cfg.new_node('stmt', use={1}, succ=[after_use])
        decl = cfg.new_node('vardecl', def_={1}, succ=[use])
        cfg.entry = decl
        cfg.exit = exit_pid
        cfg.compute_liveness()
        self.assertIn(1, cfg.nodes[use]['live_in'])
        self.assertIn(1, cfg.nodes[decl]['live_out'])
        self.assertNotIn(1, cfg.nodes[after_use]['live_in'])
        self.assertNotIn(1, cfg.nodes[use]['live_out'])
        self.assertNotIn(1, cfg.nodes[decl]['live_in'])

    def test_back_edge_keeps_reference_live_across_iterations(self):
        cfg = h.CFG()
        exit_pid = cfg.new_node('exit')
        header = cfg.new_node('loop_header', use={1}, succ=[])
        body = cfg.new_node('body', succ=[header])
        cfg.nodes[header]['succ'] = [body, exit_pid]
        cfg.entry = header
        cfg.exit = exit_pid
        cfg.compute_liveness()
        self.assertIn(1, cfg.nodes[header]['live_in'])
        self.assertIn(1, cfg.nodes[body]['live_in'])
        self.assertNotIn(1, cfg.nodes[exit_pid]['live_in'])

    def test_forward_branch_join_merges_liveness(self):
        cfg = h.CFG()
        exit_pid = cfg.new_node('exit')
        use_then = cfg.new_node('stmt', use={1}, succ=[exit_pid])
        no_use = cfg.new_node('stmt', succ=[exit_pid])
        branch = cfg.new_node('if', succ=[use_then, no_use])
        cfg.entry = branch
        cfg.exit = exit_pid
        cfg.compute_liveness()
        self.assertIn(1, cfg.nodes[branch]['live_in'])
        self.assertNotIn(1, cfg.nodes[no_use]['live_in'])


class NLLValidTests(unittest.TestCase):
    def test_required_fixtures_present(self):
        names = {p.name for p in FIXTURES.glob('*.loki')}
        for name in ('nll_move_after_last_use.loki', 'nll_write_after_last_use.loki',
                     'nll_reborrow_after_last_use.loki', 'if_move_ref_live_after.loki',
                     'for_move_ref_live.loki', 'for_use_after_move.loki',
                     'l0140_local_dangling.loki', 'l0140_outlives_accept.loki'):
            self.assertIn(name, names)

    def test_three_or_more_valid_nll_fixtures_accepted(self):
        ok_nll = [p for p in FIXTURES.glob('nll_*.loki')]
        self.assertGreaterEqual(len(ok_nll), 3)
        for p in ok_nll:
            diags = check(p.read_text(encoding='utf-8'))
            self.assertEqual(diags, [], p.name)

    def test_move_after_last_use_accepted(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    int32 x = r;\n'
               '    move(n);\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_write_after_last_use_accepted(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    int32 x = r;\n'
               '    n = make();\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_drop_after_last_use_accepted(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    int32 x = r;\n'
               '    drop(n);\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_reborrow_after_last_use_accepted(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    int32 x = r;\n'
               '    int32& s = n.v;\n'
               '    s = 1;\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_inner_scope_releases_loan(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    { int32& r = n.v; int32 x = r; }\n'
               '    move(n);\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_if_branch_use_before_move_inside_branch_accepted(self):
        src = ('struct Node { int32 v; };\n'
               'void f(bool c) {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    if (c) { int32 x = r; move(n); }\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_if_else_uses_inside_then_move_after_join_accepted(self):
        src = ('struct Node { int32 v; };\n'
               'void f(bool c) {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    if (c) { int32 x = r; } else { int32 y = r; }\n'
               '    move(n);\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_loop_with_last_use_before_loop_accepted(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    int32 x = r;\n'
               '    for (int32 i = 0; i < 2; i = i + 1) { move(n); }\n'
               '}\n')
        self.assertEqual(check(src), [])


class BranchConflictTests(unittest.TestCase):
    def test_if_move_with_ref_used_after_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f(bool c) {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    if (c) { move(n); }\n'
               '    int32 x = r;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (5, 14))
        self.assertIn('place is borrowed', diags[0]['msg'])

    def test_if_join_use_after_move_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f(bool c) {\n'
               '    Node n = make();\n'
               '    if (c) { move(n); }\n'
               '    use(n);\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0101'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (5, 9))

    def test_for_back_edge_ref_live_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    for (int32 i = 0; i < 2; i = i + 1) {\n'
               '        int32 x = r;\n'
               '        move(n);\n'
               '    }\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (7, 9))

    def test_for_carried_use_after_move_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    for (int32 i = 0; i < 2; i = i + 1) {\n'
               '        int32 x = n.v;\n'
               '        move(n);\n'
               '    }\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0101'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (5, 21))
        self.assertIn('moved', diags[0]['msg'])

    def test_for_move_before_ref_use_after_loop_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    for (int32 i = 0; i < 2; i = i + 1) { move(n); }\n'
               '    int32 x = r;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (5, 43))


class InvalidatingActionTests(unittest.TestCase):
    def test_read_while_mutably_borrowed_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    int32 y = n.v;\n'
               '    int32 x = r;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (5, 17))
        self.assertIn('cannot read', diags[0]['msg'])

    def test_write_while_shared_borrowed_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    const int32& r = n.v;\n'
               '    n = make();\n'
               '    int32 x = r;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (5, 5))
        self.assertIn('cannot assign', diags[0]['msg'])

    def test_drop_while_borrowed_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    drop(n);\n'
               '    int32 x = r;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (5, 5))
        self.assertIn('cannot drop', diags[0]['msg'])

    def test_move_while_borrowed_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    move(n);\n'
               '    int32 x = r;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (5, 5))

    def test_conflicting_reborrow_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    int32& s = n.v;\n'
               '    int32 x = r + s;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (5, 5))

    def test_mut_reborrow_from_shared_rejected(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    const int32& r = n.v;\n'
               '    int32& s = n.v;\n'
               '    int32 x = r + s;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (5, 5))

    def test_disjoint_field_borrow_ok(self):
        src = ('struct Pair { int32 a; int32 b; };\n'
               'void f() {\n'
               '    Pair p = make();\n'
               '    int32& a = p.a;\n'
               '    int32& b = p.b;\n'
               '    a = a + 1;\n'
               '    b = b + 1;\n'
               '}\n')
        self.assertEqual(check(src), [])


class BAUDiagnosticTests(unittest.TestCase):
    def test_borrow_conflict_has_b_a_u_note(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    move(n);\n'
               '    int32 x = r;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        note = diags[0]['note']
        self.assertIn('B borrow at 4:5', note)
        self.assertIn('A action at 5:5', note)
        self.assertIn('U last use at 6:15', note)

    def test_borrow_borrow_conflict_note_has_previous_origin(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    int32& s = n.v;\n'
               '    int32 x = r + s;\n'
               '}\n')
        diags = check(src)
        note = diags[0]['note']
        self.assertIn("B previous borrow of 'n.v' at 4:5", note)
        self.assertIn('A action at 5:5', note)
        self.assertIn('U last use at 6:15', note)

    def test_unused_reference_note_marks_scope_end(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    move(n);\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertIn('U last use at scope end', diags[0]['note'])


class LifetimeTests(unittest.TestCase):
    def test_returning_local_reference_dangling(self):
        src = ('int32& bad() {\n'
               '    int32 x = 1;\n'
               '    return x;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0140'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (3, 5))
        self.assertIn('dangling', diags[0]['msg'])

    def test_returning_alias_of_local_reference_dangling(self):
        src = ('int32& bad() {\n'
               '    int32 x = 1;\n'
               '    int32& r = x;\n'
               '    return r;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0140'])
        self.assertIn("'x'", diags[0]['msg'])

    def test_param_lifetime_match_accepted(self):
        src = ('lifetime<$a>\n'
               'const int32& $a get(const int32& $a x) { return x; }\n')
        self.assertEqual(check(src), [])

    def test_param_lifetime_mismatch_rejected(self):
        src = ('lifetime<$a, $b>\n'
               'const int32& $b get(const int32& $a x) { return x; }\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0140'])
        self.assertIn("'$a'", diags[0]['msg'])
        self.assertIn("'$b'", diags[0]['msg'])

    def test_param_without_lifetime_unknown(self):
        src = ('lifetime<$a>\n'
               'const int32& $a get(const int32& x) { return x; }\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0140'])
        self.assertIn('unknown lifetime', diags[0]['msg'])

    def test_param_without_clause_ambiguous(self):
        src = 'int32& get(int32& x) { return x; }\n'
        diags = check(src)
        self.assertEqual(codes(diags), ['L0140'])
        self.assertIn('ambiguous lifetime', diags[0]['msg'])

    def test_where_outlives_edge_accepted(self):
        src = ('lifetime<$a, $b where $a: $b>\n'
               'const int32& $b get(const int32& $a x, const int32& $b y) { return x; }\n')
        self.assertEqual(check(src), [])

    def test_where_outlives_transitive_accepted(self):
        src = ('lifetime<$a, $b, $c where $a: $b, $b: $c>\n'
               'const int32& $c get(const int32& $a x, const int32& $b y, '
               'const int32& $c z) { return x; }\n')
        self.assertEqual(check(src), [])

    def test_where_outlives_missing_rejected(self):
        src = ('lifetime<$a, $b>\n'
               'const int32& $b get(const int32& $a x, const int32& $b y) { return x; }\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0140'])
        self.assertIn("'$b'", diags[0]['msg'])

    def test_this_return_elided_accepted(self):
        src = 'struct Box { int32 v; int32& get() { return this.v; } };\n'
        self.assertEqual(check(src), [])

    def test_this_return_with_explicit_lifetime_rejected(self):
        src = ('struct Box { int32 v; lifetime<$a> const int32& $a get() '
               '{ return this.v; } };\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0140'])
        self.assertIn("'this'", diags[0]['msg'])


class O3InteractionTests(unittest.TestCase):
    def test_unverified_suppresses_borrow_conflict(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    unverified { move(n); }\n'
               '    int32 x = r;\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_unsafe_still_checks_borrow_conflict(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    int32& r = n.v;\n'
               '    unsafe { move(n); }\n'
               '    int32 x = r;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])

    def test_unverified_does_not_suppress_lifetime_error(self):
        src = ('int32& bad() {\n'
               '    int32 x = 1;\n'
               '    unverified { return x; }\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0140'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
