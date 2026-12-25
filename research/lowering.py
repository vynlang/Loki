#!/usr/bin/env python3
"""M5 reference lowering: Heimdall `.loki` subset -> C++17.

This is a *reference* lowering for the checked lab subset, not a Vyn compiler
and not an LLVM backend.  It accepts only programs that the M1-M4 checker accepts
and emits standalone C++17 with deterministic runtime checks:

  * index access is emitted through `loki::at` (bounds trap, L0190);
  * division/modulo are emitted through `loki::div` / `loki::mod` (zero trap,
    L0190);
  * M4 `requires`/`ensures`/`invariant` clauses become `loki::check(...)`
    runtime traps (L0183); static checks stay in the checker;
  * `move(x)` becomes `std::move(x)`, `drop(x)` becomes a lab drop hook, and
    `make()` becomes value-initialisation of the known destination type.

The emitted code never contains an `unsafe` escape hatch and never adds hidden
unsafe behaviour.  Unsupported syntax is an explicit `LowerError`; it is not
silently dropped.  Lifecycle/borrow bugs are rejected by the checker before
lowering (M2/M3), while runtime obligations that the checker cannot decide
(contracts, out-of-range indexing, division by zero) trap in the emitted code.

Usage:
    python research/lowering.py --file fixtures/borrow/field_disjoint.loki
    python research/lowering.py --file ... --out out.cpp
    python research/lowering.py --file ... --harness --run
"""
import argparse
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import heimdall_l1 as h  # noqa: E402


class LowerError(Exception):
    """The input cannot be lowered without inventing semantics."""


class UnsupportedFeature(LowerError):
    """A construct is outside the M5 reference-lowering subset."""


CPP_TYPES = {
    'void': 'void',
    'bool': 'bool',
    'char': 'char',
    'int': 'int',
    'int8': 'std::int8_t',
    'int16': 'std::int16_t',
    'int32': 'std::int32_t',
    'int64': 'std::int64_t',
    'uint': 'unsigned int',
    'uint8': 'std::uint8_t',
    'uint16': 'std::uint16_t',
    'uint32': 'std::uint32_t',
    'uint64': 'std::uint64_t',
    'size_t': 'std::size_t',
    'usize': 'std::size_t',
    'isize': 'std::ptrdiff_t',
    'float': 'float',
    'float32': 'float',
    'double': 'double',
    'float64': 'double',
    'string': 'std::string',
}

PRELUDE = r'''#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

namespace loki {
[[noreturn]] inline void trap(const char* code, const char* msg, int line, int col) {
    std::cerr << "LOKI-TRAP " << code << " @ " << line << ":" << col
              << ": " << msg << std::endl;
    std::abort();
}
inline void check(bool ok, const char* code, const char* msg, int line, int col) {
    if (!ok) trap(code, msg, line, col);
}
template <class C, class I>
decltype(auto) at(C& c, I i, int line, int col) {
    if (i < 0 || static_cast<std::size_t>(i) >= c.size())
        trap("L0190", "index out of bounds", line, col);
    return c[static_cast<std::size_t>(i)];
}
template <class A, class B>
auto div(A a, B b, int line, int col, const char* code = "L0190") -> decltype(a / b) {
    if (b == 0) trap(code, "division by zero", line, col);
    return a / b;
}
template <class A, class B>
auto mod(A a, B b, int line, int col, const char* code = "L0190") -> decltype(a % b) {
    if (b == 0) trap(code, "modulo by zero", line, col);
    return a % b;
}
template <class C>
void push(C& c, typename C::value_type v) { c.push_back(std::move(v)); }
template <class T>
void drop(T&) {}
}  // namespace loki
'''


