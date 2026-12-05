#!/usr/bin/env python3
"""First-pass A/B/C classification of code units in the Vyn docs.

Box A (checked): value / parameter view / owner (unique_ptr).
Box B (declared graph): shared_ptr, stored views, stored reference members.
Box C (unsafe / interop): raw pointers, unsafe blocks, extern "C", manual alloc.

Heuristic and deliberately coarse. It measures the *documented* corpus, which its
authors wrote knowing the rules. Treat the result as an upper bound.
"""
import re, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
C_T = [r'\bunsafe\s*\{', r'\bextern\s*"C"', r'[\w>\]]\*\s*[A-Za-z_]\w*\s*[=;,)]',
       r'\balloc\s*\(', r'\bvoid\s*\*\s*[A-Za-z_]\w*', r'\bfree\s*\(', r'\bmalloc\s*\(', r'\breinterpret_cast',
       r'\b(?:std::)?(?:recursive_mutex|shared_mutex|mutex|lock_guard|unique_lock|scoped_lock|'
       r'condition_variable|atomic|thread)\b',
       r'\b(?:HandleScope|EscapableHandleScope|SealHandleScope|TryCatch|Locker)\b',
       r'\bv8::(?:Function|Property)CallbackInfo\b|\bGetReturnValue\s*\(\s*\)',
       r'\b(?:Fast|RW|Recursive)?Mutex\b|\bScoped(?:Read|Write|Upgrade)?Lock\b|\bSemaphore\b']
B_T = [r'&\s*\w+\s*\([^;{}]*\)[^;{}]*\{[\s\S]{0,400}?\breturn\s+[m_]', r'\bshared_ptr\b', r'\bstd::function\b', r'=\s*\[[^\]]*\bthis\b', r'\bweak_ptr\b', r'\bintrusive\b',
       r'[\w>]\s*\(\s*\*\s*[A-Za-z_]\w*\s*\)\s*\(', r'\bv8::(?:Local|MaybeLocal)\s*<', r'\bforeign\s*<']
FIELD_VIEW = r'^\s*(?:vyn::)?(?:span|string_view|slice)\s*<'
FENCE = re.compile(r'^\x60\x60\x60(\w*)\n(.*?)^\x60\x60\x60', re.M | re.S)
TYPE_RE = re.compile(r'^\s*(?:template\s*<[^>]*>\s*)?(struct|class|union)\b')
FUNC_RE = re.compile(r'\b[A-Za-z_]\w*\s*\([^;{}]*\)\s*(?:const)?\s*(?:override)?\s*\{')
SKIP_RE = re.compile(r'^\s*(using|namespace|enum|if|for|while|switch)\b')

def top_units(body):
    units, cur, depth = [], [], 0
    for ln in body.split('\n'):
        cur.append(ln)
        depth += ln.count('{') - ln.count('}')
        if depth <= 0 and ''.join(cur).strip():
            units.append('\n'.join(cur)); cur, depth = [], 0
    if ''.join(cur).strip():
        units.append('\n'.join(cur))
    return units

def classify(u):
    if any(re.search(p, u, re.M) for p in C_T):
        return 'C'
    if any(re.search(p, u, re.M) for p in B_T) or re.search(FIELD_VIEW, u, re.M):
        return 'B'
    return 'A'

def main():
    by_file = (len(sys.argv) > 1 and sys.argv[1] == '--by-file')
    tally = {'A': 0, 'B': 0, 'C': 0}
    units = 0
    per_file = {}
    files = sorted(ROOT.glob('docs/**/*.md')) + sorted(ROOT.glob('spec/*.md'))
    for f in files:
        text = f.read_text(encoding='utf-8')
        for _lang, body in FENCE.findall(text):
            for u in top_units(body):
                typed = bool(TYPE_RE.match(u))
                is_func = bool(FUNC_RE.search(u)) and not SKIP_RE.match(u)
                if not (typed or is_func):
                    continue
                cls = classify(u)
                n = max(1, len(FUNC_RE.findall(u))) if typed else 1
                tally[cls] += n
                units += 1
                key = f'{cls}  {f.relative_to(ROOT)}'
                per_file[key] = per_file.get(key, 0) + n
    total = sum(tally.values())
    print(f'files={len(files)} units={units} funcs={total}')
    print(f'A={tally["A"]} B={tally["B"]} C={tally["C"]}')
    if total:
        print(f'A%={100 * tally["A"] / total:.1f}')
    if by_file:
        for k in sorted(per_file):
            print(f'  {k}  x{per_file[k]}')
    return 0

if __name__ == '__main__':
    sys.exit(main())