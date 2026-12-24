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
        self.skip('virtual', 'final', 'public', 'private', 'protected')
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
            is_const = self.at('const')
            self.skip('const', 'override', 'noexcept')
            body = None
            if self.at('{'):
                body = self.parse_block()
            else:
                self.eat(';')
            return {'k': 'method', 'name': name_tok['t'], 'type': ty, 'params': params,
                    'body': body, 'const': is_const, 'line': name_tok['line'], 'col': name_tok['col']}
        self.eat(';')
        return {'k': 'field', 'name': name_tok['t'], 'type': ty, 'line': name_tok['line'],
                'col': name_tok['col']}

    def parse_func(self):
        ty = self.parse_type()
        name_tok = self.eat()
        self.eat('(')
        params = self.parse_params()
        self.eat(')')
        is_const = self.at('const')
        self.skip('const', 'override', 'noexcept')
        body = self.parse_block()
        return {'k': 'func', 'name': name_tok['t'], 'type': ty, 'params': params,
                'body': body, 'const': is_const, 'line': name_tok['line'], 'col': name_tok['col']}

    def parse_type(self):
        is_const = False
        if self.at('const'):
            self.eat()
            is_const = True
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
        while self.at('const'):
            self.eat()
            is_const = True
        if is_const:
            s = 'const ' + s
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


# ---- types --------------------------------------------------------------

def type_is_const(t):
    t = t.strip()
    return t.startswith('const ') or t.endswith(' const')


def strip_const(t):
    t = t.strip()
    if t.startswith('const '):
        t = t[6:].strip()
    if t.endswith(' const'):
        t = t[:-6].strip()
    return t


def strip_ref(t):
    t = strip_const(t)
    while t and t[-1] in '&*':
        t = t[:-1].strip()
    return t


def bare_type(t):
    """Base type name without const, reference/pointer or template arguments."""
    if not t:
        return None
    t = strip_ref(t)
    if '<' in t:
        t = t.split('<', 1)[0].strip()
    return t or None


class TypeTable:
    """Minimal type table: structs, fields, base classes and methods.

    Types are kept as canonical strings ('const Rect&', 'int32*', 'Shape').
    Fields and methods include inherited members; cycles in the base chain are
    recorded in ``cycles`` and never followed forever.
    """

    def __init__(self, prog):
        self.structs = {}
        for d in prog:
            if d['k'] != 'struct':
                continue
            info = {'name': d['name'],
                    'base': bare_type(d['base']) if d['base'] else None,
                    'fields': {}, 'methods': {}}
            for m in d['members']:
                if m['k'] in ('field', 'funcptr'):
                    info['fields'][m['name']] = {
                        'name': m['name'], 'type': m['type'],
                        'const': type_is_const(m['type']), 'kind': m['k'],
                        'line': m['line'], 'col': m['col']}
                elif m['k'] == 'method':
                    info['methods'].setdefault(m['name'], []).append({
                        'name': m['name'], 'type': m['type'], 'params': m['params'],
                        'const': bool(m.get('const', False)),
                        'line': m['line'], 'col': m['col']})
            self.structs[d['name']] = info
        self._field_cache = {}
        self._method_cache = {}
        self.cycles = self._find_cycles()

    def _find_cycles(self):
        cycles = []
        state = {}

        def dfs(name, stack):
            state[name] = 1
            stack.append(name)
            base = self.structs[name]['base']
            if base and base in self.structs:
                if state.get(base) == 1:
                    i = stack.index(base)
                    cyc = tuple(stack[i:] + [base])
                    if cyc not in cycles:
                        cycles.append(cyc)
                elif base not in state:
                    dfs(base, stack)
            stack.pop()
            state[name] = 2

        for name in self.structs:
            if name not in state:
                dfs(name, [])
        return cycles

    def base_chain(self, type_name):
        """[type, base, ...] stopping before a repeated name (cycle-safe)."""
        name = bare_type(type_name)
        chain = []
        while name and name in self.structs and name not in chain:
            chain.append(name)
            name = self.structs[name]['base']
        return chain

    def fields_of(self, type_name):
        name = bare_type(type_name)
        if name in self._field_cache:
            return self._field_cache[name]
        fields = {}
        for sname in reversed(self.base_chain(name)):
            fields.update(self.structs[sname]['fields'])
        self._field_cache[name] = fields
        return fields

    def field(self, type_name, field_name):
        return self.fields_of(type_name).get(field_name)

    def methods_of(self, type_name):
        name = bare_type(type_name)
        if name in self._method_cache:
            return self._method_cache[name]
        methods = {}
        for sname in reversed(self.base_chain(name)):
            for mname, overloads in self.structs[sname]['methods'].items():
                methods.setdefault(mname, []).extend(overloads)
        self._method_cache[name] = methods
        return methods

    def method(self, type_name, method_name, want_const=None):
        """Method overloads for type_name (inherited included), optionally filtered by const."""
        out = self.methods_of(type_name).get(method_name, [])
        if want_const is None:
            return out
        return [m for m in out if m['const'] == want_const]

    def resolve_fields(self, type_name, names):
        """Follow a sequence of field names from type_name; return last field or None."""
        cur = bare_type(type_name)
        last = None
        for n in names:
            f = self.field(cur, n)
            if f is None:
                return None
            last = f
            cur = bare_type(f['type'])
        return last


