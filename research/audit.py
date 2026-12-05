#!/usr/bin/env python3
"""Blind audit: draw units from the real corpora, hide the tool's box,
and compare hand labels with the tool afterwards.

  python research/audit.py sample --n 100 --seed 20261206 --out research/audit-100.json
  python research/audit.py sample --per-corpus 100 --seed 777 --out research/audit-strat.json
  python research/audit.py show   research/audit-strat.json 1 40
  python research/audit.py score  research/audit-strat.json research/audit-labels-strat.txt

The sample file never contains the tool's box: the key is recomputed only in
the score step, from the same deterministic scanner. Label file format:
  <id> <A|B|C> [note...]

--n draws one pooled sample (answers "is the pooled A% right?").
--per-corpus draws a stratified sample (answers "is each corpus right?").
"""
import json, math, random, sys, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import classify_cpp as cpp

ROOTS = [
    ("Zane", r"D:\project\Zane\Zane\src,D:\project\Zane\Zane\libs"),
    ("Poco", r"D:\project\poco"),
    ("pcg", r"D:\project\Total-Random\pcg-cpp"),
]

SNIP_HEAD = 3      # lines before the opening brace
SNIP_BODY = 14     # lines of body shown to the labeler


def frame():
    """One entry per unit, with the file, line and name. No box."""
    out = []
    for corpus, roots in ROOTS:
        for base in [pathlib.Path(r).resolve() for r in roots.split(',')]:
            for p in sorted(base.rglob('*')):
                if p.suffix.lower() not in cpp.EXTS or not p.is_file():
                    continue
                rel = p.relative_to(base)
                if cpp.SKIP & set(x.lower() for x in rel.parts[:-1]):
                    continue
                try:
                    raw = p.read_text(encoding='utf-8', errors='ignore')
                except OSError:
                    continue
                src = cpp.mask(cpp.strip_pp(raw))
                got, pos = [], []
                cpp.scan_region(src, False, False, got, positions=pos)
                for (cls, kind, name, _hits), off in zip(got, pos):
                    jl = src.count(chr(10), 0, off['j'])
                    kl = src.count(chr(10), 0, off['k'])
                    out.append({'corpus': corpus, 'path': str(p),
                                'sigline': src.count(chr(10), 0, off['sig']),
                                'jline': jl, 'body': max(0, kl - jl),
                                'line': jl + 1,
                                'name': name, 'kind': kind, 'box': cls})
    return out


def snippet(path, sig_line, j_line, body_lines):
    lines = pathlib.Path(path).read_text(encoding='utf-8', errors='ignore').split(chr(10))
    lo = sig_line
    jl = j_line
    kl = j_line + body_lines
    hi = min(kl + 1, jl + SNIP_BODY)
    keep = []
    for ln in lines[lo:hi]:
        s = ln.strip()
        if not s or s.startswith('//') or s.startswith('*') or s.startswith('/*'):
            continue
        keep.append(s[:160])
    if len(keep) > 15:
        keep = keep[:14] + ['    ... (' + str(body_lines) + ' line body)']
    return keep


def cmd_sample(n, seed, out, per_corpus=None):
    fr = frame()
    rnd = random.Random(seed)
    if per_corpus:
        pick = []
        for corpus, _ in ROOTS:
            sub = sorted([u for u in fr if u['corpus'] == corpus],
                         key=lambda u: (u['path'], u['line']))
            take = min(per_corpus, len(sub))
            pick.extend(rnd.sample(sub, take))
            print(f'  {corpus}: {take} of {len(sub)} units')
    else:
        pick = rnd.sample(fr, min(n, len(fr)))
    pick.sort(key=lambda u: (u['corpus'], u['path'], u['line']))
    items = []
    for i, u in enumerate(pick, 1):
        items.append({'id': i, 'corpus': u['corpus'], 'path': u['path'],
                      'line': u['line'], 'name': u['name'], 'kind': u['kind'],
                      'code': snippet(u['path'], u['sigline'], u['jline'], u['body'])})
    doc = {'seed': seed, 'n': len(items), 'frame': len(fr),
           'mode': 'per-corpus' if per_corpus else 'pooled',
           'per_corpus': per_corpus,
           'corpora': {k: sum(1 for u in fr if u['corpus'] == k) for k, _ in ROOTS},
           'items': items}
    pathlib.Path(out).write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding='utf-8')
    print(f'sampled {len(items)} of {len(fr)} units -> {out}')
    print('corpora in sample:', {k: sum(1 for u in items if u['corpus'] == k) for k, _ in ROOTS})


def boot_ci(rows, reps=2000, seed=12345):
    """Percentile CI of the agreement rate, resampling *files* (cluster bootstrap)."""
    byfile = {}
    for r in rows:
        byfile.setdefault(r['path'], []).append(r)
    groups = list(byfile.values())
    if not groups:
        return (0.0, 1.0)
    rnd = random.Random(seed)
    vals = []
    for _ in range(reps):
        k = s = 0
        for _ in range(len(groups)):
            for r in groups[rnd.randrange(len(groups))]:
                s += 1
                k += (r['human'] == r['tool'])
        vals.append(k / s)
    vals.sort()
    return (vals[int(0.025 * reps)], vals[int(0.975 * reps) - 1])


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - m) / d, (c + m) / d)


GLOBAL_A = 0.660   # pooled A% of the v6 instrument over the three corpora


