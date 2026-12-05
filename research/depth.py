import sys, pathlib
sys.path.insert(0, 'research')
import classify_cpp as c

root = pathlib.Path(sys.argv[1])
dirs = {}
for p in root.rglob('*'):
    if p.suffix.lower() not in c.EXTS or not p.is_file():
        continue
    rel = p.relative_to(root)
    if {x.lower() for x in rel.parts[:-1]} & c.SKIP:
        continue
    key = '/'.join(rel.parts[:3]) if len(rel.parts) > 3 else '/'.join(rel.parts[:-1])
    src = c.mask(p.read_text(encoding='utf-8', errors='ignore'))
    got = []
    c.scan_region(src, False, False, got)
    d = dirs.setdefault(key, {'A': 0, 'B': 0, 'C': 0})
    for cls, k, n, h in got:
        d[cls] += 1
for k, v in sorted(dirs.items(), key=lambda kv: -sum(kv[1].values()))[:18]:
    n = sum(v.values())
    print('%-46s n=%-6d A=%-6d C=%-5d A%%=%5.1f' % (k, n, v['A'], v['C'], 100.0 * v['A'] / n))
