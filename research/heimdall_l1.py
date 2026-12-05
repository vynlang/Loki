#!/usr/bin/env python3
"""Heimdall L1: place extraction, loan, and the first two real diagnostics.

Scope, stated up front:
  L0120  two overlapping borrow declarations, at least one mutable
  L0150  foreign handle passed to an unknown callee (leaves its scope token)

Not modeled here (deliberately, see METRICS M2):
  - call sites never create a conflicting loan: passing this / a field / an element
    into a call is a reborrow (DESIGN R3, R6). So L1 cannot reject v.push(v[0]).
  - regions are lexical, not point sets. NLL-lite is L2.
  - move, drop, templated dispatch are not checked.
"""
import sys, pathlib

KEYWORDS = {'struct', 'class', 'virtual', 'override', 'const', 'mutable', 'return', 'this',
            'union', 'public', 'private', 'protected', 'final'}

TOK = None  # built lazily to keep the regex readable


def lex(src):
    import re
    pat = re.compile(r'''
        (?P<nl>\n)
      | (?P<ws>[ \t\r]+)
      | (?P<lc>//[^\n]*)
      | (?P<bc>/\*.*?\*/)
      | (?P<ident>[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)
      | (?P<num>\d[\w.]*)
      | (?P<str>"(?:[^"\\\n]|\\.)*")
      | (?P<punct>::|->|\+\+|--|==|!=|<=|>=|&&|\|\||[{}()\[\];,.:&*=<>\-+!/%^|?~])
    ''', re.X | re.S)
    toks, i, line, col = [], 0, 1, 1
    while i < len(src):
        m = pat.match(src, i)
        if not m:
            raise SyntaxError(f'lex: unexpected char {src[i]!r} at {line}:{col}')
        text = m.group(0)
        kind = m.lastgroup
        if kind == 'nl':
            line += 1; col = 1
        elif kind in ('ws', 'lc'):
            col += len(text)
        elif kind == 'bc':
            line += text.count('\n')
            col = (col + len(text)) if '\n' not in text else len(text.rsplit('\n', 1)[-1]) + 1
        elif kind in ('ident', 'num', 'str', 'punct'):
            toks.append({'k': kind, 't': text, 'line': line, 'col': col})
            col += len(text)
        i = m.end()
    toks.append({'k': 'eof', 't': '', 'line': line, 'col': col})
    return toks


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, toks):
        self.t = toks
        self.i = 0

    def peek(self, k=0):
        return self.t[min(self.i + k, len(self.t) - 1)]

    def at(self, text):
        return self.peek()['t'] == text

    def eat(self, text=None):
        tok = self.peek()
        if text is not None and tok['t'] != text:
            raise ParseError(f'expected {text!r} at {tok["line"]}:{tok["col"]}, got {tok["t"]!r}')
        self.i += 1
        return tok

    def skip(self, *texts):
        while self.peek()['t'] in texts:
            self.i += 1

    def parse_program(self):
        decls = []
        while self.peek()['k'] != 'eof':
            decls.append(self.parse_decl())
        return decls

    def parse_decl(self):
        self.skip('virtual', 'const', 'final')
        if self.at('struct') or self.at('class'):
            return self.parse_struct()
        return self.parse_func()

    def parse_struct(self):
        self.eat()
        name = self.eat()['t']
        base = None
        if self.at(':'):
            self.eat()
            base = self.parse_type()
        self.eat('{')
        members = []
        while not self.at('}'):
            members.append(self.parse_member())
        self.eat('}')
        if self.at(';'):
            self.eat()
        return {'k': 'struct', 'name': name, 'base': base, 'members': members}

    def parse_member(self):
        self.skip('virtual', 'const', 'final', 'public', 'private', 'protected')
        ty = self.parse_type()
        if self.at('(') and self.peek(1)['t'] == '*':
            self.eat('('); self.eat('*')
            nm = self.eat()
            self.eat(')')
            self.eat('(')
            self.parse_params()
            self.eat(')')
            self.eat(';')
            return {'k': 'funcptr', 'name': nm['t'], 'type': ty, 'line': nm['line'],
                    'col': nm['col']}
        name_tok = self.eat()
        if self.at('('):
            self.eat('(')
            params = self.parse_params()
            self.eat(')')
            self.skip('const', 'override', 'noexcept')
            body = None
            if self.at('{'):
                body = self.parse_block()
            else:
                self.eat(';')
            return {'k': 'method', 'name': name_tok['t'], 'type': ty, 'params': params,
                    'body': body, 'line': name_tok['line'], 'col': name_tok['col']}
        self.eat(';')
        return {'k': 'field', 'name': name_tok['t'], 'type': ty, 'line': name_tok['line'],
                'col': name_tok['col']}

    def parse_func(self):
        ty = self.parse_type()
        name_tok = self.eat()
        self.eat('(')
        params = self.parse_params()
        self.eat(')')
        self.skip('const', 'override', 'noexcept')
        body = self.parse_block()
        return {'k': 'func', 'name': name_tok['t'], 'type': ty, 'params': params,
                'body': body, 'line': name_tok['line'], 'col': name_tok['col']}

    def parse_type(self):
        parts = [self.eat()['t']]
        while self.at('::'):
            self.eat()
            parts.append(self.eat()['t'])
        s = '::'.join(parts)
        if self.at('<'):
            depth = 0
            out = []
            while True:
                tok = self.eat()
                out.append(tok['t'])
                if tok['t'] == '<':
                    depth += 1
                elif tok['t'] == '>':
                    depth -= 1
                    if depth == 0:
                        break
            s += ''.join(out)
        while self.peek()['t'] in ('&', '*') and self.classify_ref():
            s += self.eat()['t']
        return s

    def classify_ref(self):
        nxt = self.peek(1)
        return nxt['k'] in ('ident', 'eof') or nxt['t'] in (')', ',', ';', '>', '=')

    def parse_params(self):
        params = []
        if self.at(')'):
            return params
        while True:
            self.skip('const')
            ty = self.parse_type()
            name = self.eat()['t'] if self.peek()['k'] == 'ident' else f'_arg{len(params)}'
            params.append({'type': ty, 'name': name})
            if self.at(','):
                self.eat()
                continue
            break
        return params

    def parse_block(self):
        self.eat('{')
        stmts = []
        while not self.at('}'):
            stmts.append(self.parse_stmt())
        self.eat('}')
        return stmts

    def skip_parens(self):
        self.eat('(')
        depth = 1
        while depth:
            tok = self.eat()
            if tok['t'] == '(':
                depth += 1
            elif tok['t'] == ')':
                depth -= 1

    def parse_stmt(self):
        tok = self.peek()
        if tok['t'] in ('if', 'while', 'switch'):
            self.eat()
            self.skip_parens()
            then = self.parse_stmt()
            els = None
            if self.at('else'):
                self.eat()
                els = self.parse_stmt()
            return {'k': 'if', 'then': then, 'els': els, 'line': tok['line'], 'col': tok['col']}
        if tok['t'] == 'for':
            self.eat()
            self.skip_parens()
            return {'k': 'loop', 'body': self.parse_stmt(), 'line': tok['line'], 'col': tok['col']}
        if tok['t'] == 'unsafe':
            self.eat()
            return {'k': 'unsafe', 'body': self.parse_block(), 'line': tok['line'], 'col': tok['col']}
        if tok['t'] == 'return':
            self.eat()
            e = None if self.at(';') else self.parse_expr()
            self.eat(';')
            return {'k': 'return', 'e': e, 'line': tok['line'], 'col': tok['col']}
        if tok['t'] == '{':
            return {'k': 'block', 'body': self.parse_block(), 'line': tok['line'], 'col': tok['col']}
        if self.try_vardecl():
            return self._vardecl(tok)
        e = self.parse_expr()
        if self.at('='):
            self.eat()
            rhs = self.parse_expr()
            self.eat(';')
            return {'k': 'assign', 'lhs': e, 'rhs': rhs, 'line': tok['line'], 'col': tok['col']}
        self.eat(';')
        return {'k': 'expr', 'e': e, 'line': tok['line'], 'col': tok['col']}

    def try_vardecl(self):
        save = self.i
        try:
            self.parse_type()
            if self.peek()['k'] == 'ident' and self.peek(1)['t'] in ('=', ';', '{', '(', ','):
                return True
        except (ParseError, IndexError):
            pass
        finally:
            self.i = save
        return False

    def _vardecl(self, tok):
        ty = self.parse_type()
        name = self.eat()['t']
        init = None
        if self.at('='):
            self.eat()
            init = self.parse_expr()
        self.eat(';')
        return {'k': 'vardecl', 'type': ty, 'name': name, 'init': init,
                'line': tok['line'], 'col': tok['col']}

    OPS = ('+', '-', '*', '/', '%', '==', '!=', '<', '>', '<=', '>=', '&&', '||')

    def parse_expr(self):
        return self.parse_bin()
    def parse_bin(self):
        e = self.parse_postfix()
        while self.peek()['t'] in self.OPS:
            op = self.eat()
            rhs = self.parse_postfix()
            e = {'k': 'bin', 'op': op['t'], 'l': e, 'r': rhs,
                 'line': e['line'], 'col': e['col']}
        return e

    def parse_postfix(self):
        e = self.parse_unary()
        while True:
            if self.at('.'):
                self.eat()
                f = self.eat()
                e = {'k': 'field', 'base': e, 'name': f['t'], 'line': f['line'], 'col': f['col']}
            elif self.at('['):
                self.eat()
                idx = self.parse_expr()
                self.eat(']')
                e = {'k': 'index', 'base': e, 'idx': idx, 'line': e['line'], 'col': e['col']}
            elif self.at('('):
                self.eat()
                args = []
                if not self.at(')'):
                    while True:
                        args.append(self.parse_expr())
                        if self.at(','):
                            self.eat(); continue
                        break
                self.eat(')')
                e = {'k': 'call', 'fn': e, 'args': args, 'line': e['line'], 'col': e['col']}
            else:
                return e

    def parse_unary(self):
        tok = self.peek()
        if tok['t'] in ('&', '*', '!', '-'):
            self.eat()
            return {'k': 'unary', 'op': tok['t'], 'e': self.parse_unary(),
                    'line': tok['line'], 'col': tok['col']}
        return self.parse_primary()

    def parse_primary(self):
        tok = self.eat()
        if tok['t'] == '(':
            e = self.parse_expr()
            self.eat(')')
            return e
        if tok['t'] == 'this':
            return {'k': 'this', 'line': tok['line'], 'col': tok['col']}
        if tok['k'] in ('ident', 'num', 'str'):
            return {'k': 'ident', 'name': tok['t'], 'line': tok['line'], 'col': tok['col']}
        raise ParseError(f'unexpected {tok["t"]!r} at {tok["line"]}:{tok["col"]}')


