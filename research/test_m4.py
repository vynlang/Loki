#!/usr/bin/env python3
"""M4 tests: contracts Tier 0 (requires/ensures, invariant, Liskov, runtime trap).

Run:
    python research/test_m4.py
"""
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
FIXTURES = HERE.parent / 'fixtures' / 'contracts'
sys.path.insert(0, str(HERE))

import heimdall_l1 as h  # noqa: E402
from contract_runtime import (  # noqa: E402
    ContractRuntime, simulate_function, simulate_invariant, simulate_method,
)


def check(src):
    return h.check_source(src)


def codes(diags):
    return [d['code'] for d in diags]


def plan_of(src):
    return h.analyze_source(src)['contract_plan']


class ContractFixtureTests(unittest.TestCase):
    def test_required_fixtures_present(self):
        names = {p.name for p in FIXTURES.glob('*.loki')}
        for name in (
            'requires_static_false.loki', 'requires_runtime_ok.loki',
            'call_requires_violation.loki', 'ensures_static_proven.loki',
            'ensures_static_false.loki', 'ensures_runtime_post.loki',
            'invariant_static_false.loki', 'invariant_valid.loki',
            'liskov_override_ok.loki', 'liskov_override_mismatch.loki',
            'contract_borrow_boundary_ok.loki',
            'contract_borrow_mut_boundary.loki',
            'o3_unsafe_contract_still_checked.loki',
            'o3_unverified_contract_still_checked.loki',
        ):
            self.assertIn(name, names)

    def test_positive_fixtures_clean(self):
        for name in ('requires_runtime_ok.loki', 'ensures_static_proven.loki',
                     'ensures_runtime_post.loki', 'ensures_alias_result_ok.loki',
                     'invariant_valid.loki', 'liskov_override_ok.loki',
                     'contract_borrow_boundary_ok.loki',
                     'runtime_invariant_method.loki'):
            with self.subTest(name=name):
                src = (FIXTURES / name).read_text(encoding='utf-8')
                self.assertEqual(check(src), [])

    def test_static_violation_fixtures(self):
        expected = {
            'requires_static_false.loki': ('L0181', 5, 1),
            'call_requires_violation.loki': ('L0181', 10, 15),
            'ensures_static_false.loki': ('L0181', 5, 1),
            'invariant_static_false.loki': ('L0181', 6, 5),
        }
        for name, (code, line, col) in expected.items():
            with self.subTest(name=name):
                src = (FIXTURES / name).read_text(encoding='utf-8')
                diags = check(src)
                self.assertEqual(codes(diags), [code])
                self.assertEqual((diags[0]['line'], diags[0]['col']), (line, col))

    def test_fragment_and_liskov_fixtures(self):
        expected = {
            'requires_invalid_call.loki': ('L0180', 5, 1),
            'ensures_invalid_old.loki': ('L0180', 5, 1),
            'requires_invalid_index.loki': ('L0180', 5, 1),
            'requires_result_invalid.loki': ('L0180', 5, 1),
            'requires_non_scalar.loki': ('L0180', 6, 1),
            'invariant_invalid_call.loki': ('L0180', 6, 5),
            'liskov_override_mismatch.loki': ('L0182', 13, 11),
        }
        for name, (code, line, col) in expected.items():
            with self.subTest(name=name):
                src = (FIXTURES / name).read_text(encoding='utf-8')
                diags = check(src)
                self.assertEqual(codes(diags), [code])
                self.assertEqual((diags[0]['line'], diags[0]['col']), (line, col))

    def test_o3_contracts_not_suppressed(self):
        for name in ('o3_unsafe_contract_still_checked.loki',
                     'o3_unverified_contract_still_checked.loki'):
            with self.subTest(name=name):
                src = (FIXTURES / name).read_text(encoding='utf-8')
                self.assertEqual(codes(check(src)), ['L0181'])

    def test_contract_cannot_suppress_borrow_error(self):
        src = (FIXTURES / 'contract_borrow_mut_boundary.loki').read_text(encoding='utf-8')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (13, 7))


