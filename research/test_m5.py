#!/usr/bin/env python3
"""M5 tests: Python -> C++17 reference lowering and runtime traps.

Run:
    python research/test_m5.py
"""
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import heimdall_l1 as h  # noqa: E402
import lowering  # noqa: E402
import measure_lowering as mm  # noqa: E402

POSITIVE_DIRS = ('borrow', 'lifecycle', 'nll', 'contracts')
COMPILER = lowering.find_compiler()
HAS_COMPILER = COMPILER is not None


def positive_fixtures():
    return mm.positive_fixtures()


def all_fixtures():
    out = []
    for d in POSITIVE_DIRS:
        for p in sorted((ROOT / 'fixtures' / d).glob('*.loki')):
            out.append((p, p.read_text(encoding='utf-8')))
    return out


def trap_info(stderr):
    for line in (stderr or '').splitlines():
        if 'LOKI-TRAP ' in line:
            return line
    return ''


class LoweringStaticTests(unittest.TestCase):
    def test_positive_fixture_inventory(self):
        pos = positive_fixtures()
        self.assertEqual(len(pos), 29)

    def test_all_positive_fixtures_lower(self):
        for p, src in positive_fixtures():
            with self.subTest(fixture=str(p.relative_to(ROOT))):
                result = lowering.lower(src)
                self.assertIn('#include <cstdint>', result.cpp)
                self.assertNotIn('lowering error', result.cpp)

    def test_all_rejected_fixtures_refused_before_lowering(self):
        rejected = 0
        for p, src in all_fixtures():
            diags = h.check_source(src)
            if not diags:
                continue
            rejected += 1
            with self.subTest(fixture=str(p.relative_to(ROOT))):
                with self.assertRaises(lowering.LowerError) as ctx:
                    lowering.lower(src)
                self.assertIn(diags[0]['code'], str(ctx.exception))
        self.assertEqual(rejected, 44)

    def test_unsupported_construct_is_explicit(self):
        src = 'void f() { int32 x = missing(); }\n'
        self.assertEqual(h.check_source(src), [])
        with self.assertRaises(lowering.UnsupportedFeature):
            lowering.lower(src, check=False)
        self.assertTrue(issubclass(lowering.UnsupportedFeature, lowering.LowerError))

    def test_type_mapping_and_lifetime_stripping(self):
        src = (ROOT / 'fixtures' / 'nll' / 'l0140_outlives_accept.loki').read_text(
            encoding='utf-8')
        cpp = lowering.lower_source(src)
        self.assertIn('std::int32_t', cpp)
        self.assertIn('const std::int32_t& get(const std::int32_t& x, const std::int32_t& y)',
                      cpp)
        self.assertNotIn('$a', cpp)
        self.assertNotIn('$b', cpp)
        self.assertNotIn('lifetime<', cpp)

    def test_move_drop_make_lowering(self):
        src = ('struct Node { int32 v; };\n'
               'void f() {\n'
               '    Node n = make();\n'
               '    Node m = move(n);\n'
               '    drop(m);\n'
               '}\n')
        self.assertEqual(h.check_source(src), [])
        cpp = lowering.lower_source(src)
        self.assertIn('Node n = Node{};', cpp)
        self.assertIn('std::move(n)', cpp)
        self.assertIn('loki::drop(m)', cpp)

    def test_bounds_division_and_modulo_helpers(self):
        src = ('int32 quot(vector<int32>& v, int32 a) { return v[0] / a; }\n'
               'int32 rem(int32 b, int32 a) { return b % a; }\n')
        self.assertEqual(h.check_source(src), [])
        cpp = lowering.lower_source(src)
        self.assertIn('std::vector<std::int32_t>', cpp)
        self.assertIn('loki::at(', cpp)
        self.assertIn('loki::div(', cpp)
        self.assertIn('loki::mod(', cpp)
        self.assertIn('"L0190"', cpp)

    def test_predicate_division_and_modulo_use_contract_trap_code(self):
        src = ('requires(10 / n > 0)\n'
               'int32 f(int32 n) { return n; }\n'
               'requires(10 % m > 0)\n'
               'int32 g(int32 m) { return m; }\n')
        self.assertEqual(h.check_source(src), [])
        cpp = lowering.lower_source(src)
        div_calls = [line for line in cpp.splitlines() if 'loki::div(' in line]
        mod_calls = [line for line in cpp.splitlines() if 'loki::mod(' in line]
        self.assertEqual(len(div_calls), 1, div_calls)
        self.assertIn('"L0183"', div_calls[0])
        self.assertEqual(len(mod_calls), 1, mod_calls)
        self.assertIn('"L0183"', mod_calls[0])

    def test_contract_and_invariant_checks_emitted(self):
        req = (ROOT / 'fixtures' / 'contracts' / 'requires_runtime_ok.loki').read_text(
            encoding='utf-8')
        cpp = lowering.lower_source(req)
        self.assertIn('loki::check(', cpp)
        self.assertIn('"L0183"', cpp)
        self.assertIn('requires violation', cpp)

        ens = (ROOT / 'fixtures' / 'contracts' / 'ensures_runtime_post.loki').read_text(
            encoding='utf-8')
        cpp = lowering.lower_source(ens)
        self.assertIn('ensures violation', cpp)
        self.assertIn('__loki_result', cpp)

        inv = (ROOT / 'fixtures' / 'contracts' / 'runtime_invariant_method.loki').read_text(
            encoding='utf-8')
        cpp = lowering.lower_source(inv)
        self.assertIn('invariant (pre) violation', cpp)
        self.assertIn('invariant (post) violation', cpp)

    def test_safety_boundaries_never_emit_unsafe(self):
        src = ('void f() { unsafe { int32 x = 1; } }\n'
               'void g() { unverified { int32 y = 2; } }\n')
        self.assertEqual(h.check_source(src), [])
        cpp = lowering.lower_source(src)
        self.assertNotIn('unsafe', cpp)
        self.assertNotIn('unverified', cpp)
        self.assertIn('std::int32_t x = 1;', cpp)
        self.assertIn('std::int32_t y = 2;', cpp)

    def test_virtual_override_ordering(self):
        src = (ROOT / 'fixtures' / 'contracts' / 'liskov_override_ok.loki').read_text(
            encoding='utf-8')
        cpp = lowering.lower_source(src)
        self.assertIn('virtual std::int32_t area(std::int32_t x) const', cpp)
        self.assertIn('std::int32_t area(std::int32_t x) const override', cpp)
        self.assertNotIn('const virtual', cpp)

    def test_extern_prototype_and_placeholder_struct(self):
        cb = (ROOT / 'fixtures' / 'borrow' / 'callback_this.loki').read_text(
            encoding='utf-8')
        cpp = lowering.lower_source(cb)
        self.assertIn('void save(Button&);', cpp)
        self.assertIn('(*this)', cpp)
        self.assertIn('void (*onClick)(Button&)', cpp)

        r2 = (ROOT / 'fixtures' / 'borrow' / 'receiver_two_phase.loki').read_text(
            encoding='utf-8')
        cpp = lowering.lower_source(r2)
        self.assertIn('struct Item {};', cpp)
        self.assertIn('std::vector<Item>', cpp)
        self.assertIn('loki::push(', cpp)
        self.assertIn('loki::at(', cpp)

    def test_harness_has_main_and_extern_stubs(self):
        cb = (ROOT / 'fixtures' / 'borrow' / 'callback_this.loki').read_text(
            encoding='utf-8')
        result = lowering.lower(cb)
        harness = lowering.build_harness(result)
        self.assertIn('int main()', harness)
        self.assertIn('void save(Button&) {}', harness)
        self.assertIn('Button __obj_Button{};', harness)
        self.assertIn('static void __loki_fp_Button_onClick(Button&) {}', harness)
        self.assertIn('__obj_Button.onClick = &__loki_fp_Button_onClick;', harness)
        self.assertIn('__obj_Button.click();', harness)

    def test_simple_statement_lowering(self):
        src = 'void f() { int32 x = 1; }\n'
        self.assertEqual(h.check_source(src), [])
        lowered = lowering.lower_source(src)
        self.assertIn('std::int32_t x = 1;', lowered)


