#!/usr/bin/env python3
"""Heimdall L1: places, loans, lifecycle, NLL-lite and contracts Tier 0 (M1-M4).

Scope, stated up front:
  L0101  use/move/drop of a moved-out, partially moved or non-owned place (M2/M3)
  L0120  overlapping borrows with at least one mutable; invalidating action
         while a place is borrowed; overlapping loan declarations (M1-M3)
  L0140  bad return reference or lifetime mismatch, minimal lab form (M3)
  L0150  foreign handle passed to an unknown callee or returned (leaves its
         scope token)
  L0180  contract predicate outside the pure/decidable Tier 0 fragment (M4)
  L0181  contract statically false, or constant call-site requires violation (M4)
  L0182  override does not repeat base requires/ensures identically (M4 Liskov)

M2 lifecycle:
  - owned place = local value root (not reference/handle) with non-ref,
    non-handle field chain; `move()`/`std::move` and lab-only `drop()` take
    owned places only.
  - place move-state keeps may/must uninitialized sets (CFG joins); moving a
    field leaves sibling fields usable; whole-place move subsumes subplaces.
  - drop elaboration emits one plan entry per owned local in reverse
    declaration order with flag always / maybe / none (or explicit + none).
  - O3: `unsafe` does not disable checks; `unverified` suppresses only
    B1-class borrow diagnostics (L0120), never L0101/L0140/L0150 or contracts.

M3 NLL-lite:
  - statement-level CFG with reverse liveness; a local reference loan is
    active only while live_in; loop-carried move-state; lifetime params,
    `where` outlives and receiver elision with minimal L0140.

M4 contracts Tier 0:
  - lab syntax `requires`/`ensures` (aliases `pre`/`post`, optional named
    result `r: ...`) and `invariant` in struct/class; predicates are pure
    integer/boolean expressions over scalar params/fields/result.
  - constant-false clauses and constant-argument call-site requires are
    rejected statically (L0181); the remaining clauses are returned in
    `contract_plan` with status `runtime` for `contract_runtime.py` (L0183).
  - overrides must repeat base requires/ensures in the same order (L0182).

Not modeled here (deliberately, see METRICS M14-M17 and research/m4-contracts.md):
  - call sites never create a conflicting loan: passing this / a field / an
    element into a call is a reborrow (DESIGN R3, R6).
  - variance/SCC/constraint solver, free-region inference and full expression
    CFG are not modeled.
  - L0170, copy constructors, pin/relocation and partial reinit of a wholly
    moved object are not checked.
  - Tier 0 only: no calls/old/index/length/quantifiers in predicates, no
    virtual dispatch contract propagation, and no Tier 1 `verified` branch.
"""
import sys, pathlib, re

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
      | (?P<lt>\$[A-Za-z_]\w*)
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
        elif kind in ('ident', 'num', 'str', 'punct', 'lt'):
            toks.append({'k': kind, 't': text, 'line': line, 'col': col})
            col += len(text)
        i = m.end()
    toks.append({'k': 'eof', 't': '', 'line': line, 'col': col})
    return toks


class ParseError(Exception):
    pass


class Parser:
    CONTRACT_KINDS = {
        'requires': 'requires', 'pre': 'requires',
        'ensures': 'ensures', 'post': 'ensures',
    }

    def __init__(self, toks):
        self.t = toks
        self.i = 0

    def at_contract(self):
        return self.peek()['t'] in self.CONTRACT_KINDS

    def parse_contract_clause(self):
        tok = self.peek()
        kind = self.CONTRACT_KINDS[tok['t']]
        self.eat()
        self.eat('(')
        result_name = None
        if (kind == 'ensures' and self.peek()['k'] == 'ident'
                and self.peek(1)['t'] == ':'):
            result_name = self.eat()['t']
            self.eat(':')
        expr = self.parse_expr()
        self.eat(')')
        return {'kind': kind, 'expr': expr, 'line': tok['line'], 'col': tok['col'],
                'result_name': result_name}

    def parse_contract_clauses(self):
        out = []
        while self.at_contract():
            out.append(self.parse_contract_clause())
        return out

    def parse_invariant(self):
        tok = self.eat()
        self.eat('(')
        expr = self.parse_expr()
        self.eat(')')
        if self.at(';'):
            self.eat()
        return {'k': 'invariant', 'expr': expr, 'line': tok['line'], 'col': tok['col']}

    def parse_post_params_mods(self):
        clauses, is_const, is_override = [], False, False
        while True:
            if self.at_contract():
                clauses.extend(self.parse_contract_clauses())
            elif self.at('const'):
                self.eat(); is_const = True
            elif self.at('override'):
                self.eat(); is_override = True
            elif self.at('final'):
                self.eat()
            elif self.at('noexcept'):
                self.eat()
            else:
                break
        return clauses, is_const, is_override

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
        lts = None
        clauses = []
        while True:
            if self.at('lifetime'):
                lts = self.parse_lifetime_clause()
            elif self.at_contract():
                clauses.extend(self.parse_contract_clauses())
            else:
                break
        # Do not skip a leading `const`: it may qualify the return type
        # (`const int32& f(...)`); parse_type consumes it correctly.
        self.skip('virtual', 'final')
        if self.at('struct') or self.at('class'):
            return self.parse_struct()
        d = self.parse_func(clauses)
        if lts is not None:
            d['lifetimes'] = lts
        return d

    def parse_lifetime_clause(self):
        """Parse `lifetime<$a, $b where $a: $b>` (native Vyn syntax)."""
        if not self.at('lifetime'):
            return None
        self.eat('lifetime')
        self.eat('<')
        params, where = [], []
        while not self.at('>'):
            if self.at('where'):
                self.eat()
                while not self.at('>'):
                    a = self.eat()['t']
                    self.eat(':')
                    b = self.eat()['t']
                    where.append((a, b))
                    if self.at(','):
                        self.eat()
                        continue
                    break
                break
            if self.peek()['k'] not in ('ident', 'lt'):
                raise ParseError(f"lifetime name expected at {self.peek()['line']}:{self.peek()['col']}")
            params.append(self.eat()['t'])
            if self.at(','):
                self.eat()
                continue
            if self.at('where'):
                continue
            break
        self.eat('>')
        return {'params': params, 'where': where}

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
        lts = None
        clauses = []
        while True:
            if self.at('lifetime'):
                lts = self.parse_lifetime_clause()
            elif self.at('invariant'):
                return self.parse_invariant()
            elif self.at_contract():
                clauses.extend(self.parse_contract_clauses())
            else:
                break
        self.skip('virtual', 'final', 'public', 'private', 'protected')
        while True:
            if self.at('lifetime'):
                lts = self.parse_lifetime_clause()
            elif self.at('invariant'):
                return self.parse_invariant()
            elif self.at_contract():
                clauses.extend(self.parse_contract_clauses())
            else:
                break
        ty = self.parse_type()
        if self.at('(') and self.peek(1)['t'] == '*':
            self.eat('('); self.eat('*')
            nm = self.eat()
            self.eat(')')
            self.eat('(')
            fn_params = self.parse_params()
            self.eat(')')
            self.eat(';')
            return {'k': 'funcptr', 'name': nm['t'], 'type': ty, 'params': fn_params,
                    'line': nm['line'], 'col': nm['col']}
        name_tok = self.eat()
        if self.at('('):
            self.eat('(')
            params = self.parse_params()
            self.eat(')')
            post, is_const, is_override = self.parse_post_params_mods()
            clauses.extend(post)
            body = None
            if self.at('{'):
                body = self.parse_block()
            else:
                self.eat(';')
            return {'k': 'method', 'name': name_tok['t'], 'type': ty, 'params': params,
                    'body': body, 'const': is_const, 'override': is_override,
                    'lifetimes': lts,
                    'requires': [c for c in clauses if c['kind'] == 'requires'],
                    'ensures': [c for c in clauses if c['kind'] == 'ensures'],
                    'line': name_tok['line'], 'col': name_tok['col']}
        self.eat(';')
        return {'k': 'field', 'name': name_tok['t'], 'type': ty, 'line': name_tok['line'],
                'col': name_tok['col']}

    def parse_func(self, pre_clauses=None):
        self.skip('fn')
        ty = self.parse_type()
        name_tok = self.eat()
        self.eat('(')
        params = self.parse_params()
        self.eat(')')
        post, is_const, is_override = self.parse_post_params_mods()
        clauses = list(pre_clauses or []) + post
        body = self.parse_block()
        return {'k': 'func', 'name': name_tok['t'], 'type': ty, 'params': params,
                'body': body, 'const': is_const, 'override': is_override,
                'lifetimes': None,
                'requires': [c for c in clauses if c['kind'] == 'requires'],
                'ensures': [c for c in clauses if c['kind'] == 'ensures'],
                'line': name_tok['line'], 'col': name_tok['col']}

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
            if self.peek()['k'] == 'lt':
                s += ' ' + self.eat()['t']
        return s

    def classify_ref(self):
        nxt = self.peek(1)
        return nxt['k'] in ('ident', 'lt', 'eof') or nxt['t'] in (')', ',', ';', '>', '=')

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

    def parse_cond(self):
        """Parse a simple parenthesised condition; fall back to skipping it."""
        save = self.i
        try:
            self.eat('(')
            e = self.parse_expr()
            self.eat(')')
            return e
        except (ParseError, IndexError):
            self.i = save
            self.skip_parens()
            return None

    def parse_stmt(self):
        tok = self.peek()
        if tok['t'] in ('if', 'switch'):
            self.eat()
            cond = self.parse_cond()
            then = self.parse_stmt()
            els = None
            if self.at('else'):
                self.eat()
                els = self.parse_stmt()
            return {'k': 'if', 'cond': cond, 'then': then, 'els': els,
                    'line': tok['line'], 'col': tok['col']}
        if tok['t'] == 'while':
            self.eat()
            cond = self.parse_cond()
            return {'k': 'loop', 'cond': cond, 'body': self.parse_stmt(),
                    'line': tok['line'], 'col': tok['col']}
        if tok['t'] == 'for':
            self.eat()
            self.eat('(')
            raw, depth = [], 1
            while depth:
                t = self.eat()
                if t['k'] == 'eof':
                    raise ParseError(f'unterminated for header at {tok["line"]}:{tok["col"]}')
                if t['t'] == '(':
                    depth += 1
                elif t['t'] == ')':
                    depth -= 1
                    if depth == 0:
                        break
                raw.append(t)
            return {'k': 'loop', 'cond': None, 'header': raw, 'body': self.parse_stmt(),
                    'line': tok['line'], 'col': tok['col']}
        if tok['t'] == 'unsafe':
            self.eat()
            return {'k': 'unsafe', 'body': self.parse_block(), 'line': tok['line'], 'col': tok['col']}
        if tok['t'] == 'unverified':
            self.eat()
            return {'k': 'unverified', 'body': self.parse_block(), 'line': tok['line'], 'col': tok['col']}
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


