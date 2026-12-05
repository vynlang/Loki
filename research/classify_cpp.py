#!/usr/bin/env python3
"""A/B/C box classification over real C++ sources.

Box A  (checked):        values, owner handles (unique_ptr), parameter views.
Box B  (declared graph): shared_ptr/weak_ptr, std::function, lambdas capturing this,
                         reference members, span/string_view members.
Box C  (unchecked):      raw pointers, manual allocation, extern "C", union,
                         reinterpret_cast, mem*().

Heuristics over masked source text. Coarse by design: no C++ frontend, no deps.
A type's box comes from its member declarations, not from what one of its method
bodies does (v5); method bodies are classified on their own.
Read METRICS.md before quoting any number from here.
"""
import json, re, sys, pathlib

EXTS = {'.h', '.hpp', '.hh', '.hxx', '.cpp', '.cc', '.cxx', '.loki'}
SKIP = {'.git', 'build', 'out', 'third_party', '3rdparty', 'thirdparty', 'node_modules', '.vs',
        'cmake-build-debug', 'external', 'deps', 'dependencies', 'vendor', 'v8', 'samples',
        'generated', 'gen', 'test', 'tests', 'bench', 'benchmark'}

END = chr(36)
QS = chr(34)
AP = chr(39)

TAIL_TYPE = re.compile(r'(?:^|[^A-Za-z0-9_])(?:struct|class|union)\s+([A-Za-z_]\w*)\s*(?:final\s*)?'
                       r'(?::[^;{()]*)?' + END, re.S)
TAIL_FUNC = re.compile(r'([A-Za-z_~][\w:~]*)\s*\([^;{}]*\)\s*'
                       r'(?:const|noexcept(?:\s*\([^)]*\))?|override|final|volatile|mutable|'
                       r'throw\s*\([^)]*\)|->\s*[^;{}]*|:[^;{}()]*(?:\([^()]*\))?|\s)*' + END, re.S)
CTRL = {'if', 'for', 'while', 'switch', 'catch', 'return', 'sizeof', 'decltype', 'alignof'}

B_RULES = [
    ('shared_ptr', re.compile(r'\bshared_ptr\b')),
    ('weak_ptr', re.compile(r'\bweak_ptr\b')),
    ('std_function', re.compile(r'\b(?:std::)?function\s*<')),
    ('lambda_capture_this', re.compile(r'\[[^\]\n]*\b(?:this|=|&)\b[^\]\n]*\]\s*\(')),
    ('ref_member', re.compile(r'^[ \t]*(?:const\s+)?[A-Za-z_][\w:<>]*\s*&\s*[A-Za-z_]\w*\s*;', re.M)),
    ('view_member', re.compile(r'^[ \t]*(?:std::)?(?:span|string_view|basic_string_view)\s*<', re.M)),
    ('funcptr_member', re.compile(r'[\w>]\s*\(\s*\*\s*[A-Za-z_]\w*\s*\)\s*\(')),
    ('foreign_handle', re.compile(r'\bv8::(?:Local|MaybeLocal)\s*<')),
    ('foreign_handle', re.compile(r'\bforeign\s*<')),
]
C_RULES = [
    ('raw_pointer', re.compile(r'(?<![A-Za-z0-9_])(?!return\b|delete\b|new\b|throw\b|case\b|sizeof\b|'
                               r'else\b|do\b|co_return\b)[A-Za-z_]\w*[\w:<>]*\s*\*+\s*[A-Za-z_]\w*\s*[=;),\]]')),
    ('free_store', re.compile(r'\b(?:new|delete)\b')),
    ('posix_ffi', re.compile(r'\bpthread_\w+|(?<![\w:])::(?:open|close|read|write|fstat|lstat|stat|ioctl|mmap|munmap|'
                             r'fcntl|socket|pipe)\s*\(')),
    ('extern_C', re.compile(r'extern\s*"C"')),
    ('manual_alloc', re.compile(r'\b(?:malloc|calloc|realloc|free)\s*\(')),
    ('void_ptr', re.compile(r'\bvoid\s*\*\s*[A-Za-z_]\w*')),
    ('reinterpret_cast', re.compile(r'\breinterpret_cast\s*<')),
    ('union', re.compile(r'\bunion\s+[A-Za-z_]')),
    ('mem_ops', re.compile(r'\bmem(?:cpy|move|set|cmp)\s*\(')),
    ('unsafe', re.compile(r'\bunsafe\s*\{')),
    ('thread_sync', re.compile(r'\b(?:std::)?(?:recursive_mutex|shared_mutex|mutex|lock_guard|unique_lock|'
                               r'scoped_lock|condition_variable|atomic|thread)\b')),
    ('gc_scope', re.compile(r'\b(?:HandleScope|EscapableHandleScope|SealHandleScope|TryCatch|Locker)\b')),
    ('ffi_v8', re.compile(r'\bv8::(?:Function|Property)CallbackInfo\b|\bGetReturnValue\s*\(\s*\)')),
    ('thread_sync', re.compile(r'\b(?:Fast|RW|Recursive)?Mutex\b|\bScoped(?:Read|Write|Upgrade)?Lock\b|'
                               r'\bSemaphore\b|\bsigaction\b')),
]

