#!/usr/bin/env python3
"""M1b tests: place-based L0120 + method receiver reborrow (R2, R3, R6).

Run:
    python research/test_m1b.py
"""
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import heimdall_l1 as h  # noqa: E402


def check(src):
    return h.check_source(src)


def codes(diags):
    return [d['code'] for d in diags]


class LoanPlaceTests(unittest.TestCase):
    def test_alias_field_rejected(self):
        diags = check(
            'struct Rect { int32 w; int32 h; };\n'
            'void grow(Rect& r) {\n'
            '    int32& w = r.w;\n'
            '    int32& w2 = r.w;\n'
            '}\n')
        self.assertEqual(codes(diags), ['L0120'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (4, 5))
        self.assertIn('r.w', diags[0]['msg'])

    def test_field_disjoint_accepted(self):
        diags = check(
            'struct Rect { int32 w; int32 h; };\n'
            'void grow(Rect& r) {\n'
            '    int32& w = r.w;\n'
            '    int32& h = r.h;\n'
            '}\n')
        self.assertEqual(diags, [])

    def test_shared_borrow_cannot_become_mutable_subplace(self):
        diags = check(
            'struct Rect { int32 w; int32 h; };\n'
            'void bad(const Rect& r) {\n'
            '    int32& w = r.w;\n'
            '}\n')
        self.assertEqual(codes(diags), ['L0120'])

    def test_shared_borrow_allows_shared_subplace(self):
        diags = check(
            'struct Rect { int32 w; int32 h; };\n'
            'void ok(const Rect& r) {\n'
            '    const int32& w = r.w;\n'
            '}\n')
        self.assertEqual(diags, [])

    def test_broadening_loan_conflicts(self):
        diags = check(
            'struct Rect { int32 w; int32 h; };\n'
            'void bad(Rect& r) {\n'
            '    int32& w = r.w;\n'
            '    Rect& all = r;\n'
            '}\n')
        self.assertEqual(codes(diags), ['L0120'])

    def test_nested_field_places(self):
        src = (
            'struct Inner { int32 v; int32 w; };\n'
            'struct Outer { Inner in; };\n')
        alias = check(src +
                      'void bad(Outer& o) {\n'
                      '    int32& v = o.in.v;\n'
                      '    int32& u = o.in.v;\n'
                      '}\n')
        self.assertEqual(codes(alias), ['L0120'])
        disjoint = check(src +
                         'void ok(Outer& o) {\n'
                         '    int32& v = o.in.v;\n'
                         '    int32& w = o.in.w;\n'
                         '}\n')
        self.assertEqual(disjoint, [])


class ReceiverReborrowTests(unittest.TestCase):
    def test_this_field_loan_then_mutable_method_rejected(self):
        diags = check(
            'struct Holder {\n'
            '    int32 x;\n'
            '    void bump() { this.x = 0; }\n'
            '    void bad() {\n'
            '        int32& r = this.x;\n'
            '        this.bump();\n'
            '    }\n'
            '};\n')
        self.assertEqual(codes(diags), ['L0120'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (6, 14))
        self.assertIn("reborrow receiver 'this'", diags[0]['msg'])

    def test_mutable_method_on_const_receiver_rejected(self):
        diags = check(
            'struct Cell {\n'
            '    int32 v;\n'
            '    void bump() { this.v = 0; }\n'
            '};\n'
            'void bad(const Cell& c) {\n'
            '    c.bump();\n'
            '}\n')
        self.assertEqual(codes(diags), ['L0120'])
        self.assertIn("reborrow receiver 'c'", diags[0]['msg'])

    def test_const_method_on_receiver_with_shared_field_borrow_ok(self):
        diags = check(
            'struct Cell {\n'
            '    int32 v;\n'
            '    int32 get() const { return this.v; }\n'
            '};\n'
            'void ok(Cell& c) {\n'
            '    const int32& r = c.v;\n'
            '    c.get();\n'
            '}\n')
        self.assertEqual(diags, [])

    def test_mutable_method_on_receiver_with_shared_field_borrow_rejected(self):
        diags = check(
            'struct Cell {\n'
            '    int32 v;\n'
            '    void bump() { this.v = 0; }\n'
            '};\n'
            'void bad(Cell& c) {\n'
            '    const int32& r = c.v;\n'
            '    c.bump();\n'
            '}\n')
        self.assertEqual(codes(diags), ['L0120'])
        self.assertIn("reborrow receiver 'c'", diags[0]['msg'])

    def test_receiver_reborrow_is_temporary(self):
        diags = check(
            'struct Cell {\n'
            '    int32 v;\n'
            '    void bump() { this.v = 0; }\n'
            '};\n'
            'void ok(Cell& c) {\n'
            '    c.bump();\n'
            '    c.bump();\n'
            '}\n')
        self.assertEqual(diags, [])

    def test_local_value_receiver_conflict_with_field_loan(self):
        diags = check(
            'struct Cell {\n'
            '    int32 v;\n'
            '    void bump() { this.v = 0; }\n'
            '};\n'
            'void bad() {\n'
            '    Cell c = make();\n'
            '    int32& r = c.v;\n'
            '    c.bump();\n'
            '}\n')
        self.assertEqual(codes(diags), ['L0120'])
        self.assertIn("reborrow receiver 'c'", diags[0]['msg'])

    def test_method_reborrow_fixture_stays_ok(self):
        src = (HERE.parent / 'fixtures' / 'borrow' / 'method_reborrow.loki').read_text(encoding='utf-8')
        self.assertEqual(check(src), [])

    def test_callback_this_fixture_stays_ok(self):
        src = (HERE.parent / 'fixtures' / 'borrow' / 'callback_this.loki').read_text(encoding='utf-8')
        self.assertEqual(check(src), [])

    def test_receiver_two_phase_fixture_stays_ok(self):
        src = (HERE.parent / 'fixtures' / 'borrow' / 'receiver_two_phase.loki').read_text(encoding='utf-8')
        self.assertEqual(check(src), [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
