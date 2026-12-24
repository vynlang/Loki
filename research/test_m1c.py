#!/usr/bin/env python3
"""M1c tests: new `this` fixtures + rename-mutation test for OOP fixtures.

Run:
    python research/test_m1c.py
"""
import pathlib
import re
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
FIXTURES = HERE.parent / 'fixtures' / 'borrow'
sys.path.insert(0, str(HERE))

import heimdall_l1 as h  # noqa: E402


def read_fixture(name):
    return (FIXTURES / name).read_text(encoding='utf-8')


def diag_sig(src):
    return [(d['code'], d['line'], d['col']) for d in h.check_source(src)]


def rename_idents(src, mapping):
    """Rename whole-word identifiers; mappings use same-length names so columns stay put."""
    keys = sorted(mapping, key=len, reverse=True)
    pat = re.compile(r'\b(' + '|'.join(re.escape(k) for k in keys) + r')\b')
    return pat.sub(lambda m: mapping[m.group(1)], src)


# Same-length substitutions keep line/column expectations identical.
MUTATIONS = {
    'field_disjoint.loki': {
        'Rect': 'Quad', 'grow': 'make', 'r': 'q', 'w': 'a', 'h': 'b'},
    'alias_field.loki': {
        'Rect': 'Quad', 'grow': 'make', 'r': 'q', 'w': 'a', 'w2': 'x2', 'h': 'b'},
    'method_reborrow.loki': {
        'Shape': 'Basex', 'Square': 'Derivd', 'update': 'revise',
        'reset': 'clean', 'side': 'edge', 'tick': 'step', 's': 'b'},
    'callback_this.loki': {
        'Button': 'Widget', 'onClick': 'onPress', 'click': 'press',
        'install': 'connect', 'b': 'q', 'save': 'keep'},
    'receiver_two_phase.loki': {
        'sink': 'send', 'vector': 'seqtor', 'Item': 'Elem', 'v': 'u',
        'push': 'grow'},
    'this_alias_mut_method.loki': {
        'Cell': 'Boxx', 'v': 'x', 'bump': 'poke', 'bad': 'err', 'r': 'q'},
    'this_const_disjoint.loki': {
        'Pair': 'Twin', 'left': 'head', 'right': 'other', 'sum': 'add',
        'read': 'view', 'p': 'q', 'l': 'a', 'r': 'b', 's': 'c'},
}


class ThisFixtureTests(unittest.TestCase):
    def test_negative_this_fixture_rejected(self):
        self.assertEqual(diag_sig(read_fixture('this_alias_mut_method.loki')),
                         [('L0120', 12, 14)])

    def test_positive_this_fixture_accepted(self):
        self.assertEqual(diag_sig(read_fixture('this_const_disjoint.loki')), [])

    def test_key_oop_fixtures_accepted(self):
        for name in ('method_reborrow.loki', 'callback_this.loki',
                     'receiver_two_phase.loki'):
            with self.subTest(name=name):
                self.assertEqual(diag_sig(read_fixture(name)), [])

    def test_all_required_this_fixtures_present(self):
        names = {p.name for p in FIXTURES.glob('*.loki')}
        self.assertIn('this_alias_mut_method.loki', names)
        self.assertIn('this_const_disjoint.loki', names)


class MutationTests(unittest.TestCase):
    def test_rename_preserves_diagnostics(self):
        for name, mapping in MUTATIONS.items():
            with self.subTest(name=name):
                src = read_fixture(name)
                mutated = rename_idents(src, mapping)
                self.assertNotEqual(mutated, src)
                self.assertEqual(diag_sig(mutated), diag_sig(src))

    def test_alias_field_still_rejected_after_rename(self):
        src = read_fixture('alias_field.loki')
        mutated = rename_idents(src, MUTATIONS['alias_field.loki'])
        self.assertEqual(diag_sig(mutated), [('L0120', 9, 5)])
        self.assertIn('q.a', mutated)

    def test_field_disjoint_still_accepted_after_rename(self):
        src = read_fixture('field_disjoint.loki')
        mutated = rename_idents(src, MUTATIONS['field_disjoint.loki'])
        self.assertEqual(diag_sig(mutated), [])
        self.assertIn('q.a', mutated)
        self.assertIn('q.b', mutated)

    def test_this_alias_still_rejected_after_rename(self):
        src = read_fixture('this_alias_mut_method.loki')
        mutated = rename_idents(src, MUTATIONS['this_alias_mut_method.loki'])
        self.assertEqual(diag_sig(mutated), [('L0120', 12, 14)])
        self.assertIn('this.poke()', mutated)


if __name__ == '__main__':
    unittest.main(verbosity=2)
