#!/usr/bin/env python3
"""M7 tests: final SPEC-DELTA, proposed upstream fixtures, report and issues.

Run:
    python research/test_m7.py

All checks are static and read-only. They validate that the ```vyn fences in
SPEC-DELTA.md and the 56 proposed fixtures parse with the Vyn 0.7 front-end
(0 recovered statements), that the manifest covers all 28 delta IDs, and that
the M7 deliverable files and L0190/L0183 decision are present. They do not run
the fixtures on upstream Vyn.
"""
import csv
import pathlib
import re
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import vyn_front  # noqa: E402

SPEC = ROOT / 'SPEC-DELTA.md'
FIX_DIR = ROOT / 'fixtures' / 'proposed-upstream'
MANIFEST = FIX_DIR / 'manifest.tsv'
FIX_README = FIX_DIR / 'README.md'
REPORT = ROOT / 'research' / 'safe-oop-report.md'
ISSUES = ROOT / 'issues'
ISSUE_0003 = ISSUES / '0003-spec-delta-fixtures-proposal.md'

MANIFEST_COLUMNS = [
    'delta_id', 'fixture', 'expect', 'error_code', 'syntax_status', 'destination',
]
DEST_MIR = 'selfhost/corpus/mir/ownership_delta/'
DEST_PARSER = 'selfhost/corpus/parser/ownership_delta/'
SYNTAX_VALUES = {'native', 'proposed-attr', 'proposed-builtin', 'lowering'}
STAGE_VALUES = {'checker', 'runtime', 'lowering'}


def load_manifest():
    text = MANIFEST.read_text(encoding='utf-8')
    reader = csv.DictReader(text.splitlines(), delimiter='\t')
    return reader.fieldnames, list(reader)


def parse_fixture_header(path):
    headers = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.startswith('//@'):
            key, _, value = line[3:].partition(':')
            headers[key.strip()] = value.strip()
    return headers