def split_lifetime(t):
    """Split a trailing ` $a` lifetime annotation: return (base, lifetime)."""
    t = (t or '').strip()
    if t:
        parts = t.rsplit(None, 1)
        if len(parts) == 2 and parts[1].startswith('$'):
            return parts[0].strip(), parts[1]
    return t, None


def lifetime_of_type(t):
    return split_lifetime(t)[1]


def strip_const(t):
    t = t.strip()
    if t.startswith('const '):
        t = t[6:].strip()
    if t.endswith(' const'):
        t = t[:-6].strip()
    return t


def strip_ref(t):
    t = strip_const(t)
    t, _lt = split_lifetime(t)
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


# ---- M4 contracts: pure predicate fragment -------------------------------

SCALAR_TYPES = {
    'bool', 'char', 'int', 'int8', 'int16', 'int32', 'int64',
    'uint', 'uint8', 'uint16', 'uint32', 'uint64', 'size_t', 'usize', 'isize',
    'float', 'double', 'float32', 'float64',
}


def is_scalar_type(t):
    if not t:
        return False
    if is_ref(t) or is_handle(t):
        return False
    b = bare_type(t)
    return bool(b) and b in SCALAR_TYPES


class UnknownSymbol(Exception):
    """Predicate evaluation needs a value that is not available."""


class EvalTrap(Exception):
    """Predicate evaluation fails deterministically (e.g. division by zero)."""


def _parse_num(text):
    if re.fullmatch(r'\d+', text):
        return int(text)
    if re.fullmatch(r'\d+\.\d+', text):
        return float(text)
    return None


def expr_key(e):
    """Structural key of an expression, ignoring source positions."""
    if e is None:
        return None
    k = e['k']
    if k == 'ident':
        return ('ident', e['name'])
    if k == 'this':
        return ('this',)
    if k == 'field':
        return ('field', expr_key(e['base']), e['name'])
    if k == 'index':
        return ('index', expr_key(e['base']), expr_key(e['idx']))
    if k == 'call':
        return ('call', expr_key(e['fn']), tuple(expr_key(a) for a in e['args']))
    if k == 'unary':
        return ('unary', e['op'], expr_key(e['e']))
    if k == 'bin':
        return ('bin', e['op'], expr_key(e['l']), expr_key(e['r']))
    return (k,)


def render_expr(e):
    if e is None:
        return ''
    k = e['k']
    if k == 'ident':
        return e['name']
    if k == 'this':
        return 'this'
    if k == 'field':
        return f"{render_expr(e['base'])}.{e['name']}"
    if k == 'index':
        return f"{render_expr(e['base'])}[{render_expr(e['idx'])}]"
    if k == 'call':
        return f"{render_expr(e['fn'])}({', '.join(render_expr(a) for a in e['args'])})"
    if k == 'unary':
        return f"{e['op']}{render_expr(e['e'])}"
    if k == 'bin':
        return f"({render_expr(e['l'])} {e['op']} {render_expr(e['r'])})"
    return '?'