class ContractParserTests(unittest.TestCase):
    def test_requires_ensures_and_alias(self):
        src = ('requires(n > 0)\n'
               'ensures(result == n)\n'
               'int32 id(int32 n) { return n; }\n')
        plan = plan_of(src)
        entries = plan['functions']['id']
        self.assertEqual([e['kind'] for e in entries], ['requires', 'ensures'])
        self.assertEqual([e['status'] for e in entries], ['runtime', 'runtime'])

    def test_pre_post_alias_with_named_result(self):
        src = ('pre(n > 0)\n'
               'post(r: r == 1)\n'
               'int32 one(int32 n) { return 1; }\n')
        self.assertEqual(check(src), [])
        entries = plan_of(src)['functions']['one']
        self.assertEqual(entries[1]['result_name'], 'r')
        self.assertEqual(entries[1]['status'], 'static')

    def test_method_and_invariant_plan(self):
        src = ('struct A {\n'
               '    invariant(v >= 0)\n'
               '    int32 v;\n'
               '    requires(x > 0)\n'
               '    ensures(result > 0)\n'
               '    int32 f(int32 x) const { return x; }\n'
               '};\n')
        plan = plan_of(src)
        self.assertIn('A', plan['invariants'])
        self.assertEqual(plan['invariants']['A'][0]['status'], 'runtime')
        self.assertEqual(set(plan['methods']['A']), {'f'})
        kinds = [e['kind'] for e in plan['methods']['A']['f']]
        self.assertEqual(kinds, ['requires', 'ensures'])


class PredicateFragmentTests(unittest.TestCase):
    def test_calls_rejected(self):
        for expr in ('check(n)', 'old(n)', 'alloc()', 'std::max(n, 0)',
                     'this.get()'):
            with self.subTest(expr=expr):
                src = (f'struct A {{ int32 v; int32 get() const {{ return v; }} '
                       f'requires({expr}) int32 f(int32 n) const {{ return n; }} }};')
                diags = check(src)
                self.assertEqual(codes(diags), ['L0180'])

    def test_index_and_string_rejected(self):
        for src in (
            'requires(a[0] > 0)\nint32 f(int32& a) { return a; }\n',
            'requires("x" == "x")\nint32 f() { return 1; }\n',
            'requires(*p > 0)\nint32 f(int32* p) { return 1; }\n',
        ):
            with self.subTest(src=src):
                self.assertEqual(codes(check(src)), ['L0180'])

    def test_unknown_and_result_context(self):
        self.assertEqual(codes(check('requires(x > 0)\nint32 f(int32 n) { return n; }\n')),
                         ['L0180'])
        self.assertEqual(codes(check('requires(result > 0)\nint32 f(int32 n) { return n; }\n')),
                         ['L0180'])
        self.assertEqual(codes(check('struct A { requires(this > 0) int32 f() { return 1; } };\n')),
                         ['L0180'])

    def test_non_scalar_param_or_field_rejected(self):
        src = ('struct Box { int32 v; };\n'
               'requires(b.v > 0)\n'
               'int32 f(Box b) { return b.v; }\n')
        self.assertEqual(codes(check(src)), ['L0180'])
        src2 = ('struct Box { int32 v; };\n'
                'struct A { Box b; invariant(b > 0) };\n')
        self.assertEqual(codes(check(src2)), ['L0180'])

    def test_valid_pure_fragment_accepted(self):
        src = ('struct A {\n'
               '    invariant(v >= 0 && v <= 100)\n'
               '    int32 v;\n'
               '    requires(v + 1 > 0 && !(v < 0))\n'
               '    ensures(result == v || result >= 0)\n'
               '    int32 f() const { return this.v; }\n'
               '};\n')
        self.assertEqual(check(src), [])