# ---- places -------------------------------------------------------------

def place_of(e):
    """Place := (root_kind, root_name, segs). None when the expression is not a place."""
    if e is None:
        return None
    k = e['k']
    if k == 'ident':
        return ('local', e['name'], ())
    if k == 'this':
        return ('this', 'this', ())
    if k == 'field':
        base = place_of(e['base'])
        return None if base is None else (base[0], base[1], base[2] + ('.' + e['name'],))
    if k == 'index':
        base = place_of(e['base'])
        return None if base is None else (base[0], base[1], base[2] + ('[..]',))
    if k == 'unary' and e['op'] == '*':
        base = place_of(e['e'])
        return None if base is None else (base[0], base[1], base[2] + ('*',))
    if k == 'unary' and e['op'] == '&':
        return place_of(e['e'])
    return None


def overlap(a, b):
    if a is None or b is None or (a[0], a[1]) != (b[0], b[1]):
        return False
    n = min(len(a[2]), len(b[2]))
    return a[2][:n] == b[2][:n]


def strict_inner(a, b):
    """True when place a is strictly inside place b."""
    if a is None or b is None or (a[0], a[1]) != (b[0], b[1]):
        return False
    return len(a[2]) > len(b[2]) and a[2][:len(b[2])] == b[2]


def render(p):
    if p is None:
        return '<temp>'
    root = p[1]
    return root + ''.join(p[2])