def cmd_score(sample_path, labels_path):
    doc = json.loads(pathlib.Path(sample_path).read_text(encoding='utf-8'))
    labels = {}
    for ln in pathlib.Path(labels_path).read_text(encoding='utf-8').splitlines():
        ln = ln.strip()
        if not ln or ln.startswith('#'):
            continue
        parts = ln.split(None, 2)
        labels[int(parts[0])] = (parts[1].upper(), parts[2] if len(parts) > 2 else '')
    # rebuild the key: same scanner, same files
    key = {}
    tot = {}   # corpus -> [units, box-A units], for the corrected A%
    for corpus, roots in ROOTS:
        for base in [pathlib.Path(r).resolve() for r in roots.split(',')]:
            for p in sorted(base.rglob('*')):
                if p.suffix.lower() not in cpp.EXTS or not p.is_file():
                    continue
                rel = p.relative_to(base)
                if cpp.SKIP & set(x.lower() for x in rel.parts[:-1]):
                    continue
                try:
                    raw = p.read_text(encoding='utf-8', errors='ignore')
                except OSError:
                    continue
                src = cpp.mask(cpp.strip_pp(raw))
                got, pos = [], []
                cpp.scan_region(src, False, False, got, positions=pos)
                for (cls, kind, name, _h), off in zip(got, pos):
                    key[(str(p), src.count(chr(10), 0, off['j']) + 1)] = (cls, kind, name)
                t = tot.setdefault(corpus, [0, 0])
                t[0] += len(got)
                t[1] += sum(1 for g in got if g[0] == 'A')
    rows = []
    for it in doc['items']:
        if it['id'] not in labels:
            continue
        human = labels[it['id']][0]
        box, kind, name = key[(it['path'], it['line'])]
        rows.append({'id': it['id'], 'corpus': it['corpus'], 'name': name, 'kind': kind,
                     'human': human, 'tool': box, 'note': labels[it['id']][1],
                     'path': it['path'], 'line': it['line']})
    n = len(rows)
    ok = sum(1 for r in rows if r['human'] == r['tool'])
    lo, hi = wilson(ok, n)
    fa = [r for r in rows if r['tool'] == 'A' and r['human'] != 'A']
    fc = [r for r in rows if r['tool'] == 'C' and r['human'] != 'C']
    fb = [r for r in rows if r['tool'] == 'B' and r['human'] != 'B']
    tool_a = sum(1 for r in rows if r['tool'] == 'A')
    true_a = sum(1 for r in rows if r['human'] == 'A')
    print(f'labelled {n} of {doc["n"]} sampled units')
    print(f'agreement {ok}/{n} = {100*ok/n:.1f}%  (Wilson 95%: {100*lo:.1f}-{100*hi:.1f}%)')
    blo, bhi = boot_ci(rows)
    print(f'cluster bootstrap over files 95%: {100*blo:.1f}-{100*bhi:.1f}%'
          f'  ({len({r["path"] for r in rows})} files)')
    print(f'false-A {len(fa)}/{tool_a}   false-B {len(fb)}   false-C {len(fc)}')
    print('confusion (rows human, cols tool): A/B/C')
    for h in 'ABC':
        print('  ', h, [sum(1 for r in rows if r['human'] == h and r['tool'] == t) for t in 'ABC'])
    pa = (tool_a - len(fa)) / tool_a if tool_a else 0
    print(f'A precision {100*pa:.1f}%  -> corrected global A% ~ {100*pa*GLOBAL_A:.1f}% (tool said {100*GLOBAL_A:.1f}%)')
    print(f'A prevalence in sample: tool {100*tool_a/n:.1f}%  hand {100*true_a/n:.1f}%')
    for c in sorted({r['corpus'] for r in rows}):
        sub = [r for r in rows if r['corpus'] == c]
        agree = sum(1 for r in sub if r['human'] == r['tool'])
        sa = [r for r in sub if r['tool'] == 'A']
        sfa = sum(1 for r in sa if r['human'] != 'A')
        prec = 100 * (len(sa) - sfa) / len(sa) if sa else 0
        clo, chi = boot_ci(sub)
        n_all, a_all = tot.get(c, [0, 0])
        tool_pct = 100 * a_all / n_all if n_all else 0
        print(f'  {c}: n={len(sub)} agreement {100*agree/len(sub):.1f}% (boot {100*clo:.1f}-{100*chi:.1f})'
              f'  false-A {sfa}/{len(sa)}  A precision {prec:.1f}%  |'
              f' corpus A% {tool_pct:.1f} -> corrected {prec / 100 * tool_pct:.1f}%')
        for h in 'ABC':
            print('      ', h, [sum(1 for r in sub if r['human'] == h and r['tool'] == t) for t in 'ABC'])
    for r in fa + fc + fb:
        print(f"  miss [{r['id']:3d}] {r['tool']}->{r['human']} {r['name']} {r['path'].split(chr(92))[-1]}:{r['line']} {r['note']}")


def cmd_show(sample_path, a, b):
    doc = json.loads(pathlib.Path(sample_path).read_text(encoding='utf-8'))
    for it in doc['items']:
        if a <= it['id'] <= b:
            print(f"[{it['id']}] {it['corpus']} {it['kind']} {it['name']}  ({it['path'].split(chr(92))[-1]}:{it['line']})")
            for ln in it['code']:
                print('   ' + ln)
            print()


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    cmd = argv[1]
    if cmd == 'sample':
        opts = dict(zip(argv[2::2], argv[3::2]))
        per = opts.get('--per-corpus')
        cmd_sample(int(opts.get('--n', 100)), int(opts.get('--seed', 20261206)),
                   opts.get('--out', 'research/audit-100.json'),
                   int(per) if per else None)
        return 0
    if cmd == 'score':
        cmd_score(argv[2], argv[3])
        return 0
    if cmd == 'show':
        cmd_show(argv[2], int(argv[3]), int(argv[4]))
        return 0
    print(__doc__)
    return 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