class StaticProofTests(unittest.TestCase):
    def test_constant_requires(self):
        ok = 'requires(1 + 1 == 2)\nint32 f(int32 n) { return n; }\n'
        self.assertEqual(check(ok), [])
        self.assertEqual(plan_of(ok)['functions']['f'][0]['status'], 'static')
        bad = 'requires(2 < 1)\nint32 f(int32 n) { return n; }\n'
        diags = check(bad)
        self.assertEqual(codes(diags), ['L0181'])

    def test_constant_ensures_and_simple_return_proof(self):
        ok = 'ensures(result == 3)\nint32 f() { return 1 + 2; }\n'
        self.assertEqual(check(ok), [])
        self.assertEqual(plan_of(ok)['functions']['f'][0]['status'], 'static')
        bad = 'ensures(result == 3)\nint32 f() { return 4; }\n'
        diags = check(bad)
        self.assertEqual(codes(diags), ['L0181'])
        self.assertIn('returns 4', diags[0]['note'])

    def test_runtime_ensures_not_static(self):
        src = ('ensures(result <= n)\n'
               'int32 identity(int32 n) { return n; }\n')
        self.assertEqual(check(src), [])
        self.assertEqual(plan_of(src)['functions']['identity'][0]['status'], 'runtime')

    def test_call_site_constant_requires(self):
        base = ('requires(n > 0)\n'
                'int32 safe_div(int32 a, int32 n) { return a / n; }\n')
        bad = base + 'void f() { int32 z = safe_div(10, 0); }\n'
        diags = check(bad)
        self.assertEqual(codes(diags), ['L0181'])
        self.assertIn("call to 'safe_div'", diags[0]['msg'])
        good = base + 'void f() { int32 z = safe_div(10, 2); }\n'
        self.assertEqual(check(good), [])
        runtime_arg = base + 'void f(int32 d) { int32 z = safe_div(10, d); }\n'
        self.assertEqual(check(runtime_arg), [])

    def test_method_call_site_constant_requires(self):
        src = ('struct Box {\n'
               '    int32 v;\n'
               '    requires(x > 0)\n'
               '    int32 plus(int32 x) const { return this.v + x; }\n'
               '};\n'
               'void f() {\n'
               '    Box b;\n'
               '    int32 y = b.plus(0);\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0181'])
        self.assertIn('Box::plus', diags[0]['msg'])

    def test_invariant_constant_and_runtime(self):
        ok = 'struct A { invariant(2 > 1) int32 v; };\n'
        self.assertEqual(check(ok), [])
        self.assertEqual(plan_of(ok)['invariants']['A'][0]['status'], 'static')
        bad = 'struct A { invariant(1 > 2) int32 v; };\n'
        self.assertEqual(codes(check(bad)), ['L0181'])
        runtime = 'struct A { invariant(v >= 0) int32 v; };\n'
        self.assertEqual(check(runtime), [])
        self.assertEqual(plan_of(runtime)['invariants']['A'][0]['status'], 'runtime')


class LiskovTests(unittest.TestCase):
    BASE = ('struct Shape {\n'
            '    requires(x > 0)\n'
            '    ensures(result >= x)\n'
            '    int32 area(int32 x) const { return x; }\n'
            '};\n')

    def test_identical_contracts_pass(self):
        src = self.BASE + (
            'struct Square : Shape {\n'
            '    requires(x > 0)\n'
            '    ensures(result >= x)\n'
            '    int32 area(int32 x) const override { return x; }\n'
            '};\n')
        self.assertEqual(check(src), [])

    def test_stronger_pre_rejected(self):
        src = self.BASE + (
            'struct Square : Shape {\n'
            '    requires(x > 1)\n'
            '    ensures(result >= x)\n'
            '    int32 area(int32 x) const override { return x; }\n'
            '};\n')
        self.assertEqual(codes(check(src)), ['L0182'])

    def test_weaker_post_rejected(self):
        src = self.BASE + (
            'struct Square : Shape {\n'
            '    requires(x > 0)\n'
            '    ensures(result >= 0)\n'
            '    int32 area(int32 x) const override { return x; }\n'
            '};\n')
        self.assertEqual(codes(check(src)), ['L0182'])

    def test_dropped_or_added_contract_rejected(self):
        src_drop = self.BASE + (
            'struct Square : Shape {\n'
            '    int32 area(int32 x) const override { return x; }\n'
            '};\n')
        self.assertEqual(codes(check(src_drop)), ['L0182'])
        src_no_base = ('struct Shape { int32 area(int32 x) const { return x; } };\n'
                       'struct Square : Shape {\n'
                       '    requires(x > 0)\n'
                       '    int32 area(int32 x) const override { return x; }\n'
                       '};\n')
        self.assertEqual(codes(check(src_no_base)), ['L0182'])

    def test_contract_order_is_part_of_identity(self):
        src = ('struct Shape {\n'
               '    requires(a > 0)\n'
               '    requires(b > 0)\n'
               '    int32 f(int32 a, int32 b) const { return a; }\n'
               '};\n'
               'struct Square : Shape {\n'
               '    requires(b > 0)\n'
               '    requires(a > 0)\n'
               '    int32 f(int32 a, int32 b) const override { return a; }\n'
               '};\n')
        self.assertEqual(codes(check(src)), ['L0182'])