@unittest.skipUnless(HAS_COMPILER, 'no C++17 compiler available')
class LoweringRuntimeTests(unittest.TestCase):
    def assertTraps(self, src, code, message_part):
        run = lowering.lower_and_run(src)
        self.assertTrue(run['available'], 'compiler disappeared')
        self.assertTrue(run['compiled'],
                        f'compile failed:\n{run.get("stderr", "")}\n{run.get("cpp", "")}')
        self.assertFalse(run['ok'], 'expected a runtime trap, but program exited 0')
        trap = trap_info(run['stderr'])
        self.assertIn(f'LOKI-TRAP {code}', trap)
        self.assertIn(message_part, trap)
        return run

    def test_all_positive_fixtures_compile_and_run(self):
        pos = positive_fixtures()
        self.assertEqual(len(pos), 29)
        for p, src in pos:
            with self.subTest(fixture=str(p.relative_to(ROOT))):
                run = lowering.lower_and_run(src)
                self.assertTrue(run['available'])
                self.assertTrue(run['compiled'],
                                f'compile failed:\n{run.get("stderr", "")}\n{run.get("cpp", "")}')
                self.assertTrue(run['ok'],
                                f'program trapped: {trap_info(run["stderr"])}')
                self.assertNotIn('LOKI-TRAP', run['stderr'])

    def test_safe_runtime_programs_pass(self):
        cases = [
            'int32 get(vector<int32>& v) { return v[0]; }\n',
            'int32 quot(int32 a, int32 b) { return a / b; }\n',
            'int32 rem(int32 a, int32 b) { return a % b; }\n',
            'requires(n > 0)\nint32 f(int32 n) { return n; }\n',
            'ensures(result <= n)\nint32 f(int32 n) { return n; }\n',
            'struct C { invariant(count >= 0) int32 count; '
            'int32 get() { return this.count; } };\n',
        ]
        for src in cases:
            with self.subTest(src=src.splitlines()[0]):
                run = lowering.lower_and_run(src)
                self.assertTrue(run['compiled'], run.get('stderr', ''))
                self.assertTrue(run['ok'], trap_info(run['stderr']))

    def test_bounds_trap(self):
        self.assertTraps(
            'int32 get(vector<int32>& v) { return v[5]; }\n',
            'L0190', 'index out of bounds')

    def test_division_and_modulo_by_zero_traps(self):
        self.assertTraps(
            'int32 quot(int32 a, int32 b) { return a / (b - 1); }\n',
            'L0190', 'division by zero')
        self.assertTraps(
            'int32 rem(int32 a, int32 b) { return a % (b - 1); }\n',
            'L0190', 'modulo by zero')

    def test_contract_traps(self):
        self.assertTraps(
            'requires(n < 0)\nint32 f(int32 n) { return n; }\n',
            'L0183', 'requires violation')
        self.assertTraps(
            'ensures(result <= 0)\nint32 f(int32 n) { return n; }\n',
            'L0183', 'ensures violation')
        self.assertTraps(
            'struct C {\n'
            '    invariant(count > 0)\n'
            '    int32 count;\n'
            '    int32 get() { return this.count; }\n'
            '};\n',
            'L0183', 'invariant (pre) violation')
        self.assertTraps(
            'requires(10 / (n - 1) > 0)\n'
            'int32 f(int32 n) { return n; }\n',
            'L0183', 'division by zero')

    def test_mutation_suite_all_caught(self):
        for case in mm.CASES:
            with self.subTest(case=case['name']):
                res = mm.evaluate(case, compiler_available=True)
                self.assertTrue(res['safe_ok'], res)
                self.assertTrue(res['bug_ok'], res)
                self.assertTrue(res['violation'], res)

    def test_mutation_classes_cover_required_bugs(self):
        classes = {c['class'] for c in mm.CASES}
        for needed in ('dangling', 'double-move', 'use-after-move', 'wrong-field'):
            self.assertIn(needed, classes)


class LoweringNoToolchainDocumentationTests(unittest.TestCase):
    def test_measure_documents_skipped_runtime_without_compiler(self):
        # Calling evaluate with compiler_available=False must mark runtime cases
        # skipped, not caught.
        runtime = next(c for c in mm.CASES if c['mode'] == 'runtime')
        res = mm.evaluate(runtime, compiler_available=False)
        self.assertTrue(res['skipped'])
        self.assertFalse(res['bug_ok'])

    def test_compiler_discovery_returns_none_or_path(self):
        exe = lowering.find_compiler()
        if exe is not None:
            self.assertTrue(pathlib.Path(exe).exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