def eval_pure_expr(e, env):
    """Deterministic evaluator for the Tier 0 pure predicate fragment.

    Raises UnknownSymbol when a name is not bound and EvalTrap for arithmetic
    failures (division/modulo by zero, bad operand types).  No side effects,
    no calls, no allocation, no UB.
    """
    k = e['k']
    if k == 'ident':
        name = e['name']
        if name == 'true':
            return True
        if name == 'false':
            return False
        n = _parse_num(name)
        if n is not None:
            return n
        if name in env:
            return env[name]
        raise UnknownSymbol(name)
    if k == 'this':
        if 'this' in env:
            return env['this']
        raise UnknownSymbol('this')
    if k == 'field':
        base = eval_pure_expr(e['base'], env)
        if not isinstance(base, dict):
            raise EvalTrap(f"cannot read field '{e['name']}' from non-record value")
        if e['name'] not in base:
            raise UnknownSymbol(e['name'])
        return base[e['name']]
    if k == 'unary':
        v = eval_pure_expr(e['e'], env)
        if e['op'] == '!':
            return not bool(v)
        if e['op'] == '-':
            try:
                return -v
            except TypeError as exc:
                raise EvalTrap(f"invalid operand for unary '-': {v!r}") from exc
        raise EvalTrap(f"operator '{e['op']}' is not in the contract fragment")
    if k == 'bin':
        op = e['op']
        if op == '&&':
            l = eval_pure_expr(e['l'], env)
            return bool(l) and bool(eval_pure_expr(e['r'], env))
        if op == '||':
            l = eval_pure_expr(e['l'], env)
            return bool(l) or bool(eval_pure_expr(e['r'], env))
        l = eval_pure_expr(e['l'], env)
        r = eval_pure_expr(e['r'], env)
        try:
            if op == '+':
                return l + r
            if op == '-':
                return l - r
            if op == '*':
                return l * r
            if op == '/':
                if r == 0:
                    raise EvalTrap('division by zero in contract predicate')
                return l / r if isinstance(l, float) or isinstance(r, float) else l // r
            if op == '%':
                if r == 0:
                    raise EvalTrap('modulo by zero in contract predicate')
                return l % r
            if op == '==':
                return l == r
            if op == '!=':
                return l != r
            if op == '<':
                return l < r
            if op == '>':
                return l > r
            if op == '<=':
                return l <= r
            if op == '>=':
                return l >= r
        except TypeError as exc:
            raise EvalTrap(f"invalid operands for '{op}': {l!r}, {r!r}") from exc
        raise EvalTrap(f"operator '{op}' is not in the contract fragment")
    raise EvalTrap(f"expression node '{k}' is not in the contract fragment")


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
                    'fields': {}, 'methods': {}, 'invariants': []}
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
                        'override': bool(m.get('override', False)),
                        'requires': m.get('requires', []),
                        'ensures': m.get('ensures', []),
                        'owner': d['name'],
                        'line': m['line'], 'col': m['col']})
                elif m['k'] == 'invariant':
                    info['invariants'].append({
                        'expr': m['expr'], 'line': m['line'], 'col': m['col']})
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


# ---- M2 lifecycle ---------------------------------------------------------

class LifecycleState:
    """Move/drop state over places, with may/must sets for CFG joins.

    ``any`` holds places uninitialized on at least one path (used for reads and
    moves: must be initialized on every path).  ``all`` holds places
    uninitialized on every path (used by drop elaboration: a place needs a
    drop flag when it may still be initialized; no drop is emitted when it is
    moved on every path).  A whole-place move subsumes moved subplaces.
    """

    def __init__(self, any_=None, all_=None):
        self.any = dict(any_ or {})
        self.all = dict(all_ or {})

    def copy(self):
        return LifecycleState(self.any, self.all)

    @staticmethod
    def _key(p):
        return _place_key(p)

    def _find(self, mapping, p):
        for q, at in mapping.items():
            if overlaps(q, p):
                return q, at
        return None

    def uninit_on_some_path(self, p):
        return self._find(self.any, p)

    def uninit_on_all_paths(self, p):
        return self._find(self.all, p)

    def _add(self, mapping, p, loc):
        # whole-place state subsumes state of strict subplaces
        for q in [q for q in mapping if strict_inner(q, p)]:
            del mapping[q]
        mapping[p] = loc

    def mark_uninit(self, p, loc):
        self._add(self.any, p, loc)
        self._add(self.all, p, loc)

    def mark_init(self, p):
        # reinitializing p clears p and strict subplaces.  If an ancestor was
        # wholly uninitialized we conservatively keep the ancestor uninit
        # (partial reinit of a wholly moved object is not modeled yet).
        for mapping in (self.any, self.all):
            for q in [q for q in mapping if q == p or strict_inner(q, p)]:
                del mapping[q]

    def merge(states):
        assert states
        any_ = {}
        for st in states:
            for q, at in st.any.items():
                any_.setdefault(q, at)
        # definitely uninit only when the exact canonical place is uninit on
        # every path
        common = None
        for st in states:
            keys = set(st.all.keys())
            common = keys if common is None else (common & keys)
        all_ = {}
        for st in states:
            for q, at in st.all.items():
                if q in common:
                    all_.setdefault(q, at)
        return LifecycleState(any_, all_)


# ---- M3 CFG and liveness ---------------------------------------------------

class CFG:
    """Statement-level CFG with reverse reference-liveness.

    Nodes are statement points.  ``use`` lists reference-local keys read at
    that point; ``def`` lists keys declared by the statement.  A reference
    variable is live at a point when some path from the point reaches a use
    before a redefinition (standard backward dataflow, iterated to a fixed
    point for loop back-edges).
    """

    def __init__(self):
        self.nodes = {}
        self._next = 0
        self.entry = None
        self.exit = None

    def new_node(self, kind='stmt', use=None, def_=None, succ=None, stmt=None):
        pid = self._next
        self._next += 1
        self.nodes[pid] = {
            'kind': kind,
            'use': set(use or ()),
            'def': set(def_ or ()),
            'succ': list(succ or ()),
            'stmt': stmt,
            'live_in': set(),
            'live_out': set(),
        }
        return pid

    def compute_liveness(self):
        changed = True
        while changed:
            changed = False
            for pid, node in self.nodes.items():
                out = set()
                for succ in node['succ']:
                    if succ in self.nodes:
                        out |= self.nodes[succ]['live_in']
                inn = node['use'] | (out - node['def'])
                if out != node['live_out'] or inn != node['live_in']:
                    node['live_out'] = out
                    node['live_in'] = inn
                    changed = True
        return self


# ---- checker ------------------------------------------------------------

def is_ref(t):
    base, _lt = split_lifetime(t)
    return base.endswith('&') or base.endswith('*')


def is_mut_ref(t):
    base, _lt = split_lifetime(t)
    return base.endswith('&') and not type_is_const(base)


def is_handle(t):
    t = t.strip()
    return t.startswith('v8::Local<') or t.startswith('foreign<') or t.startswith('MaybeLocal<')