# ---- checker ------------------------------------------------------------

def is_ref(t):
    return t.endswith('&') or t.endswith('*')


def is_mut_ref(t):
    return t.endswith('&') and not t.startswith('const ')


def is_handle(t):
    t = t.strip()
    return t.startswith('v8::Local<') or t.startswith('foreign<') or t.startswith('MaybeLocal<')


class Checker:
    def __init__(self, prog):
        self.prog = prog
        self.diags = []
        self.known = set()

    def collect(self):
        for d in self.prog:
            if d['k'] == 'func':
                self.known.add(d['name'])
            elif d['k'] == 'struct':
                for m in d['members']:
                    if m['k'] in ('method', 'funcptr'):
                        self.known.add(m['name'])

    def diag(self, code, line, col, msg, note=None):
        self.diags.append({'code': code, 'line': line, 'col': col, 'msg': msg, 'note': note})

    def run(self):
        self.collect()
        for d in self.prog:
            if d['k'] == 'struct':
                for m in d['members']:
                    if m['k'] == 'method' and m['body'] is not None:
                        self.check_func(m, self_place=('this', d['name'], ()))
            elif d['k'] == 'func':
                self.check_func(d, self_place=None)
        return self.diags

    def check_func(self, fn, self_place):
        self.env = {}
        self.loans = []
        self.moved = {}
        if self_place is not None:
            self.loans.append({'place': self_place, 'mut': 'const' not in fn['type'],
                               'kind': 'this', 'line': fn['line'], 'col': fn['col']})
        for p in fn['params']:
            self.env[p['name']] = {'type': p['type'], 'ref': is_ref(p['type']),
                                   'handle': is_handle(p['type'])}
            if is_ref(p['type']):
                self.loans.append({'place': ('local', p['name'], ()), 'mut': is_mut_ref(p['type']),
                                   'kind': 'param', 'line': fn['line'], 'col': fn['col']})
        self.walk_stmts(fn['body'])

    def walk_stmts(self, stmts):
        for st in stmts:
            self.walk_stmt(st)

    def walk_stmt(self, st):
        k = st['k']
        if k == 'block':
            self.walk_stmts(st['body'])
        elif k == 'loop':
            self.walk_stmt(st['body'])
        elif k == 'if':
            self.walk_stmt(st['then'])
            if st['els'] is not None:
                self.walk_stmt(st['els'])
        elif k == 'unsafe':
            return  # box C: L1 makes no claim inside unsafe
        elif k == 'vardecl':
            self.walk_expr(st['init'])
            ty = st['type']
            self.env[st['name']] = {'type': ty, 'ref': is_ref(ty), 'handle': is_handle(ty)}
            if is_ref(ty):
                target = place_of(st['init'])
                if target is not None:
                    self.add_loan(st, target, is_mut_ref(ty))
        elif k == 'assign':
            self.walk_expr(st['rhs'])
            p = place_of(st['lhs'])
            if p is not None and not p[2]:
                self.moved.pop(p[1], None)
        elif k == 'expr':
            self.walk_expr(st['e'])
        elif k == 'return':
            self.walk_expr(st['e'])
            if st['e'] is not None and st['e']['k'] == 'ident':
                v = self.env.get(st['e']['name'])
                if v and v.get('handle'):
                    self.diag('L0150', st['line'], st['col'],
                              f"handle '{st['e']['name']}' thoát khỏi scope token")

    def mark_moved(self, e, place):
        # moving a field moves the whole object: C++ leaves the source in a valid-but-unspecified
        # state, and Vyn decides that state is 'uninitialized' (DESIGN 5.2).
        root = place[1]
        if root in self.moved:
            at = self.moved[root]
            self.diag('L0101', e['line'], e['col'],
                      f"use of moved-out place '{render(place)}'",
                      note=f"moved at {at[0]}:{at[1]}")
        else:
            self.moved[root] = (e['line'], e['col'])

    def check_read(self, e):
        p = place_of(e)
        if p is None:
            return False
        at = self.moved.get(p[1])
        if at is None:
            return False
        self.diag('L0101', e['line'], e['col'],
                  f"use of moved-out place '{render(p)}'",
                  note=f"moved at {at[0]}:{at[1]}")
        return True

    def add_loan(self, st, target, mut):
        for old in self.loans:
            if not overlap(old['place'], target):
                continue
            if strict_inner(target, old['place']) or strict_inner(old['place'], target):
                continue  # reborrow of a part: R3
            if mut or old['mut']:
                why = 'hai mutable borrow' if (mut and old['mut']) else 'borrow chồng place'
                self.diag('L0120', st['line'], st['col'],
                          f"cannot borrow '{render(target)}' as "
                          f"{'mutable' if mut else 'shared'}: {why}",
                          note=f"previous borrow of '{render(old['place'])}' at "
                               f"{old['line']}:{old['col']}")
                return
        self.loans.append({'place': target, 'mut': mut, 'kind': 'borrow',
                           'line': st['line'], 'col': st['col']})

    def walk_expr(self, e):
        if e is None:
            return
        k = e['k']
        if k in ('ident', 'field', 'index') and self.check_read(e):
            return
        if k == 'call':
            callee = e['fn']
            name = callee['name'] if callee['k'] == 'ident' else None
            if name in ('move', 'std::move'):
                for a in e['args']:
                    p = place_of(a)
                    if p is not None:
                        self.mark_moved(e, p)
                return
            self.walk_expr(callee)
            for a in e['args']:
                self.walk_expr(a)
            if name is not None and name not in self.known:
                for a in e['args']:
                    if a['k'] == 'ident':
                        v = self.env.get(a['name'])
                        if v and v.get('handle'):
                            self.diag('L0150', e['line'], e['col'],
                                      f"handle '{a['name']}' truyền vào '{name}' không rõ effect; "
                                      f"có thể thoát scope token")
        elif k in ('field', 'index'):
            self.walk_expr(e['base'])
            if k == 'index':
                self.walk_expr(e['idx'])
        elif k == 'unary':
            self.walk_expr(e['e'])
        elif k == 'bin':
            self.walk_expr(e['l'])
            self.walk_expr(e['r'])