# ---- places -------------------------------------------------------------

class Place:
    """A place: root + path of field/index/deref segments.

    Segments are tuples: ('field', name), ('index',), ('deref',).  Equality
    and ``overlaps`` only look at root and segments; resolved types ride along
    for field/const lookups and are not part of place identity.
    """
    __slots__ = ('root_kind', 'root_name', 'segs', 'root_type', 'type')

    def __init__(self, root_kind, root_name, segs=(), root_type=None, type=None):
        self.root_kind = root_kind
        self.root_name = root_name
        self.segs = tuple(segs)
        self.root_type = root_type
        self.type = type

    @property
    def root(self):
        return (self.root_kind, self.root_name)

    def extended(self, seg, type=None):
        return Place(self.root_kind, self.root_name, self.segs + (seg,),
                     self.root_type, type)

    def __getitem__(self, i):
        return (self.root_kind, self.root_name, self.segs)[i]

    def __eq__(self, other):
        return (isinstance(other, Place) and self.root == other.root
                and self.segs == other.segs)

    def __hash__(self):
        return hash((self.root, self.segs))

    def __repr__(self):
        return f'Place({render(self)!r})'


def place_of(e):
    """Syntactic place of expression e, or None. Types are filled by Checker."""
    if e is None:
        return None
    k = e['k']
    if k == 'ident':
        return Place('local', e['name'])
    if k == 'this':
        return Place('this', 'this')
    if k == 'field':
        base = place_of(e['base'])
        return None if base is None else base.extended(('field', e['name']))
    if k == 'index':
        base = place_of(e['base'])
        return None if base is None else base.extended(('index',))
    if k == 'unary' and e['op'] == '*':
        base = place_of(e['e'])
        return None if base is None else base.extended(('deref',))
    if k == 'unary' and e['op'] == '&':
        return place_of(e['e'])
    return None


def _place_key(p):
    if isinstance(p, Place):
        return (p.root_kind, p.root_name, p.segs)
    return (p[0], p[1], tuple(p[2]))


def overlaps(a, b):
    """True when two places may refer to overlapping storage.

    Same root and one segment path is a prefix of the other. Different roots
    are disjoint; sibling fields (a.x vs a.y) are disjoint.
    """
    if a is None or b is None:
        return False
    ka, kb = _place_key(a), _place_key(b)
    if (ka[0], ka[1]) != (kb[0], kb[1]):
        return False
    n = min(len(ka[2]), len(kb[2]))
    return ka[2][:n] == kb[2][:n]


