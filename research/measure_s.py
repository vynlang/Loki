#!/usr/bin/env python3
"""Measure S: fraction of OOP patterns checked clean without `unverified`.

Definition (PLAN.md section 7): S = clean patterns / 10 DESIGN/L0 OOP patterns.
A pattern is clean when:
  - expected 'safe':   Heimdall parses it and reports no diagnostic;
  - expected 'reject': Heimdall reports the expected diagnostic code;
  - expected 'unverified': never clean by definition (it needs unverified).

Run:
    python research/measure_s.py
    python research/measure_s.py --json
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import heimdall_l1 as h  # noqa: E402

# The ten patterns are derived from DESIGN.md section 3 rows 4-11 and the
# OOP rules R1-R9 (see research/m1d-s-measurement.md for the mapping).
PATTERNS = [
    ('p01_field_disjoint', 'R1/R5, delta row 4', 'safe', None),
    ('p02_alias_field', 'R1, negative companion of row 4', 'reject', 'L0120'),
    ('p03_upcast', 'R4, delta row 5', 'safe', None),
    ('p04_method_reborrow', 'R2/R3, delta row 6', 'safe', None),
    ('p05_callback_this', 'R3, delta row 7', 'safe', None),
    ('p06_two_phase', 'R6, delta row 11', 'safe', None),
    ('p07_interior_mutable', 'R7, delta row 8', 'unverified', None),
    ('p08_copy_ctor_alias', 'R8, delta row 9', 'reject', 'L0170'),
    ('p09_ownership_cycle', 'R9, delta row 10', 'unverified', None),
    ('p10_this_alias_mut_method', 'R1/R2/R3, this negative', 'reject', 'L0120'),
]


def evaluate(root=HERE / 'm1d-patterns'):
    rows = []
    for name, origin, expect, want_code in PATTERNS:
        path = pathlib.Path(root) / (name + '.loki')
        src = path.read_text(encoding='utf-8')
        parse_error = None
        try:
            diags = h.check_source(src)
        except Exception as exc:  # noqa: BLE001 - parse failure is a result
            parse_error = f'{type(exc).__name__}: {exc}'
            diags = []
        codes = [d['code'] for d in diags]
        if expect == 'safe':
            clean = parse_error is None and not diags
        elif expect == 'reject':
            clean = parse_error is None and bool(want_code) and want_code in codes
        else:  # unverified
            clean = False
        rows.append({
            'pattern': name,
            'origin': origin,
            'expect': expect,
            'want_code': want_code,
            'parse_error': parse_error,
            'diagnostics': codes,
            'clean': clean,
        })
    n_clean = sum(1 for r in rows if r['clean'])
    return {
        'total': len(rows),
        'clean': n_clean,
        'S': n_clean / len(rows) if rows else 0.0,
        'rows': rows,
    }


def main(argv):
    result = evaluate()
    if '--json' in argv:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    print(f'{"pattern":28} {"expect":10} {"want":6} {"got":28} clean')
    for r in result['rows']:
        if r['parse_error']:
            got = 'PARSE'
        elif r['diagnostics']:
            got = ','.join(r['diagnostics'])
        else:
            got = 'none'
        want = r['want_code'] or ('clean' if r['expect'] == 'safe' else 'unverified')
        print(f'{r["pattern"]:28} {r["expect"]:10} {want:6} {got:28} '
              f'{"yes" if r["clean"] else "no"}')
    print(f'clean={result["clean"]}/{result["total"]} '
          f'S={result["S"]:.2f} '
          f'(good>=0.70, kill<0.50)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