def check_source(src):
    prog = Parser(lex(src)).parse_program()
    return Checker(prog).run()


# ---- fixture runner -----------------------------------------------------

sys.path.insert(0, str(pathlib.Path(__file__).parent))
try:
    import classify_cpp as classify
except Exception:  # noqa: BLE001 - box check is optional, rule check is not
    classify = None


def read_expect(path):
    import re
    hdr = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        m = re.match(r'^//@\s*([\w-]+):[ \t]*(.*?)\s*$', line)
        if m:
            hdr[m.group(1).lower()] = m.group(2)
    return hdr


def parse_expect_error(s):
    import re
    m = re.match(r'^(L\d+)\s*@\s*(\d+):(\d+)', s or '')
    if not m:
        return None
    return m.group(1), int(m.group(2)), int(m.group(3))


def run_fixtures(root, style=True):
    files = sorted(pathlib.Path(root).rglob('*.loki'))
    if style:
        print(f'{"fixture":22} {"box":7} {"expect-error":16} {"got":22} verdict')
    fails = []
    for f in files:
        hdr = read_expect(f)
        want_box = hdr.get('expect-box', '?')
        want_err = parse_expect_error(hdr.get('expect-error'))
        try:
            diags = check_source(f.read_text(encoding='utf-8'))
        except Exception as exc:  # noqa: BLE001 - a parse failure is a result
            diags = [{'code': 'PARSE', 'line': 0, 'col': 0, 'msg': str(exc), 'note': None}]
        got = diags[0] if diags else None
        got_box = '?'
        if classify is not None:
            got_box = classify.fixture_result(f)['box']
        ok = (got_box == want_box)
        if want_err is None:
            errs = 'ok' if got is None else f'{got["code"]} @ {got["line"]}:{got["col"]}'
            ok = ok and got is None
        else:
            code, ln, co = want_err
            if got is None:
                errs = 'no diagnostic'
                ok = False
            elif (got['code'], got['line'], got['col']) != (code, ln, co):
                errs = f'{got["code"]} @ {got["line"]}:{got["col"]}'
                ok = False
            else:
                errs = 'match'
        if style:
            want = f'{want_err[0]} @ {want_err[1]}:{want_err[2]}' if want_err else 'none'
            print(f'{f.name:22} {got_box:7} {want:16} {errs:22} {"PASS" if ok else "FAIL"}')
        if not ok:
            fails.append(f.name)
    print(f'fixtures={len(files)} fails={len(fails)}' + (f' -> {fails}' if fails else ''))
    return 0 if not fails else 1


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--fixtures':
        sys.exit(run_fixtures(sys.argv[2] if len(sys.argv) > 2 else 'fixtures/borrow'))
    if len(sys.argv) > 2 and sys.argv[1] == '--check':
        src = pathlib.Path(sys.argv[2]).read_text(encoding='utf-8')
        try:
            diags = check_source(src)
        except Exception as exc:  # noqa: BLE001
            print(f'parse error: {exc}')
            sys.exit(2)
        for d in diags:
            print(f'{d["line"]}:{d["col"]}: error[{d["code"]}]: {d["msg"]}')
            if d['note']:
                print(f'  note: {d["note"]}')
        print(f'diagnostics={len(diags)}')
        sys.exit(1 if diags else 0)
    print('usage: heimdall_l1.py --fixtures DIR | --check FILE')