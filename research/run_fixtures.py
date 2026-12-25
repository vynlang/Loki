#!/usr/bin/env python3
"""M0 fixture runner for Heimdall.

Every `.loki` fixture under the root carries a machine-checked header:

    //@ expect: ok | reject
    //@ expect-error: Lxxxx @ line:col   (required when expect is reject)
    //@ expect-box: A | B | C
    //@ rules: ...

The runner validates the header, runs the L1 check and the box classifier, and
fails when any expectation does not hold.  A rejected fixture must produce
exactly the expected diagnostic; an accepted fixture must produce none.

Usage:
    python research/run_fixtures.py [--fixtures DIR] [--json]
"""
import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import classify_cpp as classify  # noqa: E402
import heimdall_l1 as heimdall  # noqa: E402

BOXES = {'A', 'B', 'C'}


def parse_expect_error(s):
    return heimdall.parse_expect_error(s)


def validate_header(hdr):
    """Return a list of header errors; empty means the header is usable."""
    errors = []
    expect = hdr.get('expect', '').strip().lower()
    if expect not in ('ok', 'reject'):
        errors.append("expect must be 'ok' or 'reject'")
    box = hdr.get('expect-box', '').strip().upper()
    if box not in BOXES:
        errors.append('expect-box must be A, B or C')
    if not hdr.get('rules', '').strip():
        errors.append('rules header is required')
    err = hdr.get('expect-error', '').strip()
    if expect == 'reject':
        if parse_expect_error(err) is None:
            errors.append('reject fixture needs expect-error: Lxxxx @ line:col')
    elif expect == 'ok' and err:
        errors.append('ok fixture must not carry expect-error')
    return errors


def fmt_diag(d):
    if d is None:
        return 'none'
    return f'{d["code"]} @ {d["line"]}:{d["col"]}'


def run_one(path):
    hdr = heimdall.read_expect(path)
    header_errors = validate_header(hdr)
    expect = hdr.get('expect', '').strip().lower()
    want_box = hdr.get('expect-box', '').strip().upper()
    want_err = parse_expect_error(hdr.get('expect-error')) if expect == 'reject' else None

    try:
        diags = heimdall.check_source(path.read_text(encoding='utf-8'))
    except Exception as exc:  # a parse failure is a check result, not a crash
        diags = [{'code': 'PARSE', 'line': 0, 'col': 0, 'msg': str(exc), 'note': None}]

    try:
        got_box = classify.fixture_result(path)['box']
    except Exception as exc:  # classifier failure must fail the gate
        got_box = '?'
        header_errors.append(f'box classifier failed: {exc}')

    notes = []
    if expect == 'ok':
        diag_ok = len(diags) == 0
        if not diag_ok:
            notes.append(f'unexpected diagnostic: {fmt_diag(diags[0])}')
    elif expect == 'reject':
        if not diags:
            diag_ok = False
            notes.append('no diagnostic')
        else:
            got = (diags[0]['code'], diags[0]['line'], diags[0]['col'])
            diag_ok = want_err is not None and got == want_err
            if not diag_ok:
                notes.append(f'expected {want_err[0]} @ {want_err[1]}:{want_err[2]}')
            if len(diags) > 1:
                diag_ok = False
                notes.append(f'{len(diags) - 1} extra diagnostic(s)')
    else:
        diag_ok = False

    box_ok = got_box == want_box
    ok = not header_errors and box_ok and diag_ok

    return {
        'fixture': path.name,
        'expect': expect or '?',
        'rules': hdr.get('rules', '').strip(),
        'box_want': want_box or '?',
        'box_got': got_box,
        'diag_want': f'{want_err[0]} @ {want_err[1]}:{want_err[2]}' if want_err else 'none',
        'diag_got': fmt_diag(diags[0]) if diags else 'none',
        'diag_count': len(diags),
        'header_errors': header_errors,
        'notes': notes,
        'ok': ok,
    }


def print_table(results):
    print(f'{"fixture":26} {"expect":7} {"box":7} {"expected-error":16} {"got":18} verdict')
    for r in results:
        box = f'{r["box_got"]}/{r["box_want"]}' if r['box_got'] != r['box_want'] else r['box_want']
        got = r['diag_got'] if r['diag_count'] <= 1 else f'{r["diag_got"]} (+{r["diag_count"] - 1})'
        print(f'{r["fixture"]:26} {r["expect"]:7} {box:7} {r["diag_want"]:16} {got:18} '
              f'{"PASS" if r["ok"] else "FAIL"}')
        for msg in r['header_errors'] + r['notes']:
            print(f'{"":26} ! {msg}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--fixtures', default=str(HERE.parent / 'fixtures'),
                        help='fixture directory (default: fixtures; borrow + lifecycle + nll + contracts)')
    parser.add_argument('--json', action='store_true', help='emit JSON instead of a table')
    args = parser.parse_args(argv)

    root = pathlib.Path(args.fixtures)
    files = sorted(root.rglob('*.loki')) if root.exists() else []
    if not files:
        print(f'no .loki fixtures under {root}', file=sys.stderr)
        return 1

    results = [run_one(f) for f in files]
    fails = [r['fixture'] for r in results if not r['ok']]

    if args.json:
        print(json.dumps({'fixtures': len(results), 'passed': len(results) - len(fails),
                          'failed': fails, 'results': results}, ensure_ascii=False, indent=2))
    else:
        print_table(results)
        print(f'fixtures={len(results)} passed={len(results) - len(fails)} fails={len(fails)}'
              + (f' -> {fails}' if fails else ''))
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main())