def _split_template_args(text):
    args, depth, cur = [], 0, []
    for ch in text:
        if ch == '<':
            depth += 1
            cur.append(ch)
        elif ch == '>':
            depth -= 1
            cur.append(ch)
        elif ch == ',' and depth == 0:
            args.append(''.join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if cur or text.strip():
        args.append(''.join(cur).strip())
    return args


def _strip_const_refs(t):
    raw, _lt = h.split_lifetime(t or '')
    raw = raw.strip()
    if raw.startswith('const '):
        raw = raw[6:].strip()
    if raw.endswith(' const'):
        raw = raw[:-6].strip()
    while raw.endswith('&') or raw.endswith('*'):
        raw = raw[:-1].strip()
    return raw


def map_type(t):
    """Translate a `.loki` type to C++17, dropping lifetime annotations."""
    raw, _lt = h.split_lifetime(t or '')
    raw = raw.strip()
    if not raw:
        return 'void'
    is_const = False
    if raw.startswith('const '):
        is_const = True
        raw = raw[6:].strip()
    if raw.endswith(' const'):
        is_const = True
        raw = raw[:-6].strip()
    suffix = ''
    while raw.endswith('&') or raw.endswith('*'):
        suffix = raw[-1] + suffix
        raw = raw[:-1].strip()
    m = re.fullmatch(r'([A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)\s*<\s*(.*)\s*>', raw)
    if m:
        base = m.group(1)
        args = _split_template_args(m.group(2))
        inner = ', '.join(map_type(a) for a in args)
        if base in ('vector', 'std::vector'):
            base_cpp = 'std::vector'
        elif base in ('unique_ptr', 'shared_ptr'):
            base_cpp = 'std::' + base.split('::')[-1]
        else:
            base_cpp = base
        raw_cpp = f'{base_cpp}<{inner}>'
    elif raw in CPP_TYPES:
        raw_cpp = CPP_TYPES[raw]
    elif raw.startswith('std::'):
        raw_cpp = raw
    else:
        raw_cpp = raw
    out = raw_cpp + suffix
    return ('const ' + out) if is_const else out


def _base_name(t):
    raw = _strip_const_refs(t)
    base = raw.split('<', 1)[0].strip()
    if '::' in base:
        base = base.split('::')[-1]
    return base


def _is_vector_type(t):
    return _base_name(t) == 'vector'


def _template_inner(t):
    raw = _strip_const_refs(t)
    if '<' in raw and raw.endswith('>'):
        return raw.split('<', 1)[1][:-1].strip()
    return None


def _is_num_literal(name):
    return bool(re.fullmatch(r'\d[\w.]*', name))


def _is_scalar_name(name):
    return name in CPP_TYPES or name.startswith('std::')


def _strip_refs_and_const(t):
    """Remove lifetime, top-level const and reference markers, keeping `*`."""
    raw, _lt = h.split_lifetime(t or '')
    raw = raw.strip()
    if raw.startswith('const '):
        raw = raw[6:].strip()
    if raw.endswith(' const'):
        raw = raw[:-6].strip()
    while raw.endswith('&'):
        raw = raw[:-1].strip()
    return raw


def _is_pointer_type(t):
    raw, _lt = h.split_lifetime(t or '')
    return raw.strip().endswith('*')


def _indent(level):
    return '    ' * level


def _cpp_string(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', ' ') + '"'


def find_compiler():
    """Return a C++17 compiler path if one is available."""
    env = shutil.which('clang++') or shutil.which('g++')
    if env:
        return env
    fallback = pathlib.Path(r'D:\Cpp\Clang\bin\clang++.exe')
    if fallback.exists():
        return str(fallback)
    return None


class Lowered:
    def __init__(self, cpp, prog, externs, placeholders, lowerer=None):
        self.cpp = cpp
        self.prog = prog
        self.externs = externs
        self.placeholders = placeholders
        self.lowerer = lowerer


class Lowerer:
    def __init__(self, src, prog=None, include_prelude=True):
        self.src = src
        self.prog = prog if prog is not None else h.Parser(h.lex(src)).parse_program()
        self.include_prelude = include_prelude
        self.structs = {}
        self.top_funcs = {}
        self.func_names = set()
        self.extern_funcs = {}
        self.placeholders = set()
        self.scopes = []
        self.cur_ctx = None
        self._collect_metadata()
        self._collect_placeholders()

    # ---- metadata --------------------------------------------------------

    def _collect_metadata(self):
        for d in self.prog:
            if d['k'] == 'struct':
                info = {
                    'name': d['name'],
                    'base': h.bare_type(d['base']) if d.get('base') else None,
                    'fields': {},
                    'methods': [],
                    'invariants': [],
                }
                for m in d['members']:
                    if m['k'] in ('field', 'funcptr'):
                        info['fields'][m['name']] = m
                    elif m['k'] == 'method':
                        info['methods'].append(m)
                    elif m['k'] == 'invariant':
                        info['invariants'].append(m)
                self.structs[d['name']] = info
            elif d['k'] == 'func':
                self.top_funcs[d['name']] = d
        self.func_names = set(self.top_funcs)

    def _collect_placeholders(self):
        def scan(t, in_template=False):
            if not t:
                return
            raw = _strip_const_refs(t)
            if not raw:
                return
            m = re.fullmatch(r'([A-Za-z_]\w*)\s*<(.*)>', raw)
            if m:
                base = m.group(1)
                if base not in ('vector', 'unique_ptr', 'shared_ptr'):
                    self._note_unknown_type(base)
                for arg in _split_template_args(m.group(2)):
                    scan(arg, True)
                return
            base = raw.split('::')[-1]
            if not _is_scalar_name(base) and base not in ('void',):
                self._note_unknown_type(base)

        for d in self.prog:
            if d['k'] == 'struct':
                if d.get('base'):
                    scan(d['base'])
                for m in d['members']:
                    if m['k'] in ('field', 'funcptr'):
                        scan(m['type'])
                        for p in m.get('params', []):
                            scan(p['type'])
                    elif m['k'] == 'method':
                        scan(m['type'])
                        for p in m['params']:
                            scan(p['type'])
                        for st in _walk_stmts(m.get('body') or []):
                            if st['k'] == 'vardecl':
                                scan(st['type'])
            elif d['k'] == 'func':
                scan(d['type'])
                for p in d['params']:
                    scan(p['type'])
                for st in _walk_stmts(d.get('body') or []):
                    if st['k'] == 'vardecl':
                        scan(st['type'])

    def _note_unknown_type(self, name):
        if name in self.structs or _is_scalar_name(name) or name == 'void':
            return
        self.placeholders.add(name)

    def _fields_of(self, type_name):
        chain, cur, seen = [], type_name, set()
        while cur and cur in self.structs and cur not in seen:
            chain.append(cur)
            seen.add(cur)
            cur = self.structs[cur]['base']
        out = {}
        for sname in reversed(chain):
            out.update(self.structs[sname]['fields'])
        return out

    def _field_owner(self, type_name, field_name):
        for sname in self._base_chain(type_name):
            if field_name in self.structs[sname]['fields']:
                return sname
        return None

    def _base_chain(self, type_name):
        chain, cur, seen = [], type_name, set()
        while cur and cur in self.structs and cur not in seen:
            chain.append(cur)
            seen.add(cur)
            cur = self.structs[cur]['base']
        return chain

    def _find_method(self, type_name, mname, arity=None):
        for sname in self._base_chain(type_name):
            for m in self.structs[sname]['methods']:
                if m['name'] == mname and (arity is None or len(m['params']) == arity):
                    return m, sname
        return None, None

    def _method_is_abstract(self, m):
        return m.get('body') is None

    def _is_abstract(self, type_name):
        # A type is abstract if any inherited method resolved for it has no body.
        seen = set()
        for sname in self._base_chain(type_name):
            for m in self.structs[sname]['methods']:
                key = (m['name'], len(m['params']))
                if key in seen:
                    continue
                seen.add(key)
                resolved, _owner = self._find_method(type_name, m['name'], len(m['params']))
                if resolved is not None and self._method_is_abstract(resolved):
                    return True
        return False

    def _is_overridden(self, owner, m):
        for name, info in self.structs.items():
            if name == owner or owner not in self._base_chain(name):
                continue
            for om in info['methods']:
                if (om['name'] == m['name'] and len(om['params']) == len(m['params'])
                        and om.get('body') is not None):
                    return True
        return False

    def _method_uses_funcptr(self, owner, m):
        fp_names = {n for n, f in self._fields_of(owner).items() if f['k'] == 'funcptr'}
        if not fp_names:
            return False

        def expr_uses(e):
            if not e:
                return False
            k = e['k']
            if k == 'call':
                fn = e['fn']
                if fn['k'] == 'field' and fn['name'] in fp_names:
                    return True
                return expr_uses(fn) or any(expr_uses(a) for a in e['args'])
            if k in ('field', 'index'):
                return expr_uses(e['base']) or (k == 'index' and expr_uses(e['idx']))
            if k == 'unary':
                return expr_uses(e['e'])
            if k == 'bin':
                return expr_uses(e['l']) or expr_uses(e['r'])
            return False

        def stmt_uses(st):
            k = st['k']
            if k in ('block', 'unsafe', 'unverified'):
                return any(stmt_uses(x) for x in st['body'])
            if k == 'if':
                return expr_uses(st.get('cond')) or stmt_uses(st['then']) or (
                    st['els'] is not None and stmt_uses(st['els']))
            if k == 'loop':
                return expr_uses(st.get('cond')) or stmt_uses(st['body'])
            if k == 'vardecl':
                return expr_uses(st.get('init'))
            if k == 'assign':
                return expr_uses(st.get('lhs')) or expr_uses(st.get('rhs'))
            if k in ('expr', 'return'):
                return expr_uses(st.get('e'))
            return False

        return any(stmt_uses(st) for st in m.get('body') or [])

    def _register_extern(self, name, expected):
        if isinstance(expected, dict) and expected.get('k') == 'funcptr':
            ret = expected['type']
            params = [p['type'] for p in expected.get('params', [])]
            old = self.extern_funcs.get(name)
            if old is not None and (old['ret'] != ret or old['params'] != params):
                raise LowerError(f"conflicting external signatures for '{name}'")
            self.extern_funcs[name] = {'ret': ret, 'params': params}
            return
        raise UnsupportedFeature(
            f"address of unknown function '{name}' needs a known function-pointer target")

    # ---- scopes and types ------------------------------------------------

    def _push_scope(self):
        self.scopes.append({})

    def _pop_scope(self):
        self.scopes.pop()

    def _declare(self, name, ty):
        self.scopes[-1][name] = ty

    def _lookup(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def _field_meta_of(self, e):
        if e and e['k'] == 'field':
            base_t = self.type_of(e['base'])
            if base_t:
                return self._fields_of(_base_name(base_t)).get(e['name'])
        return None

    def type_of(self, e):
        if e is None:
            return None
        k = e['k']
        if k == 'ident':
            name = e['name']
            if name in ('true', 'false'):
                return 'bool'
            if _is_num_literal(name):
                return 'int32'
            var = self._lookup(name)
            if var is not None:
                return var
            if self.cur_ctx and name in self.cur_ctx.get('fields', {}):
                return self.cur_ctx['fields'][name]['type']
            return None
        if k == 'this':
            return self.cur_ctx.get('owner') if self.cur_ctx else None
        if k == 'field':
            meta = self._field_meta_of(e)
            if meta is not None:
                return meta['type']
            base_t = self.type_of(e['base'])
            if _is_vector_type(base_t):
                if e['name'] == 'size':
                    return 'size_t'
            return None
        if k == 'index':
            base_t = self.type_of(e['base'])
            inner = _template_inner(base_t)
            return inner if inner else None
        if k == 'call':
            fn, args = e['fn'], e['args']
            if fn['k'] == 'ident':
                name = fn['name']
                if name == 'make':
                    return None
                if name == 'move' and args:
                    return self.type_of(args[0])
                if name == 'drop':
                    return 'void'
                f = self.top_funcs.get(name)
                return f['type'] if f else None
            if fn['k'] == 'field':
                base_t = self.type_of(fn['base'])
                base_name = _base_name(base_t) if base_t else None
                if _is_vector_type(base_t):
                    if fn['name'] == 'size':
                        return 'size_t'
                    return 'void'
                meta = self._fields_of(base_name).get(fn['name']) if base_name else None
                if meta is not None and meta['k'] == 'funcptr':
                    return meta['type']
                meth, _owner = self._find_method(base_name, fn['name'], len(args)) if base_name else (None, None)
                return meth['type'] if meth else None
            return None
        if k == 'unary':
            op = e['op']
            if op == '!':
                return 'bool'
            if op == '&':
                return self.type_of(e['e'])
            if op == '*':
                t = self.type_of(e['e'])
                return _strip_const_refs(t).rstrip('*') if t and _strip_const_refs(t).endswith('*') else None
            return self.type_of(e['e'])
        if k == 'bin':
            if e['op'] in ('==', '!=', '<', '>', '<=', '>=', '&&', '||'):
                return 'bool'
            lt, rt = self.type_of(e['l']), self.type_of(e['r'])
            for t in (lt, rt):
                if t and _base_name(t) in ('int64', 'uint64', 'double', 'float64'):
                    return _base_name(t)
            return lt or rt
        return None

    def _lower_predicate(self, e, result_cpp=None, result_names=()):
        if e is None:
            raise LowerError('empty contract predicate')
        k = e['k']
        if k == 'ident':
            name = e['name']
            if name in ('true', 'false') or _is_num_literal(name):
                return name
            if result_cpp is not None and (name == 'result' or name in result_names):
                return result_cpp
            if self.cur_ctx and name in self.cur_ctx.get('params', {}):
                return name
            if self.cur_ctx and name in self.cur_ctx.get('fields', {}):
                return 'this->' + name
            return name
        if k == 'this':
            return 'this'
        if k == 'field':
            base = e['base']
            if base['k'] == 'this':
                return 'this->' + e['name']
            return f'({self._lower_predicate(base, result_cpp, result_names)}).{e["name"]}'
        if k == 'unary':
            op = e['op']
            if op not in ('!', '-'):
                raise UnsupportedFeature(f"operator '{op}' in contract predicate")
            return f'({op}{self._lower_predicate(e["e"], result_cpp, result_names)})'
        if k == 'bin':
            op = e['op']
            l = self._lower_predicate(e['l'], result_cpp, result_names)
            r = self._lower_predicate(e['r'], result_cpp, result_names)
            if op == '/':
                return (f'loki::div({l}, {r}, {e.get("line", 0)}, '
                        f'{e.get("col", 0)}, "L0183")')
            if op == '%':
                return (f'loki::mod({l}, {r}, {e.get("line", 0)}, '
                        f'{e.get("col", 0)}, "L0183")')
            return f'({l} {op} {r})'
        raise UnsupportedFeature(f"expression node '{k}' in contract predicate")

    def _lower_this(self, expected=None):
        # In `.loki` `this` is the receiver value (a reference when passed to a
        # callback), not a raw pointer.  `this->field` is handled separately.
        if expected is not None and _is_pointer_type(expected):
            return 'this'
        return '(*this)'

    def _lower_expr(self, e, expected=None):
        if e is None:
            raise LowerError('missing expression')
        k = e['k']
        if k == 'ident':
            name = e['name']
            if name == 'this':
                return self._lower_this(expected)
            if name in ('true', 'false') or _is_num_literal(name):
                return name
            if self._lookup(name) is not None:
                return name
            if self.cur_ctx and name in self.cur_ctx.get('fields', {}):
                return 'this->' + name
            return name
        if k == 'this':
            return self._lower_this(expected)
        if k == 'field':
            base = e['base']
            b = self._lower_expr(base)
            if base['k'] == 'this':
                return f'this->{e["name"]}'
            return f'({b}).{e["name"]}'
        if k == 'index':
            base = self._lower_expr(e['base'])
            idx = self._lower_expr(e['idx'])
            return (f'loki::at({base}, {idx}, {e.get("line", 0)}, '
                    f'{e.get("col", 0)})')
        if k == 'unary':
            op = e['op']
            if op == '&':
                inner = e['e']
                if inner['k'] == 'ident':
                    name = inner['name']
                    if (self._lookup(name) is None and name not in self.func_names
                            and not (self.cur_ctx and name in self.cur_ctx.get('fields', {}))
                            and not _is_num_literal(name)):
                        self._register_extern(name, expected)
                        return f'&{name}'
                return f'&({self._lower_expr(inner)})'
            if op == '*':
                return f'*({self._lower_expr(e["e"])})'
            if op in ('!', '-'):
                return f'({op}{self._lower_expr(e["e"])})'
            raise UnsupportedFeature(f"unary operator '{op}'")
        if k == 'bin':
            op = e['op']
            l = self._lower_expr(e['l'])
            r = self._lower_expr(e['r'])
            if op == '/':
                return f'loki::div({l}, {r}, {e.get("line", 0)}, {e.get("col", 0)})'
            if op == '%':
                return f'loki::mod({l}, {r}, {e.get("line", 0)}, {e.get("col", 0)})'
            if op not in ('+', '-', '*', '==', '!=', '<', '>', '<=', '>=', '&&', '||'):
                raise UnsupportedFeature(f"binary operator '{op}'")
            return f'({l} {op} {r})'
        if k == 'call':
            return self._lower_call(e, expected)
        raise UnsupportedFeature(f"expression node '{k}'")

    def _lower_call(self, e, expected):
        fn, args = e['fn'], e['args']
        if fn['k'] == 'ident':
            name = fn['name']
            if name == 'make':
                if len(args) != 0:
                    raise LowerError('make() expects no arguments in the M5 subset')
                if expected is None:
                    raise LowerError('cannot lower make(): destination type is unknown')
                exp = expected.get('type') if isinstance(expected, dict) else expected
                return f'{map_type(_strip_const_refs(exp))}{{}}'
            if name == 'move':
                if len(args) != 1:
                    raise LowerError('move() expects one argument')
                return f'std::move({self._lower_expr(args[0])})'
            if name == 'drop':
                if len(args) != 1:
                    raise LowerError('drop() expects one argument')
                return f'loki::drop({self._lower_expr(args[0])})'
            if name in self.top_funcs:
                callee = self.top_funcs[name]
                out = []
                for i, a in enumerate(args):
                    exp = callee['params'][i]['type'] if i < len(callee['params']) else None
                    out.append(self._lower_expr(a, expected=exp))
                return f'{name}({", ".join(out)})'
            raise UnsupportedFeature(
                f"call to unknown function '{name}' at {e.get('line', 0)}:{e.get('col', 0)}")
        if fn['k'] == 'field':
            base_ast, mname = fn['base'], fn['name']
            base_cpp = self._lower_expr(base_ast)
            base_t = self.type_of(base_ast)
            base_name = _base_name(base_t) if base_t else None
            if _is_vector_type(base_t):
                if mname in ('push', 'push_back'):
                    if len(args) != 1:
                        raise LowerError('vector push expects one argument')
                    return f'loki::push({base_cpp}, {self._lower_expr(args[0])})'
                if mname in ('length', 'size') and not args:
                    return f'({base_cpp}).size()'
            if base_name:
                meta = self._fields_of(base_name).get(mname)
                if meta is not None and meta['k'] == 'funcptr':
                    callee = (f'this->{mname}' if base_ast['k'] == 'this'
                              else f'({base_cpp}).{mname}')
                    out = []
                    for i, a in enumerate(args):
                        exp = meta['params'][i]['type'] if i < len(meta.get('params', [])) else None
                        out.append(self._lower_expr(a, expected=exp))
                    return f'({callee})({", ".join(out)})'
                meth, _owner = self._find_method(base_name, mname, len(args))
                if meth is not None:
                    out = []
                    for i, a in enumerate(args):
                        exp = meth['params'][i]['type'] if i < len(meth['params']) else None
                        out.append(self._lower_expr(a, expected=exp))
                    if base_ast['k'] == 'this':
                        callee = f'this->{mname}'
                    else:
                        callee = f'({base_cpp}).{mname}'
                    return f'{callee}({", ".join(out)})'
            # Generic fallback for an unresolved receiver method; the checker has
            # already accepted the source, so keep emission explicit.
            return f'({base_cpp}).{mname}({", ".join(self._lower_expr(a) for a in args)})'
        raise UnsupportedFeature('unsupported callee shape in call expression')

    # ---- contract checks -------------------------------------------------

    def _emit_invariant_checks(self, level, phase):
        ctx = self.cur_ctx
        if not ctx:
            return []
        lines = []
        for entry in ctx.get('invariants', []):
            pred = self._lower_predicate(entry['expr'])
            msg = f'invariant ({phase}) violation: {h.render_expr(entry["expr"])}'
            lines.append(f'{_indent(level)}loki::check(static_cast<bool>({pred}), '
                         f'"L0183", {_cpp_string(msg)}, {entry.get("line", 0)}, '
                         f'{entry.get("col", 0)});')
        return lines

    def _emit_clause_checks(self, level, kind, result_cpp=None):
        ctx = self.cur_ctx
        if not ctx:
            return []
        lines = []
        for c in ctx.get(kind, []):
            rnames = {c.get('result_name')} if c.get('result_name') else set()
            pred = self._lower_predicate(c['expr'], result_cpp=result_cpp,
                                         result_names=rnames)
            msg = f'{kind} violation: {h.render_expr(c["expr"])}'
            lines.append(f'{_indent(level)}loki::check(static_cast<bool>({pred}), '
                         f'"L0183", {_cpp_string(msg)}, {c.get("line", 0)}, '
                         f'{c.get("col", 0)});')
        return lines

    # ---- statements ------------------------------------------------------

    def _emit_stmt(self, st, level):
        ind = _indent(level)
        k = st['k']
        if k == 'block':
            return self._emit_block(st['body'], level)
        if k in ('unsafe', 'unverified'):
            # O3 boundary is checker-side; emission is the same safe body and
            # never introduces an `unsafe` C++ escape hatch.
            return self._emit_block(st['body'], level)
        if k == 'vardecl':
            ty = st['type']
            cpp_ty = map_type(ty)
            if st.get('init') is None:
                if h.is_ref(ty):
                    raise LowerError(f"reference '{st['name']}' needs an initializer")
                line = f'{ind}{cpp_ty} {st["name"]}{{}};'
            else:
                init = self._lower_expr(st['init'], expected=ty)
                line = f'{ind}{cpp_ty} {st["name"]} = {init};'
            self._declare(st['name'], ty)
            return [line]
        if k == 'assign':
            lhs, rhs = st['lhs'], st['rhs']
            lhs_type = self.type_of(lhs)
            lhs_meta = self._field_meta_of(lhs)
            expected = lhs_meta if (lhs_meta and lhs_meta['k'] == 'funcptr') else lhs_type
            return [f'{ind}{self._lower_expr(lhs)} = {self._lower_expr(rhs, expected=expected)};']
        if k == 'expr':
            return [f'{ind}{self._lower_expr(st["e"])};']
        if k == 'return':
            return self._emit_return(st, level)
        if k == 'if':
            return self._emit_if(st, level)
        if k == 'loop':
            return self._emit_loop(st, level)
        raise UnsupportedFeature(f"statement node '{k}' at {st.get('line', 0)}:{st.get('col', 0)}")

    def _emit_block(self, stmts, level):
        ind = _indent(level)
        lines = [ind + '{']
        self._push_scope()
        for st in stmts:
            lines.extend(self._emit_stmt(st, level + 1))
        self._pop_scope()
        lines.append(ind + '}')
        return lines

    def _emit_substmt(self, st, level):
        if st['k'] == 'block':
            return self._emit_block(st['body'], level)
        ind = _indent(level)
        lines = [ind + '{']
        lines.extend(self._emit_stmt(st, level + 1))
        lines.append(ind + '}')
        return lines

    def _emit_if(self, st, level):
        ind = _indent(level)
        cond = self._lower_expr(st.get('cond')) if st.get('cond') is not None else 'true'
        lines = [f'{ind}if ({cond})']
        lines.extend(self._emit_substmt(st['then'], level))
        if st.get('els') is not None:
            lines.append(f'{ind}else')
            lines.extend(self._emit_substmt(st['els'], level))
        return lines

    def _emit_loop(self, st, level):
        ind = _indent(level)
        if st.get('header') is not None:
            init_t, cond_t, step_t = _split_for_header(st['header'])
            self._push_scope()
            try:
                init = self._parse_header_stmt(init_t, st) if init_t else None
                cond = self._parse_header_expr(cond_t, st) if cond_t else None
                step = self._parse_header_stmt(step_t, st) if step_t else None
                init_s = self._emit_inline_stmt(init, level) if init_t else ''
                cond_s = self._lower_expr(cond) if cond_t else ''
                step_s = self._emit_inline_stmt(step, level) if step_t else ''
                lines = [f'{ind}for ({init_s}; {cond_s}; {step_s})']
                lines.extend(self._emit_substmt(st['body'], level))
            finally:
                self._pop_scope()
            return lines
        cond = self._lower_expr(st.get('cond')) if st.get('cond') is not None else 'true'
        lines = [f'{ind}while ({cond})']
        lines.extend(self._emit_substmt(st['body'], level))
        return lines

    def _parse_header_stmt(self, tokens, st):
        semi = {'k': 'punct', 't': ';', 'line': st.get('line', 0), 'col': 0}
        eof = {'k': 'eof', 't': '', 'line': st.get('line', 0), 'col': 0}
        p = h.Parser(list(tokens) + [semi, eof])
        out = p.parse_stmt()
        if p.peek()['k'] != 'eof':
            raise UnsupportedFeature('trailing tokens in for header')
        return out

    def _parse_header_expr(self, tokens, st):
        eof = {'k': 'eof', 't': '', 'line': st.get('line', 0), 'col': 0}
        p = h.Parser(list(tokens) + [eof])
        out = p.parse_expr()
        if p.peek()['k'] != 'eof':
            raise UnsupportedFeature('trailing tokens in for condition')
        return out

    def _emit_inline_stmt(self, st, level):
        if st is None:
            return ''
        k = st['k']
        if k == 'vardecl':
            ty = st['type']
            cpp_ty = map_type(ty)
            if st.get('init') is None:
                self._declare(st['name'], ty)
                return f'{cpp_ty} {st["name"]}{{}}'
            init = self._lower_expr(st['init'], expected=ty)
            self._declare(st['name'], ty)
            return f'{cpp_ty} {st["name"]} = {init}'
        if k == 'assign':
            lhs = st['lhs']
            lhs_type = self.type_of(lhs)
            lhs_meta = self._field_meta_of(lhs)
            expected = lhs_meta if (lhs_meta and lhs_meta['k'] == 'funcptr') else lhs_type
            return f'{self._lower_expr(lhs)} = {self._lower_expr(st["rhs"], expected=expected)}'
        if k == 'expr':
            return self._lower_expr(st['e'])
        raise UnsupportedFeature(f"statement node '{k}' in for header")

    def _emit_return(self, st, level):
        ctx = self.cur_ctx
        ind = _indent(level)
        e = st.get('e')
        ensures = ctx.get('ensures', []) if ctx else []
        invariants = ctx.get('invariants', []) if ctx else []
        needs_wrap = bool(ensures or invariants) and e is not None
        if needs_wrap:
            ret_cpp = ctx['ret_cpp']
            expr_cpp = self._lower_expr(e, expected=ctx['ret_type'])
            lines = [ind + '{']
            lines.append(f'{_indent(level + 1)}{ret_cpp} __loki_result = {expr_cpp};')
            lines.extend(self._emit_clause_checks(level + 1, 'ensures',
                                                  result_cpp='__loki_result'))
            lines.extend(self._emit_invariant_checks(level + 1, 'post'))
            lines.append(f'{_indent(level + 1)}return __loki_result;')
            lines.append(ind + '}')
            return lines
        if e is None:
            if ensures or invariants:
                lines = [ind + '{']
                lines.extend(self._emit_clause_checks(level + 1, 'ensures'))
                lines.extend(self._emit_invariant_checks(level + 1, 'post'))
                lines.append(f'{_indent(level + 1)}return;')
                lines.append(ind + '}')
                return lines
            return [ind + 'return;']
        expr_cpp = self._lower_expr(e, expected=ctx['ret_type'] if ctx else None)
        return [f'{ind}return {expr_cpp};']

    # ---- declarations ----------------------------------------------------

    def _emit_struct(self, name):
        info = self.structs[name]
        base = f' : {info["base"]}' if info['base'] else ''
        lines = [f'struct {name}{base} {{']
        for m in info['fields'].values():
            if m['k'] == 'funcptr':
                ret = map_type(m['type'])
                params = ', '.join(map_type(p['type']) for p in m.get('params', []))
                lines.append(f'    {ret} (*{m["name"]})({params}){{}};')
            else:
                lines.append(f'    {map_type(m["type"])} {m["name"]}{{}};')
        for m in info['methods']:
            lines.extend(self._emit_method(m, name, 1))
        lines.append('};')
        return lines

    def _emit_method(self, m, owner, level):
        ind = _indent(level)
        ret_cpp = map_type(m['type'])
        params = ', '.join(f'{map_type(p["type"])} {p["name"]}' for p in m['params'])
        const = ' const' if m.get('const') else ''
        if m.get('body') is None:
            # A bodyless struct method is the lab's abstract virtual declaration.
            return [f'{ind}virtual {ret_cpp} {m["name"]}({params}){const} = 0;']
        is_virtual = bool(m.get('override')) or self._is_overridden(owner, m)
        prefix = 'virtual ' if is_virtual else ''
        override = ' override' if m.get('override') else ''
        sig = f'{ind}{prefix}{ret_cpp} {m["name"]}({params}){const}{override}'
        return [sig] + self._emit_function_body(m, owner, level)

    def _emit_function_body(self, fn, owner, level):
        ind = _indent(level)
        fields = self._fields_of(owner) if owner else {}
        invariants = []
        if owner:
            for sname in self._base_chain(owner):
                invariants.extend(self.structs[sname]['invariants'])
        self.cur_ctx = {
            'kind': 'method' if owner else 'func',
            'name': fn['name'],
            'owner': owner,
            'ret_type': fn['type'],
            'ret_cpp': map_type(fn['type']),
            'params': {p['name']: p['type'] for p in fn['params']},
            'fields': fields,
            'invariants': invariants,
            'requires': fn.get('requires', []),
            'ensures': fn.get('ensures', []),
        }
        self._push_scope()
        for p in fn['params']:
            self._declare(p['name'], p['type'])
        lines = [ind + '{']
        if owner:
            lines.extend(self._emit_invariant_checks(level + 1, 'pre'))
        lines.extend(self._emit_clause_checks(level + 1, 'requires'))
        for st in fn.get('body') or []:
            lines.extend(self._emit_stmt(st, level + 1))
        # Void functions can fall through; ensure/invariant obligations still
        # apply on that path.  For non-void functions every return is wrapped.
        if _is_void(fn['type']):
            lines.extend(self._emit_clause_checks(level + 1, 'ensures'))
            if owner:
                lines.extend(self._emit_invariant_checks(level + 1, 'post'))
        lines.append(ind + '}')
        self._pop_scope()
        self.cur_ctx = None
        return lines

    def _emit_top_func(self, fn):
        ret_cpp = map_type(fn['type'])
        params = ', '.join(f'{map_type(p["type"])} {p["name"]}' for p in fn['params'])
        sig = f'{ret_cpp} {fn["name"]}({params})'
        return [sig] + self._emit_function_body(fn, None, 0)

    # ---- whole program ---------------------------------------------------

    def _ordered_structs(self):
        result, seen, visiting = [], set(), set()

        def visit(name):
            if name in seen:
                return
            if name in visiting:
                raise LowerError(f'cyclic inheritance involving {name}')
            visiting.add(name)
            base = self.structs[name]['base']
            if base and base in self.structs:
                visit(base)
            visiting.remove(name)
            seen.add(name)
            result.append(name)

        for name in self.structs:
            visit(name)
        return result

    def lower(self):
        lines = []
        if self.include_prelude:
            lines.extend(PRELUDE.rstrip('\n').splitlines())
            lines.append('')
        struct_names = self._ordered_structs()
        # Forward declarations make cross-struct function pointers and external
        # prototypes legal before the complete struct definitions.
        for name in struct_names:
            lines.append(f'struct {name};')
        for name in sorted(self.placeholders):
            lines.append(f'struct {name} {{}};  // fixture-only placeholder type')
        if struct_names or self.placeholders:
            lines.append('')
        # Pre-scan address-of externs using a throwaway pass? The signature is
        # attached to the assignment target, so collect while lowering bodies.
        # To emit prototypes before definitions we do a quick pre-collection.
        self._precollect_externs()
        for name, sig in sorted(self.extern_funcs.items()):
            ret = map_type(sig['ret'])
            params = ', '.join(map_type(p) for p in sig['params'])
            lines.append(f'{ret} {name}({params});')
        if self.extern_funcs:
            lines.append('')
        # Top-level forward declarations.
        for name, fn in self.top_funcs.items():
            ret = map_type(fn['type'])
            params = ', '.join(f'{map_type(p["type"])} {p["name"]}' for p in fn['params'])
            lines.append(f'{ret} {name}({params});')
        if self.top_funcs:
            lines.append('')
        for name in struct_names:
            lines.extend(self._emit_struct(name))
            lines.append('')
        for fn in self.top_funcs.values():
            lines.extend(self._emit_top_func(fn))
            lines.append('')
        return '\n'.join(lines).rstrip() + '\n'

    def _precollect_externs(self):
        """Find unresolved `&fn` used as a funcptr field value before emission."""
        # Temporarily lower only enough to register externs; full emission below
        # is deterministic and will overwrite identical signatures.
        for name, info in self.structs.items():
            for m in info['methods']:
                if m.get('body') is None:
                    continue
                saved = self.cur_ctx
                saved_scopes = self.scopes
                self.scopes = [{}]
                self.cur_ctx = {
                    'kind': 'method', 'name': m['name'], 'owner': name,
                    'ret_type': m['type'], 'ret_cpp': map_type(m['type']),
                    'params': {p['name']: p['type'] for p in m['params']},
                    'fields': self._fields_of(name),
                    'invariants': self.structs[name]['invariants'],
                    'requires': m.get('requires', []),
                    'ensures': m.get('ensures', []),
                }
                for p in m['params']:
                    self._declare(p['name'], p['type'])
                for st in m.get('body') or []:
                    self._scan_stmt_for_externs(st)
                self.cur_ctx = saved
                self.scopes = saved_scopes
        for fn in self.top_funcs.values():
            saved = self.cur_ctx
            saved_scopes = self.scopes
            self.scopes = [{}]
            self.cur_ctx = {
                'kind': 'func', 'name': fn['name'], 'owner': None,
                'ret_type': fn['type'], 'ret_cpp': map_type(fn['type']),
                'params': {p['name']: p['type'] for p in fn['params']},
                'fields': {}, 'invariants': [],
                'requires': fn.get('requires', []),
                'ensures': fn.get('ensures', []),
            }
            for p in fn['params']:
                self._declare(p['name'], p['type'])
            for st in fn.get('body') or []:
                self._scan_stmt_for_externs(st)
            self.cur_ctx = saved
            self.scopes = saved_scopes

    def _scan_stmt_for_externs(self, st):
        k = st['k']
        if k in ('block', 'unsafe', 'unverified'):
            self._push_scope()
            for child in st['body']:
                self._scan_stmt_for_externs(child)
            self._pop_scope()
            return
        if k == 'vardecl':
            self._scan_expr_for_externs(st.get('init'), st['type'])
            self._declare(st['name'], st['type'])
            return
        if k == 'assign':
            lhs = st['lhs']
            lhs_meta = self._field_meta_of(lhs)
            expected = lhs_meta if (lhs_meta and lhs_meta['k'] == 'funcptr') else self.type_of(lhs)
            self._scan_expr_for_externs(st.get('rhs'), expected)
            return
        if k == 'expr':
            self._scan_expr_for_externs(st.get('e'), None)
            return
        if k == 'return':
            self._scan_expr_for_externs(st.get('e'), self.cur_ctx['ret_type'] if self.cur_ctx else None)
            return
        if k == 'if':
            self._scan_expr_for_externs(st.get('cond'), None)
            self._scan_stmt_for_externs(st['then'])
            if st.get('els') is not None:
                self._scan_stmt_for_externs(st['els'])
            return
        if k == 'loop':
            self._scan_expr_for_externs(st.get('cond'), None)
            self._scan_stmt_for_externs(st['body'])
            return

    def _scan_expr_for_externs(self, e, expected):
        if not e:
            return
        k = e['k']
        if k == 'unary':
            if e['op'] == '&' and e['e']['k'] == 'ident':
                name = e['e']['name']
                if (self._lookup(name) is None and name not in self.func_names
                        and not (self.cur_ctx and name in self.cur_ctx.get('fields', {}))
                        and not _is_num_literal(name)):
                    self._register_extern(name, expected)
                    return
            self._scan_expr_for_externs(e['e'], None)
        elif k == 'bin':
            self._scan_expr_for_externs(e['l'], None)
            self._scan_expr_for_externs(e['r'], None)
        elif k == 'field':
            self._scan_expr_for_externs(e['base'], None)
        elif k == 'index':
            self._scan_expr_for_externs(e['base'], None)
            self._scan_expr_for_externs(e['idx'], None)
        elif k == 'call':
            fn, args = e['fn'], e['args']
            if fn['k'] == 'ident' and fn['name'] in self.top_funcs:
                callee = self.top_funcs[fn['name']]
                for i, a in enumerate(args):
                    exp = callee['params'][i]['type'] if i < len(callee['params']) else None
                    self._scan_expr_for_externs(a, exp)
            elif fn['k'] == 'field':
                base_t = self.type_of(fn['base'])
                meth, _owner = self._find_method(_base_name(base_t), fn['name'], len(args)) if base_t else (None, None)
                for i, a in enumerate(args):
                    exp = meth['params'][i]['type'] if meth and i < len(meth['params']) else None
                    self._scan_expr_for_externs(a, exp)
            else:
                for a in args:
                    self._scan_expr_for_externs(a, None)


def _is_void(t):
    return _base_name(t) == 'void'


def _split_for_header(tokens):
    # `;` never appears inside a template argument, so only bracket depth is
    # needed here; counting `<` would misread `i < 2` as a template opener.
    parts, cur, depth = [], [], 0
    for tok in tokens:
        if tok['t'] in ('(', '[', '{'):
            depth += 1
        elif tok['t'] in (')', ']', '}'):
            depth = max(0, depth - 1)
        if tok['t'] == ';' and depth == 0:
            parts.append(cur)
            cur = []
        else:
            cur.append(tok)
    parts.append(cur)
    if len(parts) != 3:
        raise UnsupportedFeature('for header must have init; cond; step')
    return parts


def _walk_stmts(stmts):
    for st in stmts:
        yield st
        k = st['k']
        if k in ('block', 'unsafe', 'unverified'):
            yield from _walk_stmts(st['body'])
        elif k == 'if':
            yield from _walk_stmts([st['then']])
            if st.get('els') is not None:
                yield from _walk_stmts([st['els']])
        elif k == 'loop':
            yield from _walk_stmts([st['body']])


# ---- public API -----------------------------------------------------------

def lower(src, *, check=True, include_prelude=True):
    """Lower a `.loki` source string, returning a `Lowered` result."""
    if check:
        diags = h.check_source(src)
        if diags:
            d = diags[0]
            raise LowerError(
                f"source is rejected by Heimdall: {d['code']} @ {d['line']}:{d['col']}: {d['msg']}")
    prog = h.Parser(h.lex(src)).parse_program()
    lw = Lowerer(src, prog=prog, include_prelude=include_prelude)
    cpp = lw.lower()
    return Lowered(cpp, prog, dict(lw.extern_funcs), set(lw.placeholders), lw)


def lower_source(src, *, check=True, include_prelude=True):
    return lower(src, check=check, include_prelude=include_prelude).cpp


# ---- harness + compile/run ------------------------------------------------

def _default_param_decls(params, structs, lowerer):
    """Return (decls, arg_names) for default valid call arguments.

    Reference parameters need a named lvalue; scalars get 1, bools get true and
    structs/vectors get default/one-element values.
    """
    decls, args = [], []
    for i, p in enumerate(params):
        ty = p['type']
        ref = h.is_ref(ty)
        base = _base_name(ty)
        storage_ty = map_type(_strip_refs_and_const(ty))
        if base == 'vector':
            storage_init = '(1)'
        elif base == 'bool':
            storage_init = ' = true'
        elif base in structs:
            concrete = base
            if lowerer._is_abstract(base):
                for name in lowerer.structs:
                    if base in lowerer._base_chain(name) and not lowerer._is_abstract(name):
                        concrete = name
                        break
            storage_ty = concrete
            storage_init = '{}'
        elif _is_scalar_name(base) and not _is_pointer_type(ty):
            storage_init = ' = 1'
        else:
            storage_init = '{}'
        vname = f'__arg{i}'
        if ref:
            store = f'__store{i}'
            decls.append(f'{storage_ty} {store}{storage_init};')
            decls.append(f'{map_type(ty)} {vname} = {store};')
        elif _is_pointer_type(ty):
            decls.append(f'{map_type(ty)} {vname} = nullptr;')
        else:
            decls.append(f'{storage_ty} {vname}{storage_init};')
        args.append(vname)
    return decls, args


def build_harness(result):
    """Build a deterministic `main` for a positive fixture snippet.

    The harness defines explicit stubs for fixture-only external functions
    (e.g. `save`), constructs default values, and calls every top-level
    function plus non-abstract struct methods with valid arguments.
    """
    lw = result.lowerer
    if lw is None:
        lw = Lowerer('', prog=result.prog)
    lines = ['// ---- M5 fixture harness (generated) ----']
    for name, sig in sorted(result.externs.items()):
        ret = map_type(sig['ret'])
        params = ', '.join(map_type(p) for p in sig['params'])
        lines.append(f'{ret} {name}({params}) {{}}')
    # No-op stubs for function-pointer fields.  A reference return type cannot
    # be synthesized safely; methods that use such an uninitialised field stay
    # compile-only and are not called by the harness.
    fp_stubs = {}
    for sname, info in sorted(lw.structs.items()):
        for fname, meta in sorted(info['fields'].items()):
            if meta['k'] != 'funcptr' or h.is_ref(meta['type']):
                continue
            stub = f'__loki_fp_{sname}_{fname}'
            fp_stubs[(sname, fname)] = stub
            ret = map_type(meta['type'])
            params = ', '.join(map_type(p['type']) for p in meta.get('params', []))
            body = '{}' if _is_void(meta['type']) else '{ return {}; }'
            lines.append(f'static {ret} {stub}({params}) {body}')
    lines.append('int main() {')
    lines.append('    try {')
    # Top-level functions.  Each call gets its own block so generated argument
    # names never collide across call sites.
    for name, fn in lw.top_funcs.items():
        lines.append('        {')
        decls, args = _default_param_decls(fn['params'], lw.structs, lw)
        for d in decls:
            lines.append('            ' + d)
        lines.append(f'            (void){name}({", ".join(args)});')
        bool_idx = [i for i, p in enumerate(fn['params'])
                    if _base_name(p['type']) == 'bool']
        if len(bool_idx) == 1:
            bname = f'__arg{bool_idx[0]}'
            lines.append(f'            {bname} = false;')
            lines.append(f'            (void){name}({", ".join(args)});')
        lines.append('        }')
    # Struct methods (skip abstract types; every stubbable funcptr field is
    # initialised on the object before invoking methods).
    for sname in lw._ordered_structs():
        if lw._is_abstract(sname):
            continue
        info = lw.structs[sname]
        if not info['methods']:
            continue
        obj = f'__obj_{sname}'
        lines.append(f'        {sname} {obj}{{}};')
        missing_fp = False
        for fname, meta in sorted(lw._fields_of(sname).items()):
            if meta['k'] != 'funcptr':
                continue
            owner = lw._field_owner(sname, fname)
            stub = fp_stubs.get((owner, fname))
            if stub is None:
                missing_fp = True
            else:
                lines.append(f'        {obj}.{fname} = &{stub};')
        for m in info['methods']:
            if m.get('body') is None:
                continue
            if missing_fp and lw._method_uses_funcptr(sname, m):
                continue
            lines.append('        {')
            decls, args = _default_param_decls(m['params'], lw.structs, lw)
            for d in decls:
                lines.append('            ' + d)
            lines.append(f'            (void){obj}.{m["name"]}({", ".join(args)});')
            lines.append('        }')
    lines.append('        return 0;')
    lines.append('    } catch (...) {')
    lines.append('        std::cerr << "LOKI-UNEXPECTED-EXCEPTION" << std::endl;')
    lines.append('        return 97;')
    lines.append('    }')
    lines.append('}')
    return '\n'.join(lines) + '\n'


def compile_and_run(cpp_text, *, compiler=None, timeout=30, workdir=None):
    """Compile and run C++17 text; return a result dict.

    Keys: available, compiled, ok, returncode, stdout, stderr, cpp_path.
    """
    exe = compiler or find_compiler()
    if not exe:
        return {'available': False, 'compiled': False, 'ok': False,
                'returncode': None, 'stdout': '', 'stderr': 'no C++17 compiler found'}
    tmp_ctx = None
    if workdir is None:
        tmp_ctx = tempfile.TemporaryDirectory(prefix='loki_m5_')
        workdir = tmp_ctx.name
    wd = pathlib.Path(workdir)
    wd.mkdir(parents=True, exist_ok=True)
    cpp_path = wd / 'program.cpp'
    exe_path = wd / ('program.exe' if sys.platform == 'win32' else 'program')
    cpp_path.write_text(cpp_text, encoding='utf-8')
    cmd = [exe, '-std=c++17', '-O0', '-w', str(cpp_path), '-o', str(exe_path)]
    try:
        comp = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except Exception as exc:
        if tmp_ctx:
            tmp_ctx.cleanup()
        return {'available': True, 'compiled': False, 'ok': False,
                'returncode': None, 'stdout': '', 'stderr': str(exc), 'cpp_path': str(cpp_path)}
    if comp.returncode != 0:
        if tmp_ctx:
            tmp_ctx.cleanup()
        return {'available': True, 'compiled': False, 'ok': False,
                'returncode': comp.returncode, 'stdout': comp.stdout,
                'stderr': comp.stderr, 'cpp_path': str(cpp_path)}
    try:
        run = subprocess.run([str(exe_path)], capture_output=True, text=True, timeout=timeout)
    except Exception as exc:
        if tmp_ctx:
            tmp_ctx.cleanup()
        return {'available': True, 'compiled': True, 'ok': False,
                'returncode': None, 'stdout': '', 'stderr': str(exc), 'cpp_path': str(cpp_path)}
    out = {'available': True, 'compiled': True, 'ok': run.returncode == 0,
           'returncode': run.returncode, 'stdout': run.stdout, 'stderr': run.stderr,
           'cpp_path': str(cpp_path)}
    if tmp_ctx:
        tmp_ctx.cleanup()
    return out


def lower_and_run(src, *, check=True, harness=True, compiler=None):
    """Lower a source snippet and optionally append the default harness, then run."""
    result = lower(src, check=check)
    cpp = result.cpp
    if harness:
        cpp += '\n' + build_harness(result)
    run = compile_and_run(cpp, compiler=compiler)
    run['cpp'] = cpp
    run['lowered'] = result
    return run


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--file', help='input .loki file (use "-" for stdin)')
    ap.add_argument('--out', help='write lowered C++ to this path')
    ap.add_argument('--harness', action='store_true', help='append the fixture harness')
    ap.add_argument('--run', action='store_true', help='compile and run (implies --harness)')
    ap.add_argument('--compiler', help='C++17 compiler executable')
    args = ap.parse_args(argv)
    if not args.file:
        ap.error('--file is required')
    if args.file == '-':
        src = sys.stdin.read()
    else:
        src = pathlib.Path(args.file).read_text(encoding='utf-8')
    try:
        result = lower(src)
    except LowerError as exc:
        print(f'lowering error: {exc}', file=sys.stderr)
        return 2
    cpp = result.cpp
    if args.harness or args.run:
        cpp += '\n' + build_harness(result)
    if args.out:
        pathlib.Path(args.out).write_text(cpp, encoding='utf-8')
    if args.run:
        run = compile_and_run(cpp, compiler=args.compiler)
        if not run['available']:
            print('toolchain unavailable:', run['stderr'], file=sys.stderr)
            return 3
        if not run['compiled']:
            print(run['stderr'], file=sys.stderr)
            return 4
        sys.stdout.write(run['stdout'])
        sys.stderr.write(run['stderr'])
        return 0 if run['ok'] else 1
    if not args.out:
        sys.stdout.write(cpp)
    return 0


if __name__ == '__main__':
    sys.exit(main())