class RuntimeTrapTests(unittest.TestCase):
    DIV = ('requires(n > 0)\n'
           'int32 safe_div(int32 a, int32 n) { return a / n; }\n'
           'void f() { int32 z = safe_div(10, 2); }\n')

    def test_requires_ok_and_trap(self):
        self.assertEqual(simulate_function(self.DIV, 'safe_div', {'a': 10, 'n': 2}), [])
        traps = simulate_function(self.DIV, 'safe_div', {'a': 10, 'n': 0})
        self.assertEqual(codes(traps), ['L0183'])
        self.assertEqual((traps[0]['line'], traps[0]['col']), (1, 1))
        self.assertIn('requires violation', traps[0]['msg'])

    def test_missing_argument_and_missing_field_trap(self):
        traps = simulate_function(self.DIV, 'safe_div', {'a': 10})
        self.assertEqual(codes(traps), ['L0183'])
        self.assertIn("missing value for 'n'", traps[0]['msg'])
        src = 'struct A { invariant(v >= 0) int32 v; };\n'
        traps = simulate_invariant(src, 'A', {})
        self.assertEqual(codes(traps), ['L0183'])
        self.assertIn("missing value for 'v'", traps[0]['msg'])

    def test_division_by_zero_in_predicate_traps(self):
        src = 'requires(10 / n > 0)\nint32 f(int32 n) { return n; }\n'
        self.assertEqual(check(src), [])
        traps = simulate_function(src, 'f', {'n': 0})
        self.assertEqual(codes(traps), ['L0183'])
        self.assertIn('division by zero', traps[0]['msg'])

    def test_ensures_runtime_trap_and_success(self):
        src = ('ensures(result <= n)\n'
               'int32 identity(int32 n) { return n; }\n')
        self.assertEqual(simulate_function(src, 'identity', {'n': 5}, result=5), [])
        traps = simulate_function(src, 'identity', {'n': 5}, result=6)
        self.assertEqual(codes(traps), ['L0183'])
        self.assertIn('ensures violation', traps[0]['msg'])

    def test_static_entries_not_rechecked_at_runtime(self):
        src = ('requires(1 == 1)\n'
               'ensures(result == 1)\n'
               'int32 one() { return 1; }\n')
        plan = plan_of(src)
        self.assertEqual([e['status'] for e in plan['functions']['one']],
                         ['static', 'static'])
        rt = ContractRuntime(plan)
        self.assertEqual(rt.call_function('one', {}, result=1), [])

    def test_invariant_trap_and_success(self):
        src = ('struct Account {\n'
               '    invariant(balance >= 0)\n'
               '    int64 balance;\n'
               '};\n')
        self.assertEqual(simulate_invariant(src, 'Account', {'balance': 10}), [])
        traps = simulate_invariant(src, 'Account', {'balance': -1})
        self.assertEqual(codes(traps), ['L0183'])
        self.assertIn('invariant violation', traps[0]['msg'])

    def test_inherited_invariant_checked(self):
        src = ('struct Base { invariant(v >= 0) int32 v; };\n'
               'struct Child : Base { int32 w; };\n')
        self.assertEqual(simulate_invariant(src, 'Child', {'v': 3, 'w': 0}), [])
        traps = simulate_invariant(src, 'Child', {'v': -2, 'w': 0})
        self.assertEqual(codes(traps), ['L0183'])

    METHOD_SRC = ('struct Counter {\n'
                  '    invariant(count >= 0)\n'
                  '    int64 count;\n'
                  '    requires(delta > 0)\n'
                  '    ensures(result == delta)\n'
                  '    int64 add(int64 delta) { return this.count + delta; }\n'
                  '};\n')

    def test_method_pre_post_invariant_traps(self):
        good = simulate_method(self.METHOD_SRC, 'Counter', 'add', {'delta': 2},
                               this_fields={'count': 1},
                               after_fields={'count': 3}, result=2)
        self.assertEqual(good, [])
        pre = simulate_method(self.METHOD_SRC, 'Counter', 'add', {'delta': 0},
                              this_fields={'count': 1}, result=0)
        self.assertEqual(codes(pre), ['L0183'])
        self.assertIn('requires violation', pre[0]['msg'])
        post = simulate_method(self.METHOD_SRC, 'Counter', 'add', {'delta': 2},
                               this_fields={'count': 1},
                               after_fields={'count': 3}, result=9)
        self.assertEqual(codes(post), ['L0183'])
        self.assertIn('ensures violation', post[0]['msg'])
        inv_after = simulate_method(self.METHOD_SRC, 'Counter', 'add',
                                    {'delta': 2}, this_fields={'count': 1},
                                    after_fields={'count': -1}, result=2)
        self.assertEqual(codes(inv_after), ['L0183'])
        self.assertIn('invariant violation', inv_after[0]['msg'])
        inv_before = simulate_method(self.METHOD_SRC, 'Counter', 'add',
                                     {'delta': 2}, this_fields={'count': -1},
                                     result=2)
        self.assertEqual(codes(inv_before), ['L0183'])
        self.assertIn('invariant violation', inv_before[0]['msg'])

    def test_method_missing_argument_traps(self):
        traps = simulate_method(self.METHOD_SRC, 'Counter', 'add', {},
                                this_fields={'count': 1}, result=2)
        self.assertEqual(codes(traps), ['L0183'])
        self.assertIn("missing value for 'delta'", traps[0]['msg'])

    def test_convenience_from_source(self):
        rt = ContractRuntime.from_source(self.METHOD_SRC)
        self.assertEqual(rt.call_method('Counter', 'add', [2],
                                        this_fields={'count': 1},
                                        after_fields={'count': 3}, result=2), [])
        self.assertEqual(len(rt.check_invariant('Counter', {'count': -1})), 1)