class M7DeliverableTests(unittest.TestCase):
    def test_spec_delta_fences_parse_clean(self):
        text = SPEC.read_text(encoding='utf-8')
        blocks = re.findall(r'```vyn\n(.*?)```', text, re.S)
        self.assertEqual(len(blocks), 57,
                         'expected 56 paired examples + 1 extra valid D-M4-1 example')
        bad = []
        for i, block in enumerate(blocks, 1):
            _items, recovered = vyn_front.parse_source(block)
            if recovered:
                bad.append((i, recovered))
        self.assertEqual(bad, [], f'fences with parse recovery: {bad}')

    def test_spec_delta_lists_28_delta_ids(self):
        text = SPEC.read_text(encoding='utf-8')
        ids = re.findall(r'^### (D-M[1-5]-\d+) —', text, re.M)
        self.assertEqual(len(ids), 28, ids)
        self.assertEqual(len(set(ids)), 28)
        m6_heading = re.search(r'^# 8\. M6', text, re.M)
        self.assertIsNotNone(m6_heading, 'M6 section must add no language delta ID')
        self.assertNotRegex(text, r'^### D-M6-', 'M6 must not add a delta ID')

    def test_fixtures_parse_clean_and_attrs_are_proposed(self):
        files = sorted(FIX_DIR.glob('*.vyn'))
        self.assertEqual(len(files), 56)
        for path in files:
            with self.subTest(fixture=path.name):
                src = path.read_text(encoding='utf-8')
                items, recovered = vyn_front.parse_source(src)
                self.assertEqual(recovered, [], f'{path.name}: parse recovery')
                hdr = parse_fixture_header(path)
                self.assertIn(hdr.get('syntax'), SYNTAX_VALUES)
                attrs = vyn_front.proposed_attrs(items)
                if hdr['syntax'] == 'proposed-attr':
                    self.assertTrue(attrs, f'{path.name}: missing proposed attrs')
                    self.assertTrue(
                        all(a.get('ns') == 'vyn' for a in attrs),
                        f'{path.name}: unexpected attr namespace {attrs}',
                    )
                else:
                    self.assertEqual(attrs, [], f'{path.name}: unexpected proposed attrs')
                self.assertNotIn('where $', src,
                                 f'{path.name}: must not use lab outlives syntax')
                self.assertNotIn('.loki', src)

    def test_manifest_columns_rows_and_coverage(self):
        columns, rows = load_manifest()
        self.assertEqual(columns, MANIFEST_COLUMNS)
        self.assertEqual(len(rows), 56)
        self.assertEqual(len({r['fixture'] for r in rows}), 56)
        spec_ids = re.findall(r'^### (D-M[1-5]-\d+) —',
                              SPEC.read_text(encoding='utf-8'), re.M)
        self.assertEqual(sorted({r['delta_id'] for r in rows}), sorted(spec_ids))
        by_id = {}
        for row in rows:
            by_id.setdefault(row['delta_id'], []).append(row)
        for delta_id, pair in by_id.items():
            self.assertEqual(len(pair), 2, delta_id)
            self.assertEqual([r['expect'] for r in pair], ['ok', 'reject'])
        for row in rows:
            with self.subTest(fixture=row['fixture']):
                self.assertIn(row['expect'], ('ok', 'reject'))
                self.assertIn(row['syntax_status'], SYNTAX_VALUES)
                self.assertTrue(
                    (FIX_DIR / row['fixture']).is_file(),
                    f"missing fixture {row['fixture']}",
                )
                if row['syntax_status'] in ('native', 'lowering'):
                    self.assertEqual(row['destination'], DEST_MIR)
                else:
                    self.assertEqual(row['destination'], DEST_PARSER)
                if row['expect'] == 'ok':
                    self.assertEqual(row['error_code'], '')
                else:
                    self.assertTrue(row['error_code'])
        files = {p.name for p in FIX_DIR.glob('*.vyn')}
        self.assertEqual(files, {r['fixture'] for r in rows})

    def test_manifest_status_counts(self):
        _columns, rows = load_manifest()
        syntax_counts = {}
        stage_counts = {}
        for row in rows:
            hdr = parse_fixture_header(FIX_DIR / row['fixture'])
            syntax_counts[row['syntax_status']] = syntax_counts.get(row['syntax_status'], 0) + 1
            stage_counts[hdr['stage']] = stage_counts.get(hdr['stage'], 0) + 1
            self.assertIn(hdr['stage'], STAGE_VALUES)
        self.assertEqual(syntax_counts, {
            'native': 28, 'proposed-attr': 16, 'proposed-builtin': 2, 'lowering': 10,
        })
        self.assertEqual(stage_counts, {'checker': 48, 'runtime': 6, 'lowering': 2})

    def test_fixture_headers_match_manifest(self):
        _columns, rows = load_manifest()
        for row in rows:
            path = FIX_DIR / row['fixture']
            hdr = parse_fixture_header(path)
            with self.subTest(fixture=row['fixture']):
                self.assertEqual(hdr.get('delta'), row['delta_id'])
                self.assertEqual(hdr.get('expect'), row['expect'])
                self.assertEqual(hdr.get('syntax'), row['syntax_status'])
                if row['expect'] == 'ok':
                    self.assertNotIn('expect-error', hdr)
                else:
                    self.assertEqual(hdr.get('expect-error'), row['error_code'])
                self.assertIn(hdr.get('stage'), STAGE_VALUES)

    def test_runtime_and_lowering_reject_triggers(self):
        expected = {
            'D-M4-4_bad.vyn': ('runtime', 'L0183', 'bad(zero())'),
            'D-M5-2_bad.vyn': ('runtime', 'L0190', 'a[5]'),
            'D-M5-3_bad.vyn': ('runtime', 'L0190', 'bad(1, zero())'),
            'D-M5-5_bad.vyn': ('lowering', 'UnsupportedFeature', 'unknown_fn(1)'),
        }
        _columns, row_list = load_manifest()
        by_name = {r['fixture']: r for r in row_list}
        for name, (stage, code, trigger) in expected.items():
            with self.subTest(fixture=name):
                row = by_name[name]
                self.assertEqual(row['expect'], 'reject')
                self.assertEqual(row['error_code'], code)
                hdr = parse_fixture_header(FIX_DIR / name)
                self.assertEqual(hdr['stage'], stage)
                self.assertIn(trigger, (FIX_DIR / name).read_text(encoding='utf-8'))

    def test_l0190_and_l0183_decision_and_artifacts(self):
        self.assertTrue(SPEC.is_file())
        self.assertTrue(FIX_README.is_file())
        self.assertTrue(REPORT.is_file())
        self.assertTrue(ISSUE_0003.is_file())
        for name in ('0001-ownership-spec-line-refs.md',
                     '0002-unsafe-c1-move-guard.md',
                     '0003-spec-delta-fixtures-proposal.md',
                     'README.md'):
            with self.subTest(issue=name):
                self.assertTrue((ISSUES / name).is_file())
        spec = SPEC.read_text(encoding='utf-8')
        self.assertIn('chốt là mã trap runtime chính thức', spec)
        self.assertIn('L0190', spec)
        self.assertIn('L0183', spec)
        self.assertIn('thuộc thân hàm được emit', spec)
        self.assertIn('thuộc contract Tier 0 tại biên', spec)

    def test_issue_and_readmes_cross_link(self):
        issue = ISSUE_0003.read_text(encoding='utf-8')
        self.assertIn('106d8d2', issue)
        self.assertIn('SPEC-DELTA.md', issue)
        self.assertIn('fixtures/proposed-upstream/', issue)
        self.assertIn('56', issue)
        self.assertIn('28', issue)
        self.assertIn('not** run through the upstream Vyn parser/compiler', issue)
        issue_index = (ISSUES / 'README.md').read_text(encoding='utf-8')
        self.assertIn('0003-spec-delta-fixtures-proposal.md', issue_index)
        readme = FIX_README.read_text(encoding='utf-8')
        self.assertIn(DEST_MIR, readme)
        self.assertIn(DEST_PARSER, readme)
        self.assertIn('negative/manifest.txt', readme)
        self.assertIn('not run on upstream Vyn', readme)
        self.assertIn('LOKI-TRAP', readme)

    def test_spec_fixture_names_cover_all_deltas(self):
        spec = SPEC.read_text(encoding='utf-8')
        for delta_id in re.findall(r'^### (D-M[1-5]-\d+) —', spec, re.M):
            self.assertIn(f'`{delta_id}_ok.vyn`, `{delta_id}_bad.vyn`', spec,
                          f'{delta_id} fixture names missing from SPEC-DELTA')


if __name__ == '__main__':
    unittest.main(verbosity=2)