def overlap(a, b):
    """Backward-compatible alias for overlaps()."""
    return overlaps(a, b)


def strict_inner(a, b):
    """True when place a is strictly inside place b."""
    if a is None or b is None:
        return False
    ka, kb = _place_key(a), _place_key(b)
    if (ka[0], ka[1]) != (kb[0], kb[1]):
        return False
    return len(ka[2]) > len(kb[2]) and ka[2][:len(kb[2])] == kb[2]


def _seg_text(seg):
    if isinstance(seg, tuple):
        if seg[0] == 'field':
            return '.' + seg[1]
        if seg[0] == 'index':
            return '[..]'
        if seg[0] == 'deref':
            return '*'
        return ''
    return str(seg)


def render(p):
    if p is None:
        return '<temp>'
    k = _place_key(p)
    return k[1] + ''.join(_seg_text(s) for s in k[2])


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
        self.types = TypeTable(prog)
        self.env = {}
        self.loans = []
        self.moved = {}
        self.this_type = None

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
                        self.check_func(m, self_type=d['name'])
            elif d['k'] == 'func':
                self.check_func(d, self_type=None)
        return self.diags

    def resolve_place(self, e):
        """Resolve e to a Place, filling root/field types from the type table."""
        p = place_of(e)
        if p is None:
            return None
        root_ty = None
        if p.root_kind == 'this':
            root_ty = self.this_type
        elif p.root_kind == 'local':
            v = self.env.get(p.root_name)
            root_ty = bare_type(v['type']) if v else None
        cur = root_ty
        ty = root_ty
        for seg in p.segs:
            kind = seg[0]
            if kind == 'field':
                f = self.types.field(cur, seg[1]) if cur else None
                if f is None:
                    ty = None
                    cur = None
                    break
                ty = f['type']
                cur = bare_type(ty)
            elif kind == 'deref':
                raw = strip_const(ty or '')
                if raw.endswith('*'):
                    ty = raw[:-1].strip()
                    cur = bare_type(ty)
                else:
                    ty = None
                    cur = None
            else:  # index: element type is not tracked in M1a
                ty = None
                cur = None
        return Place(p.root_kind, p.root_name, p.segs, root_ty, ty)

    def check_func(self, fn, self_type=None):
        self.env = {}
        self.loans = []
        self.moved = {}
        self.this_type = bare_type(self_type) if self_type else None
        if self_type is not None:
            self_place = Place('this', 'this', (), root_type=self.this_type, type=self.this_type)
            self.loans.append({'place': self_place,
                               'mut': not bool(fn.get('const', False)),
                               'kind': 'this', 'line': fn['line'], 'col': fn['col']})
        for p in fn['params']:
            ty = p['type']
            root_ty = bare_type(ty)
            self.env[p['name']] = {'type': ty, 'root_type': root_ty,
                                   'ref': is_ref(ty), 'handle': is_handle(ty)}
            if is_ref(ty):
                self.loans.append({'place': Place('local', p['name'], (), root_type=root_ty, type=ty),
                                   'mut': is_mut_ref(ty),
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
            self.env[st['name']] = {'type': ty, 'root_type': bare_type(ty),
                                    'ref': is_ref(ty), 'handle': is_handle(ty)}
            if is_ref(ty):
                target = self.resolve_place(st['init'])
                if target is not None:
                    self.add_loan(st, target, is_mut_ref(ty))
        elif k == 'assign':
            self.walk_expr(st['rhs'])
            p = self.resolve_place(st['lhs'])
            if p is not None and not p.segs:
                self.moved.pop(p.root_name, None)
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
        root = place.root_name
        if root in self.moved:
            at = self.moved[root]
            self.diag('L0101', e['line'], e['col'],
                      f"use of moved-out place '{render(place)}'",
                      note=f"moved at {at[0]}:{at[1]}")
        else:
            self.moved[root] = (e['line'], e['col'])

    def check_read(self, e):
        p = self.resolve_place(e)
        if p is None:
            return False
        at = self.moved.get(p.root_name)
        if at is None:
            return False
        self.diag('L0101', e['line'], e['col'],
                  f"use of moved-out place '{render(p)}'",
                  note=f"moved at {at[0]}:{at[1]}")
        return True

    def _loan_conflict(self, old, target, mut, reborrow=False):
        """Return a conflict reason for new loan target vs old loan, or None.

        Borrowing a subplace from an existing whole loan (projection) is a
        reborrow and is allowed when mutability permits.  Borrowing the whole
        while a part is loaned (broadening) or aliasing the exact same place
        conflicts when either side is mutable.  A method receiver reborrow may
        also reuse an existing loan of the same place when mutability permits.
        """
        oldp = old['place']
        if not overlaps(oldp, target):
            return None
        if strict_inner(target, oldp):
            if mut and not old['mut']:
                return 'không thể borrow mutable từ borrow shared'
            return None
        if strict_inner(oldp, target):
            if mut or old['mut']:
                return 'borrow chồng lên phần đang được borrow'
            return None
        # same place
        if reborrow:
            if mut and not old['mut']:
                return 'không thể gọi method mutable qua borrow shared'
            return None
        if mut or old['mut']:
            return 'hai mutable borrow' if (mut and old['mut']) else 'borrow chồng place'
        return None

    def add_loan(self, st, target, mut):
        for old in self.loans:
            why = self._loan_conflict(old, target, mut, reborrow=False)
            if why is None:
                continue
            self.diag('L0120', st['line'], st['col'],
                      f"cannot borrow '{render(target)}' as "
                      f"{'mutable' if mut else 'shared'}: {why}",
                      note=f"previous borrow of '{render(old['place'])}' at "
                           f"{old['line']}:{old['col']}")
            return
        self.loans.append({'place': target, 'mut': mut, 'kind': 'borrow',
                           'line': st['line'], 'col': st['col']})

    def method_call_receiver(self, callee):
        """Return (place, mut) for a method call on a place, else (None, False).

        A function-pointer member call (callback) has no direct receiver borrow.
        Unknown methods on known/unknown receiver types are treated as mutable
        unless the type table knows all overloads to be const.
        """
        if callee['k'] != 'field':
            return None, False
        mname = callee['name']
        rp = self.resolve_place(callee['base'])
        if rp is None:
            return None, False
        rtype = bare_type(rp.type) or rp.root_type
        if rtype and self.types.field(rtype, mname) is not None:
            return None, False  # function-pointer field: callback reborrow, handled as arg
        overloads = self.types.method(rtype, mname) if rtype else []
        recv_mut = any(not m['const'] for m in overloads) if overloads else True
        return rp, recv_mut

    def check_receiver_reborrow(self, receiver, mut, line, col):
        """Method call receiver is a temporary reborrow; conflict with other loans."""
        for old in self.loans:
            why = self._loan_conflict(old, receiver, mut, reborrow=True)
            if why is None:
                continue
            self.diag('L0120', line, col,
                      f"cannot reborrow receiver '{render(receiver)}' as "
                      f"{'mutable' if mut else 'shared'}: {why}",
                      note=f"previous borrow of '{render(old['place'])}' at "
                           f"{old['line']}:{old['col']}")
            return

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
                    p = self.resolve_place(a)
                    if p is not None:
                        self.mark_moved(e, p)
                return
            self.walk_expr(callee)
            for a in e['args']:
                self.walk_expr(a)
            # Two-phase call (R6): arguments are evaluated before the receiver
            # borrow is activated.  The receiver reborrow is temporary and is
            # not added to the lexical loan list.
            receiver, recv_mut = self.method_call_receiver(callee)
            if receiver is not None:
                self.check_receiver_reborrow(receiver, recv_mut, e['line'], e['col'])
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