class ContractBorrowBoundaryTests(unittest.TestCase):
    def test_contract_predicate_does_not_create_loan(self):
        src = ('struct Box {\n'
               '    int32 value;\n'
               '    requires(value >= 0)\n'
               '    int32 get() const { return this.value; }\n'
               '};\n'
               'void f() {\n'
               '    Box b;\n'
               '    const int32& r = b.value;\n'
               '    int32 x = b.get();\n'
               '    int32 y = r;\n'
               '}\n')
        self.assertEqual(check(src), [])

    def test_contract_does_not_weaken_mutable_receiver_borrow_rule(self):
        src = ('struct Box {\n'
               '    int32 value;\n'
               '    requires(value >= 0)\n'
               '    void set(int32 v) { this.value = v; }\n'
               '};\n'
               'void f() {\n'
               '    Box b;\n'
               '    int32& r = b.value;\n'
               '    b.set(1);\n'
               '    int32 y = r;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertIn('r', diags[0]['note'])

    def test_ensure_and_mutation_still_checked_orthogonally(self):
        src = ('struct Box {\n'
               '    int32 value;\n'
               '    requires(value >= 0)\n'
               '    ensures(result >= 0)\n'
               '    int32 read() const { int32 x = this.value; return x; }\n'
               '};\n'
               'void f() {\n'
               '    Box b;\n'
               '    const int32& r = b.value;\n'
               '    int32 x = b.read();\n'
               '    b.value = 2;\n'
               '    int32 y = r;\n'
               '}\n')
        diags = check(src)
        self.assertEqual(codes(diags), ['L0120'])
        self.assertEqual((diags[0]['line'], diags[0]['col']), (11, 5))


if __name__ == '__main__':
    unittest.main(verbosity=2)