class Checker:
    def __init__(self, prog):
        self.prog = prog
        self.diags = []
        self.known = set()
        self.funcs = {}
        self.types = TypeTable(prog)
        self.contract_plan = {'functions': {}, 'methods': {}, 'invariants': {},
                              'bases': {}}
        self.env = {}
        self.loans = []
        self.state = LifecycleState()
        self.this_type = None
        self.unverified_depth = 0
        self.scope_stack = []
        self.drop_plan = []
        self.cfg = None
        self.current_pid = None
        self._borrow_init_depth = 0
        self._carry_capture = None
        self._ref_info = {}
        self._scope_vars = {}
        self._scope_unused = {}
        self._next_refkey = 0
        self._next_scope = 1
        self._ann_scopes = []
        self._ann_sids = []
        self._param_meta = {}
        self._return_type = None
        self._return_lifetime = None
        self._where_edges = []
        self._current_fn = None

    def collect(self):
        for d in self.prog:
            if d['k'] == 'func':
                self.known.add(d['name'])
                self.funcs.setdefault(d['name'], []).append(d)
            elif d['k'] == 'struct':
                for m in d['members']:
                    if m['k'] in ('method', 'funcptr'):
                        self.known.add(m['name'])

    def diag(self, code, line, col, msg, note=None):
        d = {'code': code, 'line': line, 'col': col, 'msg': msg, 'note': note}
        if self._carry_capture is not None:
            self._carry_capture.append(d)
            return
        self.diags.append(d)

    def diag_borrow(self, code, line, col, msg, note=None):
        """B1-class diagnostic: suppressed inside unverified (O3)."""
        if self.unverified_depth > 0:
            return
        self.diag(code, line, col, msg, note)

    def run(self):
        self.collect()
        self._check_contracts()
        for d in self.prog:
            if d['k'] == 'struct':
                for m in d['members']:
                    if m['k'] == 'method' and m['body'] is not None:
                        self.check_func(m, self_type=d['name'])
            elif d['k'] == 'func':
                self.check_func(d, self_type=None)
        return self.diags

    # ---- M4: contracts Tier 0 ---------------------------------------------

    def _validate_predicate(self, e, ctx):
        """Validate a contract predicate against the pure/decidable fragment.

        Returns (True, None) or (False, reason).  Calls, indexing, strings,
        address/deref operators, non-scalar names, `result` outside ensures and
        unknown identifiers are rejected with L0180, never ignored.
        """
        if e is None:
            return False, 'empty predicate'
        k = e['k']
        params = ctx.get('params') or {}
        fields = ctx.get('fields') or {}
        if k == 'ident':
            name = e['name']
            if name == 'true' or name == 'false':
                return True, None
            if _parse_num(name) is not None:
                return True, None
            if name.startswith('"'):
                return False, 'string literal is not in the pure contract fragment'
            res_name = ctx.get('result_name')
            if name == 'result' or (res_name and name == res_name):
                if not ctx.get('allow_result'):
                    return False, f"'{name}' is only allowed in ensures"
                if not is_scalar_type(ctx.get('result_type')):
                    return False, f"'{name}' has non-scalar return type"
                return True, None
            if name in params:
                if not is_scalar_type(params[name]):
                    return False, f"parameter '{name}' has non-scalar type"
                return True, None
            if name in fields:
                if not is_scalar_type(fields[name]['type']):
                    return False, f"field '{name}' has non-scalar type"
                return True, None
            return False, f"unknown identifier '{name}' in contract predicate"
        if k == 'this':
            if not ctx.get('allow_this'):
                return False, "'this' is only allowed in method contracts or invariants"
            return False, "'this' must be used as 'this.field' in a predicate"
        if k == 'field':
            base = e['base']
            if base['k'] != 'this' or not ctx.get('allow_this'):
                return False, 'field access in predicates must be this.field'
            f = fields.get(e['name'])
            if f is None:
                return False, f"unknown field 'this.{e['name']}'"
            if not is_scalar_type(f['type']):
                return False, f"field 'this.{e['name']}' has non-scalar type"
            return True, None
        if k == 'call':
            fname = render_expr(e['fn'])
            return False, (f"call '{fname}' is not in the pure/decidable fragment "
                           "(no calls, old(), alloc or FFI)")
        if k == 'index':
            return False, 'indexing is not in the pure/decidable contract fragment'
        if k == 'unary':
            if e['op'] not in ('!', '-'):
                return False, f"operator '{e['op']}' is not in the pure contract fragment"
            return self._validate_predicate(e['e'], ctx)
        if k == 'bin':
            if e['op'] not in Parser.OPS:
                return False, f"operator '{e['op']}' is not in the pure contract fragment"
            ok, why = self._validate_predicate(e['l'], ctx)
            if not ok:
                return ok, why
            return self._validate_predicate(e['r'], ctx)
        return False, f"expression node '{k}' is not in the pure contract fragment"

    def _static_return_const(self, fn):
        """Return (known, value) for a body that is a single pure return."""
        body = fn.get('body') or []
        if len(body) != 1 or body[0].get('k') != 'return':
            return False, None
        e = body[0].get('e')
        if e is None:
            return False, None
        try:
            return True, eval_pure_expr(e, {})
        except (UnknownSymbol, EvalTrap):
            return False, None

    def _eval_static(self, e, env):
        """Evaluate a predicate statically: (True, value) or (False, None)."""
        try:
            return True, eval_pure_expr(e, env)
        except UnknownSymbol:
            return False, None
        except EvalTrap as exc:
            raise exc

    def _check_contract_clauses(self, fn, owner, fields, method):
        """Validate + statically check clauses of one function/method.

        Returns plan entries for valid clauses and emits L0180/L0181.
        """
        param_types = {p['name']: p['type'] for p in fn.get('params', [])}
        result_type = fn.get('type')
        result_const_known, result_const = (False, None)
        if not method and result_type:
            result_const_known, result_const = self._static_return_const(fn)
        entries = []
        clauses = list(fn.get('requires') or []) + list(fn.get('ensures') or [])
        for c in clauses:
            kind = c['kind']
            ctx = {
                'kind': kind, 'params': param_types,
                'fields': fields if method else {},
                'allow_this': method,
                'allow_result': kind == 'ensures',
                'result_type': result_type if kind == 'ensures' else None,
                'result_name': c.get('result_name'),
            }
            ok, why = self._validate_predicate(c['expr'], ctx)
            name = fn['name']
            where = f"{owner}::{name}" if owner else name
            if not ok:
                self.diag('L0180', c['line'], c['col'],
                          f"invalid {kind} predicate on '{where}': {why}",
                          note=render_expr(c['expr']))
                continue
            status = 'runtime'
            if kind == 'requires':
                try:
                    known, val = self._eval_static(c['expr'], {})
                except EvalTrap as exc:
                    self.diag('L0181', c['line'], c['col'],
                              f"requires on '{where}' traps statically: {exc}",
                              note=render_expr(c['expr']))
                    status = 'static_false'
                    known, val = True, False
                if known:
                    if bool(val):
                        status = 'static'
                    else:
                        self.diag('L0181', c['line'], c['col'],
                                  f"requires on '{where}' is statically false",
                                  note=render_expr(c['expr']))
                        status = 'static_false'
            else:  # ensures
                env = {}
                if c.get('result_name') or 'result' in render_expr(c['expr']):
                    if result_const_known:
                        env['result'] = result_const
                        if c.get('result_name'):
                            env[c['result_name']] = result_const
                try:
                    known, val = self._eval_static(c['expr'], env)
                except EvalTrap as exc:
                    self.diag('L0181', c['line'], c['col'],
                              f"ensures on '{where}' traps statically: {exc}",
                              note=render_expr(c['expr']))
                    status = 'static_false'
                    known, val = True, False
                if known:
                    if bool(val):
                        status = 'static'
                    else:
                        note = render_expr(c['expr'])
                        if result_const_known:
                            note += f"; body returns {result_const!r}"
                        self.diag('L0181', c['line'], c['col'],
                                  f"ensures on '{where}' is statically false",
                                  note=note)
                        status = 'static_false'
            entries.append({
                'kind': kind, 'expr': c['expr'], 'expr_text': render_expr(c['expr']),
                'line': c['line'], 'col': c['col'], 'status': status,
                'params': [p['name'] for p in fn.get('params', [])],
                'arity': len(fn.get('params', [])),
                'result_name': c.get('result_name') or 'result',
                'result_const_known': result_const_known if kind == 'ensures' else False,
            })
        return entries

    def _check_contracts(self):
        plan = {'functions': {}, 'methods': {}, 'invariants': {}, 'bases': {}}
        for d in self.prog:
            if d['k'] == 'struct':
                sname = d['name']
                plan['bases'][sname] = self.types.structs[sname]['base']
                fields = self.types.fields_of(sname)
                inv_entries = []
                for m in d['members']:
                    if m['k'] != 'invariant':
                        continue
                    ctx = {'kind': 'invariant', 'params': {}, 'fields': fields,
                           'allow_this': True, 'allow_result': False,
                           'result_type': None, 'result_name': None}
                    ok, why = self._validate_predicate(m['expr'], ctx)
                    if not ok:
                        self.diag('L0180', m['line'], m['col'],
                                  f"invalid invariant on '{sname}': {why}",
                                  note=render_expr(m['expr']))
                        continue
                    status = 'runtime'
                    try:
                        known, val = self._eval_static(m['expr'], {})
                    except EvalTrap as exc:
                        self.diag('L0181', m['line'], m['col'],
                                  f"invariant on '{sname}' traps statically: {exc}",
                                  note=render_expr(m['expr']))
                        status = 'static_false'
                        known, val = True, False
                    if known:
                        if bool(val):
                            status = 'static'
                        else:
                            self.diag('L0181', m['line'], m['col'],
                                      f"invariant on '{sname}' is statically false",
                                      note=render_expr(m['expr']))
                            status = 'static_false'
                    inv_entries.append({
                        'kind': 'invariant', 'expr': m['expr'],
                        'expr_text': render_expr(m['expr']),
                        'line': m['line'], 'col': m['col'], 'status': status,
                        'params': [], 'arity': 0, 'result_name': None,
                        'owner': sname,
                    })
                if inv_entries:
                    plan['invariants'][sname] = inv_entries
                mplans = {}
                for m in d['members']:
                    if m['k'] != 'method':
                        continue
                    entries = self._check_contract_clauses(m, sname, fields, True)
                    if entries:
                        mplans.setdefault(m['name'], []).extend(entries)
                if mplans:
                    plan['methods'][sname] = mplans
            elif d['k'] == 'func':
                entries = self._check_contract_clauses(d, None, None, False)
                if entries:
                    plan['functions'][d['name']] = entries
        self.contract_plan = plan
        self._check_liskov()

    def _check_liskov(self):
        """Override contracts must repeat base requires/ensures syntactically."""
        for sname, info in self.types.structs.items():
            chain = self.types.base_chain(sname)
            if len(chain) < 2:
                continue
            for mname, overloads in info['methods'].items():
                for m in overloads:
                    base = None
                    for b in chain[1:]:
                        cand = self.types.structs[b]['methods'].get(mname, [])
                        for bm in cand:
                            if len(bm['params']) == len(m['params']):
                                base = (b, bm)
                                break
                        if base:
                            break
                    if base is None:
                        continue
                    bname, bm = base
                    req_m = [expr_key(c['expr']) for c in m.get('requires', [])]
                    req_b = [expr_key(c['expr']) for c in bm.get('requires', [])]
                    ens_m = [expr_key(c['expr']) for c in m.get('ensures', [])]
                    ens_b = [expr_key(c['expr']) for c in bm.get('ensures', [])]
                    if req_m == req_b and ens_m == ens_b:
                        continue
                    self.diag('L0182', m['line'], m['col'],
                              f"override of '{bname}::{mname}' in '{sname}' does not "
                              "repeat requires/ensures identically (Liskov)",
                              note=(f"base requires={len(req_b)}, ensures={len(ens_b)}; "
                                    f"override requires={len(req_m)}, ensures={len(ens_m)}"))

    def _check_requires_at_call(self, label, plan, args, line, col):
        vals = []
        for a in args:
            try:
                vals.append(eval_pure_expr(a, {}))
            except (UnknownSymbol, EvalTrap):
                return  # non-constant arguments: runtime obligation stays
        n = len(args)
        for entry in plan:
            if entry['kind'] != 'requires' or entry['arity'] != n:
                continue
            if entry['status'] != 'runtime':
                continue
            env = dict(zip(entry['params'], vals))
            try:
                val = eval_pure_expr(entry['expr'], env)
            except UnknownSymbol:
                continue
            except EvalTrap as exc:
                self.diag('L0181', line, col,
                          f"call to '{label}' makes requires trap: {exc}",
                          note=f"requires at {entry['line']}:{entry['col']}")
                return
            if not bool(val):
                self.diag('L0181', line, col,
                          f"call to '{label}' violates requires: {entry['expr_text']}",
                          note=f"requires at {entry['line']}:{entry['col']} is false "
                               f"for constant arguments")
                return

    def _method_plan_for_type(self, tname, mname):
        cur = bare_type(tname)
        seen = set()
        while cur and cur not in seen:
            seen.add(cur)
            mp = self.contract_plan['methods'].get(cur, {}).get(mname)
            if mp:
                return mp
            cur = self.types.structs.get(cur, {}).get('base')
        return None

    def _check_call_contracts(self, e):
        callee, args = e['fn'], e['args']
        if callee['k'] == 'ident':
            name = callee['name']
            plan = self.contract_plan['functions'].get(name)
            if plan:
                self._check_requires_at_call(name, plan, args, e['line'], e['col'])
        elif callee['k'] == 'field':
            rp = self.resolve_place(callee['base'])
            if rp is None:
                return
            rtype = bare_type(rp.type) or rp.root_type
            if not rtype:
                return
            plan = self._method_plan_for_type(rtype, callee['name'])
            if plan:
                self._check_requires_at_call(f"{rtype}::{callee['name']}", plan,
                                             args, e['line'], e['col'])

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

    def _var_info(self, ty):
        return {'type': ty, 'root_type': bare_type(ty),
                'ref': is_ref(ty), 'handle': is_handle(ty),
                'lifetime': lifetime_of_type(ty)}

    def check_func(self, fn, self_type=None):
        self.env = {}
        self.loans = []
        self.state = LifecycleState()
        self.drop_plan = []
        self.scope_stack = []
        self.unverified_depth = 0
        self.this_type = bare_type(self_type) if self_type else None
        self._current_fn = fn
        self.cfg = None
        self.current_pid = None
        self._borrow_init_depth = 0
        self._carry_capture = None
        self._param_meta = {}
        self._return_type = fn['type']
        self._return_lifetime = lifetime_of_type(fn['type'])
        lts = fn.get('lifetimes') or {}
        self._where_edges = list(lts.get('where', ()))
        if self_type is not None:
            self_place = Place('this', 'this', (), root_type=self.this_type, type=self.this_type)
            self.loans.append({'place': self_place,
                               'mut': not bool(fn.get('const', False)),
                               'kind': 'this', 'refkey': None,
                               'line': fn['line'], 'col': fn['col']})
        for p in fn['params']:
            ty = p['type']
            info = self._var_info(ty)
            self.env[p['name']] = info
            self._param_meta[p['name']] = info
            if is_ref(ty):
                self.loans.append({'place': Place('local', p['name'], (), root_type=info['root_type'], type=ty),
                                   'mut': is_mut_ref(ty),
                                   'kind': 'param', 'refkey': None,
                                   'line': fn['line'], 'col': fn['col']})
        self._prepare_cfg(fn)
        self.current_pid = self.cfg.entry
        self.walk_block(fn['body'])

    # ---- M3: CFG preparation and reference liveness -----------------------

    def _lookup_ref(self, name):
        for scope in reversed(self._ann_scopes):
            if name in scope:
                return scope[name]
        return None

    def _annotate_expr(self, e, uses):
        if e is None:
            return
        k = e['k']
        if k == 'ident':
            key = self._lookup_ref(e['name'])
            if key is not None:
                uses.add(key)
                self._ref_info[key]['used'] = True
                self._ref_info[key].setdefault('uses', []).append((e['line'], e['col']))
        elif k == 'field':
            self._annotate_expr(e['base'], uses)
        elif k == 'index':
            self._annotate_expr(e['base'], uses)
            self._annotate_expr(e['idx'], uses)
        elif k == 'call':
            self._annotate_expr(e['fn'], uses)
            for a in e['args']:
                self._annotate_expr(a, uses)
        elif k == 'unary':
            self._annotate_expr(e['e'], uses)
        elif k == 'bin':
            self._annotate_expr(e['l'], uses)
            self._annotate_expr(e['r'], uses)

    def _new_scope(self):
        sid = self._next_scope
        self._next_scope += 1
        self._scope_vars[sid] = []
        return sid

    def _annotate_stmt(self, st):
        st['_uses'] = set()
        uses = st['_uses']
        k = st['k']
        if k == 'block':
            sid = self._new_scope()
            st['_scope_id'] = sid
            self._ann_scopes.append({})
            self._ann_sids.append(sid)
            for child in st['body']:
                self._annotate_stmt(child)
            self._ann_sids.pop()
            self._ann_scopes.pop()
            return
        if k in ('unsafe', 'unverified'):
            sid = self._new_scope()
            st['_body_scope_id'] = sid
            self._ann_scopes.append({})
            self._ann_sids.append(sid)
            for child in st['body']:
                self._annotate_stmt(child)
            self._ann_sids.pop()
            self._ann_scopes.pop()
            return
        if k == 'if':
            self._annotate_expr(st.get('cond'), uses)
            self._annotate_stmt(st['then'])
            if st.get('els') is not None:
                self._annotate_stmt(st['els'])
            return
        if k == 'loop':
            self._annotate_expr(st.get('cond'), uses)
            self._annotate_stmt(st['body'])
            return
        if k == 'vardecl':
            self._annotate_expr(st.get('init'), uses)
            if is_ref(st['type']):
                key = self._next_refkey
                self._next_refkey += 1
                st['_refkey'] = key
                sid = self._ann_sids[-1]
                self._ref_info[key] = {
                    'name': st['name'], 'scope': sid, 'used': False,
                    'line': st['line'], 'col': st['col'], 'uses': [],
                }
                self._scope_vars.setdefault(sid, []).append(key)
                self._ann_scopes[-1][st['name']] = key
            else:
                st.pop('_refkey', None)
            return
        if k == 'assign':
            self._annotate_expr(st.get('lhs'), uses)
            self._annotate_expr(st.get('rhs'), uses)
            return
        if k == 'expr':
            self._annotate_expr(st.get('e'), uses)
            return
        if k == 'return':
            self._annotate_expr(st.get('e'), uses)
            return

    def _scope_exit_node(self, cfg, sid, cont):
        unused = self._scope_unused.get(sid)
        if unused:
            return cfg.new_node('scope_exit', use=unused, succ=[cont])
        return cont

    def _build_list(self, cfg, stmts, cont):
        entry = None
        nxt = cont
        for st in reversed(stmts):
            nxt = self._build_stmt(cfg, st, nxt)
            entry = nxt
        return entry

    def _build_stmt(self, cfg, st, cont):
        k = st['k']
        uses = set(st.get('_uses', ()))
        if k == 'block':
            sid = st.get('_scope_id')
            after = self._scope_exit_node(cfg, sid, cont) if sid is not None else cont
            first = self._build_list(cfg, st['body'], after)
            succ = [first if first is not None else after]
            pid = cfg.new_node('block', use=uses, succ=succ, stmt=st)
            st['_pid'] = pid
            return pid
        if k in ('unsafe', 'unverified'):
            sid = st.get('_body_scope_id')
            after = self._scope_exit_node(cfg, sid, cont) if sid is not None else cont
            first = self._build_list(cfg, st['body'], after)
            succ = [first if first is not None else after]
            pid = cfg.new_node(k, use=uses, succ=succ, stmt=st)
            st['_pid'] = pid
            return pid
        if k == 'if':
            then_entry = self._build_stmt(cfg, st['then'], cont)
            succ = [then_entry]
            if st.get('els') is not None:
                succ.append(self._build_stmt(cfg, st['els'], cont))
            else:
                succ.append(cont)
            pid = cfg.new_node('if', use=uses, succ=succ, stmt=st)
            st['_pid'] = pid
            return pid
        if k == 'loop':
            header = cfg.new_node('loop_header', use=uses, succ=[], stmt=st)
            body_entry = self._build_stmt(cfg, st['body'], header)
            cfg.nodes[header]['succ'] = [body_entry, cont]
            st['_pid'] = header
            return header
        defs = set()
        if k == 'vardecl' and st.get('_refkey') is not None:
            defs.add(st['_refkey'])
        succ = [] if k == 'return' else [cont]
        pid = cfg.new_node(k, use=uses, def_=defs, succ=succ, stmt=st)
        st['_pid'] = pid
        return pid

    def _prepare_cfg(self, fn):
        self._ref_info = {}
        self._scope_vars = {0: []}
        self._scope_unused = {}
        self._next_refkey = 0
        self._next_scope = 1
        self._ann_scopes = [{}]
        self._ann_sids = [0]
        for st in fn['body']:
            self._annotate_stmt(st)
        for sid, keys in self._scope_vars.items():
            unused = {key for key in keys if not self._ref_info[key]['used']}
            if unused:
                self._scope_unused[sid] = unused
        cfg = CFG()
        exit_pid = cfg.new_node('exit')
        cfg.exit = exit_pid
        root_after = self._scope_exit_node(cfg, 0, exit_pid)
        entry = self._build_list(cfg, fn['body'], root_after)
        if entry is None:
            entry = root_after
        cfg.entry = entry
        cfg.compute_liveness()
        self.cfg = cfg
        return cfg

    def _active_loans(self):
        """Loans live at the current statement point.

        Param/this loans last for the whole callee body.  A local reference
        loan is active while its reference variable is live; an unused
        reference is kept live to the end of its declaration scope (the
        conservative fallback that preserves M1/M2 lexical evidence).
        """
        if self.cfg is None or self.current_pid is None:
            return list(self.loans)
        node = self.cfg.nodes.get(self.current_pid)
        if node is None:
            return list(self.loans)
        live = node['live_in']
        out = []
        for old in self.loans:
            if old['kind'] in ('param', 'this') or old.get('refkey') is None:
                out.append(old)
            elif old['refkey'] in live:
                out.append(old)
        return out

    def _self_place_access(self, old, place, action):
        """True when place is the old param/this borrow's own root access."""
        if old['kind'] not in ('param', 'this'):
            return False
        if old['place'].root != place.root:
            return False
        if action == 'read':
            return True
        if action == 'write':
            return bool(old['mut'])
        return False

    def _use_point(self, old):
        """U point: last use of the loan's reference variable, or scope/function end."""
        key = old.get('refkey')
        if key is None or key not in self._ref_info:
            return 'function end'
        uses = self._ref_info[key].get('uses') or []
        if not uses:
            return 'scope end'
        ln, cl = uses[-1]
        return f"{ln}:{cl}"

    def _bau_note(self, old, line, col, prefix=None):
        """Three-point diagnostic note: B borrow origin, A action, U last use."""
        if prefix is None:
            prefix = f"B borrow at {old['line']}:{old['col']}"
        return (f"{prefix}; A action at {line}:{col}; "
                f"U last use at {self._use_point(old)}")

    def is_owned_place(self, p):
        """True when p is an owned value place (box A), not a view/handle."""
        if p is None or p.root_kind != 'local':
            return False
        v = self.env.get(p.root_name)
        if not v or v.get('ref') or v.get('handle'):
            return False
        cur = v.get('root_type')
        for seg in p.segs:
            if seg[0] == 'field':
                f = self.types.field(cur, seg[1]) if cur else None
                if f is None:
                    return False
                if is_ref(f['type']) or is_handle(f['type']):
                    return False
                cur = bare_type(f['type'])
            elif seg[0] == 'deref':
                return False
            else:
                cur = None
        return True

    def borrow_conflict_for_place(self, p):
        """Return first live loan overlapping p, or None."""
        for old in self._active_loans():
            if overlaps(old['place'], p):
                return old
        return None

    def walk_block(self, stmts):
        self.scope_stack.append([])
        for st in stmts:
            self.walk_stmt(st)
        declared = self.scope_stack.pop()
        self.elaborate_drops(declared)

    def elaborate_drops(self, declared):
        # reverse declaration order, matching C++/Vyn destruction order
        for name, line, col in reversed(declared):
            p = Place('local', name, (), root_type=bare_type(self.env.get(name, {}).get('type')),
                      type=self.env.get(name, {}).get('type'))
            if self.state.uninit_on_all_paths(p) is not None:
                flag = 'none'
            elif self.state.uninit_on_some_path(p) is not None:
                flag = 'maybe'
            else:
                flag = 'always'
            self.drop_plan.append({'place': render(p), 'line': line, 'col': col,
                                   'flag': flag, 'kind': 'implicit'})
            self.env.pop(name, None)
            for mapping in (self.state.any, self.state.all):
                for q in [q for q in mapping if q.root_name == name]:
                    del mapping[q]

    def walk_stmts(self, stmts):
        for st in stmts:
            self.walk_stmt(st)

    def walk_stmt(self, st):
        if st.get('_pid') is not None:
            self.current_pid = st['_pid']
        k = st['k']
        if k == 'block':
            self.walk_block(st['body'])
        elif k == 'loop':
            before = self.state.copy()
            env_before = dict(self.env)
            self.walk_expr(st.get('cond'))
            self.walk_stmt(st['body'])
            after = self.state.copy()
            merged = LifecycleState.merge([before, after])
            # Loop-carried use-after-move: re-walk the body from the merged
            # pre-state (possible back-edge) and keep only new "use of
            # moved" reads.  Double-move reports are ignored: the first pass
            # already checks in-body actions, and conservative locks are not
            # duplicated here.
            saved_state = self.state.copy()
            saved_loans = list(self.loans)
            saved_drop = list(self.drop_plan)
            saved_scopes = [list(x) for x in self.scope_stack]
            saved_pid = self.current_pid
            self.state = merged.copy()
            self.env = dict(env_before)
            self._carry_capture = []
            try:
                self.walk_stmt(st['body'])
                cap = self._carry_capture
            finally:
                self._carry_capture = None
                self.state = saved_state
                self.env = env_before
                self.loans = saved_loans
                self.drop_plan = saved_drop
                self.scope_stack = saved_scopes
                self.current_pid = saved_pid
            seen = {(d['code'], d['line'], d['col'], d['msg']) for d in self.diags}
            for d in cap:
                key = (d['code'], d['line'], d['col'], d['msg'])
                if (d['code'] == 'L0101' and d['msg'].startswith('use of ')
                        and key not in seen):
                    self.diags.append(d)
                    seen.add(key)
            self.state = merged
            # locals declared in the loop body are out of scope afterwards
            self.env = env_before
        elif k == 'if':
            before = self.state.copy()
            env_before = dict(self.env)
            self.walk_expr(st.get('cond'))
            self.walk_stmt(st['then'])
            then_state = self.state.copy()
            then_env = dict(self.env)
            self.state = before.copy()
            self.env = dict(env_before)
            if st['els'] is not None:
                self.walk_stmt(st['els'])
                else_state = self.state.copy()
                else_env = dict(self.env)
                self.state = LifecycleState.merge([then_state, else_state])
                # keep bindings from either branch? declarations are scoped;
                # restore common env so branch locals do not leak
                self.env = dict(env_before)
            else:
                self.state = LifecycleState.merge([then_state, before])
                self.env = dict(then_env)
                # branch-local declarations must not leak
                for name in list(self.env):
                    if name not in env_before:
                        del self.env[name]
        elif k == 'unsafe':
            # O3: unsafe = A + C2; it does not disable borrow/lifecycle checks.
            self.walk_block(st['body'])
        elif k == 'unverified':
            # O3: unverified suppresses only B1-class borrow diagnostics.
            self.unverified_depth += 1
            try:
                self.walk_block(st['body'])
            finally:
                self.unverified_depth -= 1
        elif k == 'vardecl':
            ty = st['type']
            info = self._var_info(ty)
            if is_ref(ty):
                self._borrow_init_depth += 1
                try:
                    self.walk_expr(st['init'])
                finally:
                    self._borrow_init_depth -= 1
            else:
                self.walk_expr(st['init'])
            self.env[st['name']] = info
            if not info['ref'] and not info['handle']:
                root = Place('local', st['name'], (), root_type=info['root_type'], type=ty)
                self.state.mark_init(root)
                if self.scope_stack:
                    self.scope_stack[-1].append((st['name'], st['line'], st['col']))
            if is_ref(ty):
                target = self.resolve_place(st['init'])
                if target is not None:
                    info['borrow_target'] = target
                    self.add_loan(st, target, is_mut_ref(ty))
        elif k == 'assign':
            self.walk_expr(st['rhs'])
            p = self.resolve_place(st['lhs'])
            if p is not None:
                self.check_write(st, p)
            if p is not None and self.is_owned_place(p):
                # assignment reinitializes the owned place without reading it
                self.state.mark_init(p)
        elif k == 'expr':
            self.walk_expr(st['e'])
        elif k == 'return':
            self.walk_expr(st['e'])
            if st['e'] is not None and st['e']['k'] == 'ident':
                v = self.env.get(st['e']['name'])
                if v and v.get('handle'):
                    self.diag('L0150', st['line'], st['col'],
                              f"handle '{st['e']['name']}' thoát khỏi scope token")
            self.check_return_lifetime(st)

    def _check_uninit(self, e, p, action):
        hit = self.state.uninit_on_some_path(p)
        if hit is None:
            return False
        q, at = hit
        verb = 'move' if action == 'cannot move' else 'drop'
        if q == p:
            if verb == 'move':
                msg = f"cannot move already moved-out place '{render(p)}'"
            else:
                msg = f"cannot drop moved-out place '{render(p)}'"
        elif strict_inner(p, q):
            msg = f"cannot {verb} partially moved place '{render(p)}'"
        else:
            msg = f"cannot {verb} moved-out place '{render(p)}'"
        self.diag('L0101', e['line'], e['col'], msg,
                  note=f"moved/uninitialized at {at[0]}:{at[1]}")
        return True

    def mark_moved(self, e, place, kind='move'):
        if not self.is_owned_place(place):
            self.diag('L0101', e['line'], e['col'],
                      f"cannot {kind} non-owned place '{render(place)}'")
            return
        if self._check_uninit(e, place, 'cannot move' if kind == 'move' else 'cannot drop'):
            return
        old = self.borrow_conflict_for_place(place)
        if old is not None:
            self.diag_borrow('L0120', e['line'], e['col'],
                             f"cannot {kind} '{render(place)}': place is borrowed",
                             note=self._bau_note(old, e['line'], e['col']))
            return
        self.state.mark_uninit(place, (e['line'], e['col']))
        if kind == 'drop':
            self.drop_plan.append({'place': render(place), 'line': e['line'],
                                   'col': e['col'], 'flag': 'explicit', 'kind': 'explicit'})

    def check_read(self, e):
        p = self.resolve_place(e)
        if p is None:
            return False
        hit = self.state.uninit_on_some_path(p)
        if hit is not None:
            q, at = hit
            if strict_inner(p, q):
                msg = f"use of partially moved place '{render(p)}'"
            else:
                msg = f"use of moved-out place '{render(p)}'"
            self.diag('L0101', e['line'], e['col'], msg,
                      note=f"moved/uninitialized at {at[0]}:{at[1]}")
            return True
        if self._borrow_init_depth == 0:
            for old in self._active_loans():
                if not overlaps(old['place'], p):
                    continue
                if not old['mut']:
                    continue
                if self._self_place_access(old, p, 'read'):
                    continue
                self.diag_borrow('L0120', e['line'], e['col'],
                                 f"cannot read '{render(p)}': place is mutably borrowed",
                                 note=self._bau_note(old, e['line'], e['col']))
                return True
        return False

    def check_write(self, st, place):
        for old in self._active_loans():
            if not overlaps(old['place'], place):
                continue
            if self._self_place_access(old, place, 'write'):
                continue
            self.diag_borrow('L0120', st['line'], st['col'],
                             f"cannot assign to '{render(place)}': place is borrowed",
                             note=self._bau_note(old, st['line'], st['col']))
            return True
        return False

    def _outlives(self, a, b):
        if a is None or b is None:
            return False
        graph = {}
        for x, y in self._where_edges:
            graph.setdefault(x, set()).add(y)
        seen = set()
        stack = [a]
        while stack:
            cur = stack.pop()
            if cur == b:
                return True
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(graph.get(cur, ()))
        return False

    def _return_source(self, e):
        """Classify where a returned place expression comes from.

        Returns ('local', name), ('param', name, lifetime), ('this',) or
        ('unknown',).  One level of local-reference alias is followed.
        """
        if e is None or e['k'] == 'call':
            return ('unknown',)
        p = self.resolve_place(e)
        if p is None:
            return ('unknown',)
        if p.root_kind == 'this':
            return ('this',) if self.this_type is not None else ('unknown',)
        if p.root_kind != 'local':
            return ('unknown',)
        name = p.root_name
        v = self.env.get(name)
        if v is None:
            return ('unknown',)
        if not v.get('ref'):
            return ('local', name)
        if name in self._param_meta:
            return ('param', name, v.get('lifetime'))
        target = v.get('borrow_target')
        if target is not None:
            if target.root_kind == 'this':
                return ('this',) if self.this_type is not None else ('unknown',)
            if target.root_kind == 'local':
                tname = target.root_name
                tv = self.env.get(tname)
                if tv is not None:
                    if tname in self._param_meta:
                        return ('param', tname, tv.get('lifetime'))
                    if not tv.get('ref'):
                        return ('local', tname)
        return ('unknown',)

    def check_return_lifetime(self, st):
        """Minimal B2 check: returning references (L0140 lab code)."""
        if not is_ref(self._return_type):
            return
        src = self._return_source(st.get('e'))
        if src is None or src[0] == 'unknown':
            return
        ret = self._return_lifetime
        if src[0] == 'local':
            name = src[1]
            self.diag('L0140', st['line'], st['col'],
                      f"returning a reference to local variable '{name}' (dangling reference)")
            return
        if src[0] == 'this':
            if ret is None:
                return  # receiver -> return lifetime elision (DESIGN 9.1)
            self.diag('L0140', st['line'], st['col'],
                      f"returned reference from 'this' does not match declared lifetime '{ret}'")
            return
        if src[0] == 'param':
            name, src_lt = src[1], src[2]
            if ret is None:
                self.diag('L0140', st['line'], st['col'],
                          f"returned reference from parameter '{name}' has ambiguous lifetime; "
                          f"add lifetime<...> and annotate return and parameter")
                return
            if src_lt is None:
                self.diag('L0140', st['line'], st['col'],
                          f"returned reference from parameter '{name}' has unknown lifetime")
                return
            if src_lt == ret or self._outlives(src_lt, ret):
                return
            self.diag('L0140', st['line'], st['col'],
                      f"returned reference has lifetime '{src_lt}' but function declares '{ret}'")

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
        for old in self._active_loans():
            why = self._loan_conflict(old, target, mut, reborrow=False)
            if why is None:
                continue
            self.diag_borrow('L0120', st['line'], st['col'],
                             f"cannot borrow '{render(target)}' as "
                             f"{'mutable' if mut else 'shared'}: {why}",
                             note=self._bau_note(
                                 old, st['line'], st['col'],
                                 prefix=f"B previous borrow of '{render(old['place'])}' "
                                        f"at {old['line']}:{old['col']}"))
            return
        self.loans.append({'place': target, 'mut': mut, 'kind': 'borrow',
                           'refkey': st.get('_refkey'),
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
        for old in self._active_loans():
            why = self._loan_conflict(old, receiver, mut, reborrow=True)
            if why is None:
                continue
            self.diag_borrow('L0120', line, col,
                             f"cannot reborrow receiver '{render(receiver)}' as "
                             f"{'mutable' if mut else 'shared'}: {why}",
                             note=self._bau_note(
                                 old, line, col,
                                 prefix=f"B previous borrow of '{render(old['place'])}' "
                                        f"at {old['line']}:{old['col']}"))
            return

    def _place_base(self, e):
        """True when e is a pure place expression (no evaluation side effects)."""
        return place_of(e) is not None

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
                        self.mark_moved(e, p, kind='move')
                return
            if name in ('drop', 'std::drop'):
                for a in e['args']:
                    p = self.resolve_place(a)
                    if p is not None:
                        self.mark_moved(e, p, kind='drop')
                return
            self.walk_expr(callee)
            for a in e['args']:
                self.walk_expr(a)
            self._check_call_contracts(e)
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
            if not self._place_base(e['base']):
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


def analyze_source(src):
    """Run the checker and return diagnostics, drop plan and contract plan."""
    prog = Parser(lex(src)).parse_program()
    c = Checker(prog)
    diags = c.run()
    return {'diagnostics': diags, 'drop_plan': c.drop_plan,
            'contract_plan': c.contract_plan}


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