#!/usr/bin/env python3
"""Measure D: of the bug cases on disk, how many does Heimdall L1 catch?

A *bug* case is one file with exactly one check removed (box A or B: the syntax we
claim is checkable). Its *_ok* twin is the same code with that one check restored.
So a miss is a rule the language needs and the checker does not have; a false alarm
is a diagnostic on code that is correct.

  D = caught bugs / bugs        F = false alarms / ok files

  python research/report_d.py            # table to stdout
  python research/report_d.py --md       # also write research/d-report.md
"""
import sys, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import heimdall_l1 as L1
from audit import wilson

ROOT = pathlib.Path(__file__).parent
CASES = [(ROOT.parent / 'fixtures' / 'borrow', 'fixture'), (ROOT / 'bugs', 'bug')]


def kind_of(p, where):
    if where == 'fixture':
        for line in p.read_text(encoding='utf-8').splitlines():
            s = line.strip()
            if s.startswith('//@ expect:'):
                return 'bug' if s.split(':', 1)[1].strip() == 'reject' else 'ok'
        return 'ok'
    return 'bug' if p.stem.endswith('_bug') else 'ok'


def main():
    rows = []
    for base, where in CASES:
        for p in sorted(base.glob('*.loki')):
            kind = kind_of(p, where)
            try:
                d = L1.check_source(p.read_text(encoding='utf-8'))
            except Exception as exc:  # noqa: BLE001 - a parse failure is a miss, not a crash
                d = [{'code': 'PARSE', 'line': 0, 'col': 0, 'msg': str(exc)}]
            rows.append({'file': p.stem, 'where': where, 'kind': kind,
                         'first': d[0] if d else None, 'n': len(d)})
    bugs = [r for r in rows if r['kind'] == 'bug']
    oks = [r for r in rows if r['kind'] == 'ok']
    caught = [r for r in bugs if r['first']]
    false_alarm = [r for r in oks if r['first']]
    print(f'{"case":22} {"kind":5} {"diag":30} verdict')
    for r in rows:
        got = f"{r['first']['code']} @ {r['first']['line']}:{r['first']['col']}" if r['first'] else 'clean'
        if r['kind'] == 'bug':
            verdict = 'caught' if r['first'] else 'MISS'
        else:
            verdict = 'FALSE ALARM' if r['first'] else 'ok'
        print(f'{r["file"]:22} {r["kind"]:5} {got:30} {verdict}')
    lo, hi = wilson(len(caught), len(bugs))
    print()
    print(f'D = {len(caught)}/{len(bugs)} = {100*len(caught)/len(bugs):.1f}%  (Wilson 95%: {100*lo:.1f}-{100*hi:.1f}%)')
    print(f'F = {len(false_alarm)}/{len(oks)}' + (f'  ({100*len(false_alarm)/len(oks):.1f}%)' if oks else ''))
    if '--md' in sys.argv:
        out = ROOT / 'd-report.md'
        L = ['# `D` — raw run', '', '| case | kind | first diagnostic | verdict |', '|---|---|---|---|']
        for r in rows:
            got = f"`{r['first']['code']}` @ {r['first']['line']}:{r['first']['col']}" if r['first'] else '—'
            v = ('caught' if r['first'] else 'MISS') if r['kind'] == 'bug' else ('**FALSE ALARM**' if r['first'] else 'ok')
            L.append(f'| `{r["file"]}` | {r["kind"]} | {got} | {v} |')
        L += ['', f'`D` = {len(caught)}/{len(bugs)} = {100*len(caught)/len(bugs):.1f}% (95% {100*lo:.1f}-{100*hi:.1f})',
              f'`F` = {len(false_alarm)}/{len(oks)}', '']
        out.write_text('\n'.join(L), encoding='utf-8')
        print(f'wrote {out}')
    return 0 if not false_alarm and len(caught) == len(bugs) else 1


if __name__ == '__main__':
    sys.exit(main())