LEX = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:[^"\\\n]|\\.)*"|' + AP + r'(?:[^' + AP + r'\\\n]|\\.)*' + AP)

def _blank(m):
    return '\n' * m.group(0).count('\n') or ' '

def mask(text):
    return LEX.sub(_blank, text)

def close_brace(s, i):
    depth, n = 0, len(s)
    while i < n:
        if s[i] == '{':
            depth += 1
        elif s[i] == '}':
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1

def blank_blocks(s):
    """Drop brace contents, keep the text before each '{' (i.e. signatures)."""
    out, i = [], 0
    while True:
        j = s.find('{', i)
        if j < 0:
            out.append(s[i:])
            break
        k = close_brace(s, j)
        if k < 0:
            out.append(s[i:])
            break
        out.append(s[i:j])
        i = k + 1
    return ''.join(out)


REF_RET = re.compile(r'(?:&\s*[A-Za-z_]\w*\s*\(|->\s*[^;{}]*&\s*$|&\s*$)')


def strip_pp(text):
    out, cont = [], False
    for ln in text.split('\n'):
        s = ln.strip()
        if cont or s.startswith('#'):
            cont = ln.rstrip().endswith(chr(92))
            out.append('')
            continue
        out.append(ln)
    return '\n'.join(out)


def hits_of(rules, text):
    return [name for name, rx in rules if rx.search(text)]

def sig_of(tail):
    cut = max(tail.rfind(';'), tail.rfind('}'))
    return tail[cut + 1:].strip()


def scan_region(src, inherited_b, inherited_c, out, depth=0, positions=None, base=0):
    i = 0
    while depth < 8:
        j = src.find('{', i)
        if j < 0:
            return
        k = close_brace(src, j)
        if k < 0:
            return
        body = src[j + 1:k]
        tail = src[max(0, j - 320):j].rstrip()
        i = k + 1
        sig = sig_of(tail)
        text = sig + '\n' + body
        tm = TAIL_TYPE.search(tail)
        if tm:
            # A type's box comes from its declarations, not from what its
            # method bodies do: `unsafe` inside one method is that method's
            # business, not its siblings'.
            decl = sig + '\n' + blank_blocks(body)
            tb, tc = hits_of(B_RULES, decl), hits_of(C_RULES, decl)
            cls = 'C' if (tc or inherited_c) else ('B' if (tb or inherited_b) else 'A')
            out.append((cls, 'type', tm.group(1), tc + tb))
            if positions is not None:
                positions.append({'sig': base + max(0, j - 320) + max(tail.rfind(';'), tail.rfind('}')) + 1,
                                  'j': base + j, 'k': base + k})
            scan_region(body, inherited_b or bool(tb), inherited_c or bool(tc), out, depth + 1,
                        positions=positions, base=base + j + 1)
            continue
        fm = TAIL_FUNC.search(tail)
        if fm and fm.group(1).split('::')[-1].lstrip('~') not in CTRL:
            b, c = hits_of(B_RULES, text), hits_of(C_RULES, text)
            # The signature is a boundary of its own: a raw pointer or an alias
            # leaving or entering the call counts even when the body is empty.
            head, params = (sig.split('(', 1) + [''])[:2]
            if re.search(r'\*\s*[A-Za-z_~][\w:]*\s*$', head) or \
               re.search(r'\*\s*[,)]', '(' + params):
                c = c + ['ptr_boundary']
            if REF_RET.search(sig) or re.search(r'&\s*[A-Za-z_~][\w:]*\s*$', head):
                b = b + ['ref_return']
            cls = 'C' if (c or inherited_c) else ('B' if (b or inherited_b) else 'A')
            out.append((cls, 'func', fm.group(1), c + b))
            if positions is not None:
                positions.append({'sig': base + max(0, j - 320) + max(tail.rfind(';'), tail.rfind('}')) + 1,
                                  'j': base + j, 'k': base + k})
            continue
        scan_region(body, inherited_b, inherited_c, out, depth + 1, positions=positions, base=base + j + 1)

def scan_repo(root):
    roots = [pathlib.Path(r).resolve() for r in str(root).split(',')]
    tally = {'A': 0, 'B': 0, 'C': 0}
    mods, feats, files, units_n = {}, {}, 0, 0
    for base in roots:
        for p in sorted(base.rglob('*')):
            if p.suffix.lower() not in EXTS or not p.is_file():
                continue
            rel = p.relative_to(base)
            if SKIP & set(x.lower() for x in rel.parts[:-1]):
                continue
            try:
                src = mask(strip_pp(p.read_text(encoding='utf-8', errors='ignore')))
            except OSError:
                continue
            files += 1
            got = []
            scan_region(src, False, False, got)
            mod = rel.parts[0] if len(rel.parts) > 1 else '.'
            md = mods.setdefault(mod, {'A': 0, 'B': 0, 'C': 0})
            for cls, kind, name, hs in got:
                tally[cls] += 1
                md[cls] += 1
                units_n += 1
                for h in hs:
                    feats[h] = feats.get(h, 0) + 1
    total = sum(tally.values()) or 1
    return {'root': '+'.join(b.name for b in roots), 'files': files, 'units': units_n, 'tally': tally,
            'A_pct': round(100 * tally['A'] / total, 1),
            'modules': {k: dict(v, n=sum(v.values()),
                                a_pct=round(100 * v['A'] / (sum(v.values()) or 1), 1))
                        for k, v in sorted(mods.items(), key=lambda kv: -sum(kv[1].values()))},
            'features': dict(sorted(feats.items(), key=lambda kv: -kv[1]))}

FIX_HDR = re.compile(r'^//@\s*([\w-]+):[ \t]*([^\n]*)', re.M)


def fixture_result(path):
    raw = path.read_text(encoding='utf-8', errors='ignore')
    hdr = {k.lower(): v.strip() for k, v in FIX_HDR.findall(raw)}
    got = []
    scan_region(mask(raw), False, False, got)
    box = 'C' if any(c == 'C' for c, _k, _n, _h in got) else ('B' if any(c == 'B' for c, _k, _n, _h in got) else 'A')
    fired = sorted({h for _c, _k, _n, hs in got for h in hs})
    return {'file': path.name, 'box': box, 'units': len(got), 'fired': fired,
            'want_box': hdr.get('expect-box', '?'), 'expect': hdr.get('expect', '?'),
            'error': hdr.get('expect-error', '')}


def run_fixtures(root):
    files = sorted(pathlib.Path(root).rglob('*.loki'))
    print(f'{"fixture":26} {"expect":7} {"want":4} {"got":3} {"units":5} {"match":8} fired / expect-error')
    bad = 0
    for f in files:
        r = fixture_result(f)
        ok = r['want_box'] == r['box']
        bad += 0 if ok else 1
        extra = ', '.join(r['fired']) or '-'
        if r['error']:
            extra += '  |  ' + r['error']
        print(f"{r['file']:26} {r['expect'][:7]:7} {r['want_box']:4} {r['box']:3} {r['units']:<5} "
              f"{'OK' if ok else 'MISMATCH':8} {extra}")
    print(f'fixtures={len(files)} box-match={len(files) - bad} mismatch={bad}')
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    args = sys.argv[1:]
    if args and args[0] == '--fixtures':
        sys.exit(run_fixtures(args[1] if len(args) > 1 else 'fixtures/borrow'))
    for root in args:
        print(json.dumps(scan_repo(root), ensure_ascii=False, indent=2))