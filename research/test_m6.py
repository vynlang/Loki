#!/usr/bin/env python3
"""M6 tests: Lean narrow spike for drop elaboration / drop flags.

Run:
    python research/test_m6.py

The Lean compile test is skipped when `lean` is not on PATH; all static
checks (line budget, theorem names, not-modeled list, no sorry) always run.
"""
import pathlib
import re
import shutil
import subprocess
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
LEAN_DIR = ROOT / 'lean'
LEAN_FILE = LEAN_DIR / 'M6DropElaboration.lean'
LEAN_README = LEAN_DIR / 'README.md'


def lean_text():
    return LEAN_FILE.read_text(encoding='utf-8')


class M6LeanSpikeTests(unittest.TestCase):
    def test_files_exist(self):
        self.assertTrue(LEAN_FILE.is_file())
        self.assertTrue(LEAN_README.is_file())

    def test_line_budget(self):
        lines = lean_text().splitlines()
        self.assertLessEqual(len(lines), 2000, f'{len(lines)} Lean lines > 2000')
        self.assertGreater(len(lines), 100)

    def test_no_sorry_or_new_axiom(self):
        text = lean_text()
        self.assertNotRegex(text, r'\bsorry\b')
        self.assertNotRegex(text, r'^\s*axiom\b', 'new axiom declaration not allowed')
        self.assertNotRegex(text, r'\badmit\b')

    def test_main_theorems_present(self):
        text = lean_text()
        required = (
            'theorem checked_run_sound',
            'theorem dropPlan_matches_avail',
            'theorem epilogue_drop_safe',
            'theorem epilogue_avail_false',
            'theorem run_balanced',
            'theorem epilogue_balanced',
            'theorem epilogue_accounts_exactly_once',
            'theorem dropElaboration_sound',
        )
        for name in required:
            with self.subTest(theorem=name):
                self.assertIn(name, text)
        self.assertIn('#print axioms dropElaboration_sound', text)
        self.assertIn('#print axioms epilogue_drop_safe', text)
        self.assertIn('#print axioms epilogue_accounts_exactly_once', text)

    def test_not_modeled_list_present(self):
        readme = LEAN_README.read_text(encoding='utf-8').lower()
        self.assertIn('explicitly not modeled', readme)
        for term in ('loops', 'reinitialization', 'partial moves', 'borrow',
                     'destructor', 'nested lexical scopes', 'whole loki safety model'):
            with self.subTest(not_modeled=term):
                self.assertIn(term, readme)
        header = lean_text().lower()
        self.assertIn('not modeled', header)
        self.assertIn('lean/readme.md', header)

    def test_examples_cover_m2_branch_cases(self):
        text = lean_text()
        self.assertIn('Abs.maybeInit', text)
        self.assertIn('Abs.knownUninit', text)
        self.assertIn('Abs.knownInit', text)
        self.assertIn('Stmt.ite (Stmt.move 0) Stmt.skip', text)

    def test_lean_compiles_clean(self):
        lean = shutil.which('lean')
        if lean is None:
            self.skipTest('lean executable not on PATH')
        proc = subprocess.run(
            [lean, str(LEAN_FILE)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=180,
        )
        output = (proc.stdout or '') + (proc.stderr or '')
        self.assertEqual(proc.returncode, 0, output)
        self.assertNotIn('error', output.lower().split())
        self.assertNotIn('sorryAx', output)
        for theorem in ('dropElaboration_sound', 'epilogue_drop_safe',
                        'epilogue_accounts_exactly_once'):
            self.assertIn(f"{theorem}' depends on axioms", output)
        self.assertIn('propext', output)


if __name__ == '__main__':
    unittest.main(verbosity=2)
