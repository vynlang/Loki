"""Vyn 0.7 front-end for Heimdall: lexer plus a structural parser.

Read only: it opens sources, builds a light AST and prints statistics. Nothing
is written anywhere, and no file of a Vyn checkout is modified.

    python research/vyn_front.py --up D:\\tmp\\vyn-upstream
    python research/vyn_front.py --file selfhost/parsing/token.vyn --ast

Grammar covered (measured on vyn@a1fac03, counts on code only):
  top level   #pragma, export module, import, extern "C", export struct,
              export template <typename T>, methods, constructors, ~dtor,
              operator[], and free functions
  statements  block, if/else, while, return, break, continue, unsafe {} ,
              unverified {} , declaration, assignment, expression
  expressions ::, ->, ., [], calls, ternary ?:, shifts, casts (T*), sizeof,
              unary & * ! - ~ deref

Not modelled: type inference, generics instantiation, lifetime<$a> semantics
(parsed and kept as a type suffix), constant folding. The AST is shaped for
L1 place/loan extraction (see research/heimdall_l1.py), not for codegen.
"""

import argparse
import json
import os
import sys

KEYWORDS = {
    "export", "module", "import", "extern", "struct", "template", "typename",
    "this", "if", "else", "while", "return", "break", "continue", "unsafe",
    "unverified", "operator", "sizeof", "true", "false", "deref", "const",
}

PUNCT = [
    "<<=", ">>=", "<<", ">>", "<=", ">=", "==", "!=", "&&", "||", "->", "::",
    "+=", "-=", "*=", "/=", "|=", "&=", "^=", "++", "--",
    "{", "}", "(", ")", "[", "]", ";", ",", ".", ":", "?", "~", "!", "=",
    "+", "-", "*", "/", "%", "<", ">", "&", "|", "^", "$", "@", "#",
]


class LexError(Exception):
    pass


class ParseError(Exception):
    def __init__(self, msg, tok=None):
        Exception.__init__(self, msg)
        self.tok = tok or {}


def lex(src, path="<src>"):
    toks = []
    i = 0
    line = 1
    col = 1
    n = len(src)
    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
            col = 1
            i += 1
            continue
        if c in " \t\r":
            i += 1
            col += 1
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            if j < 0:
                raise LexError("%s:%d:%d: unterminated block comment" % (path, line, col))
            chunk = src[i:j + 2]
            line += chunk.count("\n")
            col = 1 if "\n" in chunk else col + len(chunk)
            i = j + 2
            continue
        if c == "#":
            j = i
            while j < n and src[j] != "\n":
                j += 1
            toks.append({"k": "directive", "t": src[i:j].strip(), "line": line, "col": col})
            col += j - i
            i = j
            continue
        if c == chr(34):
            j = i + 1
            buf = []
            while j < n and src[j] != chr(34):
                if src[j] == chr(92) and j + 1 < n:
                    buf.append(src[j:j + 2])
                    j += 2
                    continue
                if src[j] == "\n":
                    raise LexError("%s:%d:%d: newline in string" % (path, line, col))
                buf.append(src[j])
                j += 1
            if j >= n:
                raise LexError("%s:%d:%d: unterminated string" % (path, line, col))
            toks.append({"k": "str", "t": src[i:j + 1], "v": "".join(buf),
                         "line": line, "col": col})
            col += j + 1 - i
            i = j + 1
            continue
        if c == "'":
            j = i + 1
            buf = []
            while j < n and src[j] != "'":
                if src[j] == chr(92) and j + 1 < n:
                    buf.append(src[j:j + 2])
                    j += 2
                    continue
                buf.append(src[j])
                j += 1
            if j >= n or src[j] != "'":
                raise LexError("%s:%d:%d: unterminated char literal" % (path, line, col))
            toks.append({"k": "num", "t": src[i:j + 1], "line": line, "col": col})
            col += j + 1 - i
            i = j + 1
            continue
        if c.isdigit():
            j = i
            while j < n and (src[j].isalnum() or src[j] in "._"):
                j += 1
            # Exponent with a signed power: 1e-9, 2.5E+7. Without this the
            # driver's lexer prints one token and ours prints three.
            if j < n and src[j] in "+-" and src[j - 1] in "eE":
                j += 1
                while j < n and src[j].isdigit():
                    j += 1
            toks.append({"k": "num", "t": src[i:j], "line": line, "col": col})
            col += j - i
            i = j
            continue
        if c.isalpha() or c == "_":
            j = i
            while j < n and (src[j].isalnum() or src[j] == "_"):
                j += 1
            toks.append({"k": "ident", "t": src[i:j], "line": line, "col": col})
            col += j - i
            i = j
            continue
        for p in PUNCT:
            if src.startswith(p, i):
                toks.append({"k": "punct", "t": p, "line": line, "col": col})
                i += len(p)
                col += len(p)
                break
        else:
            raise LexError("%s:%d:%d: unexpected char %r" % (path, line, col, c))
    toks.append({"k": "eof", "t": "", "line": line, "col": col})
    return toks

class Parser:
    def __init__(self, toks, path="<src>"):
        self.t = toks
        self.i = 0
        self.path = path
        self.recovered = []

    # -- token helpers
    def peek(self, k=0):
        return self.t[min(self.i + k, len(self.t) - 1)]

    def at(self, *texts):
        return self.peek()["t"] in texts

    def at_kind(self, kind):
        return self.peek()["k"] == kind

    def eat(self, text=None):
        tok = self.peek()
        if text is not None and tok["t"] != text:
            raise ParseError("expected %r, got %r" % (text, tok["t"]), tok)
        self.i += 1
        return tok

    def ident(self, what="name"):
        tok = self.peek()
        if tok["k"] != "ident":
            raise ParseError("expected %s, got %r" % (what, tok["t"]), tok)
        self.i += 1
        return tok

    def line_of(self, tok):
        return {"line": tok.get("line", 0), "col": tok.get("col", 0)}

    # -- recovery
    def skip_to_sync(self):
        depth = 0
        while True:
            tok = self.peek()
            if tok["k"] == "eof":
                return
            t = tok["t"]
            if t in ("(", "[", "{"):
                depth += 1
            elif t in (")", "]", "}"):
                if depth == 0:
                    return
                depth -= 1
            elif t == ";" and depth == 0:
                self.i += 1
                return
            self.i += 1

    # -- top level
    def parse_program(self):
        items = []
        while not self.at_kind("eof"):
            start = self.i
            try:
                items.append(self.parse_item())
            except ParseError as e:
                self.recovered.append((e.tok.get("line", 0), str(e)))
                self.i = max(self.i, start + 1)
                self.skip_to_sync()
        return items

    def parse_item(self):
        tok = self.peek()
        if tok["k"] == "directive":
            self.eat()
            return {"k": "pragma", "text": tok["t"], **self.line_of(tok)}
        exported = False
        if self.at("export"):
            self.eat()
            exported = True
        generics = None
        if self.at("template"):
            gt = self.eat()
            generics = self.parse_generic_params()
            tok = gt
        if self.at("module"):
            self.eat()
            name = self.ident("module name")
            self.eat(";")
            return {"k": "module", "name": name["t"], **self.line_of(name)}
        if self.at("import"):
            self.eat()
            if self.at("c") and self.peek(1)["t"] == "<":
                self.eat()
                depth = 0
                hdr = []
                while True:
                    t = self.eat()
                    if t["k"] == "eof":
                        raise ParseError("unterminated C import", t)
                    if t["t"] == "<":
                        depth += 1
                        continue
                    if t["t"] == ">":
                        depth -= 1
                        if depth == 0:
                            break
                        continue
                    hdr.append(t["t"])
                self.eat(";")
                return {"k": "cimport", "header": "".join(hdr), **self.line_of(tok)}
            parts = [self.ident("import name")["t"]]
            while self.at(".", "::"):
                self.eat()
                parts.append(self.ident("import name")["t"])
            self.eat(";")
            return {"k": "import", "name": ".".join(parts), **self.line_of(tok)}
        if self.at("extern"):
            self.eat()
            if self.at_kind("str"):
                self.eat()
            ty = self.parse_type()
            name = self.ident("extern name")
            self.eat("(")
            params = self.parse_params()
            self.eat(")")
            if self.at("{"):
                body = self.parse_block()
                return {"k": "func", "name": name["t"], "type": ty, "params": params,
                        "body": body, **self.line_of(name)}
            self.eat(";")
            return {"k": "extern", "name": name["t"], "type": ty, "params": params,
                    **self.line_of(name)}
        if self.at("struct"):
            return self.parse_struct(exported, generics, tok)
        return self.parse_function(tok, top=True)

    def parse_generic_params(self):
        self.eat("<")
        names = []
        while not self.at(">"):
            if self.at("typename", "const"):
                self.eat()
            names.append(self.ident("generic parameter")["t"])
            if self.at(","):
                self.eat()
                continue
            break
        self.eat(">")
        return names

    def parse_struct(self, exported, generics, tok):
        self.eat("struct")
        name = self.ident("struct name")
        members = []
        self.eat("{")
        while not self.at("}"):
            start = self.i
            try:
                members.append(self.parse_member(name["t"]))
            except ParseError as e:
                self.recovered.append((e.tok.get("line", 0), "member: " + str(e)))
                self.i = max(self.i, start + 1)
                self.skip_to_sync()
        self.eat("}")
        if self.at(";"):
            self.eat()
        return {"k": "struct", "name": name["t"], "exported": exported,
                "generics": generics or [], "members": members, **self.line_of(name)}

    def parse_member(self, owner):
        tok = self.peek()
        if self.at("~"):
            self.eat()
            nm = self.ident("destructor name")
            self.eat("(")
            params = self.parse_params()
            self.eat(")")
            body = self.parse_block()
            return {"k": "dtor", "name": "~" + nm["t"], "params": params, "body": body,
                    **self.line_of(nm)}
        ty = self.parse_type()
        if self.at("("):
            # constructor: the type name is the struct name
            self.eat("(")
            params = self.parse_params()
            self.eat(")")
            body = self.parse_block()
            return {"k": "method", "name": owner, "type": ty, "params": params,
                    "body": body, "owner": owner, "ctor": True, **self.line_of(tok)}
        if self.at("operator"):
            self.eat()
            if self.at("["):
                self.eat()
                self.eat("]")
                op = "[]"
            else:
                op = self.eat()["t"]
            self.eat("(")
            params = self.parse_params()
            self.eat(")")
            body = self.parse_block()
            return {"k": "method", "name": "operator" + op, "type": ty, "params": params,
                    "body": body, "owner": owner, **self.line_of(tok)}
        name = self.ident("member name")
        if self.at("("):
            self.eat("(")
            params = self.parse_params()
            self.eat(")")
            body = self.parse_block()
            return {"k": "method", "name": name["t"], "type": ty, "params": params,
                    "body": body, "owner": owner, **self.line_of(name)}
        self.eat(";")
        return {"k": "field", "name": name["t"], "type": ty, **self.line_of(name)}

    def parse_function(self, tok, top=False):
        ty = self.parse_type()
        name = self.ident("function name")
        self.eat("(")
        params = self.parse_params()
        self.eat(")")
        body = self.parse_block()
        return {"k": "func", "name": name["t"], "type": ty, "params": params,
                "body": body, **self.line_of(name)}

    def parse_params(self):
        params = []
        if self.at(")"):
            return params
        while True:
            ptype = self.parse_type()
            name = None
            if self.at_kind("ident"):
                name = self.eat()["t"]
            default = None
            if self.at("="):
                self.eat()
                default = self.parse_expr()
            params.append({"type": ptype, "name": name})
            if self.at(","):
                self.eat()
                continue
            break
        return params

    TYPE_WORDS = {"unsigned", "signed", "long", "short", "int", "char", "double", "float"}
    PRIMS = {"void", "char", "short", "int", "long", "float", "double", "bool",
             "byte", "usize", "isize", "signed", "unsigned", "uint64", "uint32",
             "uint16", "uint8", "int64", "int32", "int16", "int8",
             "i8", "i16", "i32", "i64", "u8", "u16", "u32", "u64", "f32", "f64"}

    def is_type_start(self, tok):
        if tok["k"] != "ident":
            return False
        return True

    def parse_type(self):
        if self.at("const"):
            self.eat()
        tok = self.peek()
        if not self.is_type_start(tok):
            raise ParseError("expected a type, got %r" % (tok["t"],), tok)
        parts = [self.eat()["t"]]
        # multi-word primitives: unsigned long long, long long, unsigned int, ...
        while (parts[-1] in ("unsigned", "signed", "long", "short")
               and self.at_kind("ident") and self.peek()["t"] in self.TYPE_WORDS):
            parts.append(self.eat()["t"])
        while self.at("::", "."):
            sep = self.eat()["t"]
            parts.append(sep + self.ident("qualified name")["t"])
        ty = "".join(parts)
        if self.at("<"):
            ty += self.parse_type_args()
        while self.at("*", "&"):
            ty += self.eat()["t"]
            if self.at("lifetime"):
                self.eat()
                ty += "lifetime" + self.parse_type_args()
        return ty

    def parse_type_args(self):
        self.eat("<")
        depth = 1
        out = ["<"]
        while depth:
            tok = self.eat()
            if tok["t"] == "<":
                depth += 1
            elif tok["t"] == ">":
                depth -= 1
                if depth == 0:
                    out.append(">")
                    break
            elif tok["t"] == ">>":
                depth -= 2
                if depth < 0:
                    depth = 0
                out.append(">")
                if depth == 0:
                    break
                out.append(">")
                continue
            out.append(tok["t"])
        return "".join(out)

    # -- statements
    def parse_block(self):
        self.eat("{")
        stmts = []
        while not self.at("}"):
            if self.at_kind("eof"):
                raise ParseError("unterminated block", self.peek())
            stmts.append(self.parse_stmt())
        self.eat("}")
        return stmts

    def parse_stmt(self):
        tok = self.peek()
        start = self.i
        try:
            return self.parse_stmt_inner(tok)
        except ParseError as e:
            self.recovered.append((e.tok.get("line", 0), "stmt: " + str(e)))
            self.i = max(self.i, start + 1)
            self.skip_to_sync()
            return {"k": "error", "text": tok["t"], **self.line_of(tok)}

    def parse_stmt_inner(self, tok):
        if self.at("{"):
            return {"k": "block", "body": self.parse_block(), **self.line_of(tok)}
        if self.at(";"):
            self.eat()
            return {"k": "empty", **self.line_of(tok)}
        if self.at("if"):
            self.eat()
            self.eat("(")
            cond = self.parse_expr()
            self.eat(")")
            then = self.parse_stmt()
            els = None
            if self.at("else"):
                self.eat()
                els = self.parse_stmt()
            return {"k": "if", "cond": cond, "then": then, "els": els, **self.line_of(tok)}
        if self.at("while"):
            self.eat()
            self.eat("(")
            cond = self.parse_expr()
            self.eat(")")
            return {"k": "while", "cond": cond, "body": self.parse_stmt(),
                    **self.line_of(tok)}
        if self.at("return"):
            self.eat()
            val = None if self.at(";") else self.parse_expr()
            self.eat(";")
            return {"k": "return", "e": val, **self.line_of(tok)}
        if self.at("break", "continue"):
            kind = self.eat()["t"]
            self.eat(";")
            return {"k": kind, **self.line_of(tok)}
        if self.at("unsafe", "unverified"):
            kind = self.eat()["t"]
            return {"k": kind, "body": self.parse_block(), **self.line_of(tok)}
        decl = self.try_decl()
        if decl is not None:
            return decl
        e = self.parse_expr()
        if self.at("="):
            self.eat()
            rhs = self.parse_expr()
            self.eat(";")
            return {"k": "assign", "lhs": e, "rhs": rhs, **self.line_of(tok)}
        self.eat(";")
        return {"k": "expr", "e": e, **self.line_of(tok)}

    def scan_type(self, k=0):
        """Index just past a type starting at offset k, or None if there is none.

        A linear lookahead, used to decide "declaration or expression" and
        "cast or parenthesised expression" without backtracking. Backtracking
        here is exponential on nested parentheses.
        """
        tok = self.peek(k)
        if tok["k"] != "ident":
            return None
        k += 1
        while (self.peek(k)["k"] == "ident" and self.peek(k)["t"] in self.TYPE_WORDS
               and self.peek(k - 1)["t"] in ("unsigned", "signed", "long", "short")):
            k += 1
        while self.peek(k)["t"] in ("::", ".") and self.peek(k + 1)["k"] == "ident":
            k += 2
        if self.peek(k)["t"] == "<":
            depth = 0
            while True:
                t = self.peek(k)
                if t["k"] == "eof":
                    return None
                if t["t"] == "<":
                    depth += 1
                elif t["t"] == ">":
                    depth -= 1
                elif t["t"] == ">>":
                    depth -= 2
                elif t["t"] in (";", "{", "}"):
                    return None
                k += 1
                if depth <= 0:
                    break
        while self.peek(k)["t"] in ("*", "&"):
            k += 1
            if self.peek(k)["t"] == "lifetime":
                k += 1
                if self.peek(k)["t"] in ("<", "<="):
                    depth = 0
                    while True:
                        t = self.peek(k)
                        if t["k"] == "eof":
                            return None
                        if t["t"] == "<":
                            depth += 1
                        elif t["t"] == ">":
                            depth -= 1
                        k += 1
                        if depth <= 0:
                            break
        return k

    def scan_generic_call(self):
        """True when the "<" at the cursor opens args of a call: T<..>(...)"""
        depth = 0
        j = 0
        while True:
            tok = self.peek(j)
            if tok["k"] == "eof" or (depth == 0 and tok["t"] in (";", "{", "}", "(", ")")):
                return False
            if tok["t"] == "<":
                depth += 1
            elif tok["t"] == ">":
                depth -= 1
            elif tok["t"] == ">>":
                depth -= 2
            j += 1
            if depth <= 0:
                return self.peek(j)["t"] == "("

    def try_decl(self):
        save = self.i
        k = 0
        if self.at("const"):
            k = 1
        end = self.scan_type(k)
        if end is None:
            return None
        if not self.at_kind("ident") and self.peek(end)["k"] != "ident":
            return None
        if self.peek(end)["k"] != "ident" or self.peek(end + 1)["t"] not in ("=", ";", ",", "[", ")"):
            return None
        try:
            ty = self.parse_type()
        except ParseError:
            self.i = save
            return None
        decls = []
        while True:
            tok = self.ident("declared name")
            dims = []
            while self.at("["):
                self.eat()
                dims.append(self.parse_expr() if not self.at("]") else None)
                self.eat("]")
            init = None
            if self.at("="):
                self.eat()
                init = self.parse_expr()
            decls.append({"k": "decl", "type": ty, "name": tok["t"], "init": init,
                          "dims": dims, **self.line_of(tok)})
            if self.at(","):
                self.eat()
                continue
            break
        self.eat(";")
        if len(decls) == 1:
            return decls[0]
        return {"k": "decls", "items": decls, **self.line_of(decls[0])}

    # -- expressions
    BINARY = [
        ("||",),
        ("&&",),
        ("|",),
        ("^",),
        ("&",),
        ("==", "!="),
        ("<", ">", "<=", ">="),
        ("<<", ">>"),
        ("+", "-"),
        ("*", "/", "%"),
    ]

    def parse_expr(self):
        return self.parse_ternary()

    def parse_ternary(self):
        cond = self.parse_binary(0)
        if self.at("?"):
            tok = self.eat()
            then = self.parse_expr()
            self.eat(":")
            els = self.parse_expr()
            return {"k": "ternary", "cond": cond, "then": then, "els": els,
                    **self.line_of(tok)}
        return cond

    def parse_binary(self, level):
        if level >= len(self.BINARY):
            return self.parse_unary()
        left = self.parse_binary(level + 1)
        while self.peek()["t"] in self.BINARY[level]:
            op = self.eat()
            right = self.parse_binary(level + 1)
            left = {"k": "bin", "op": op["t"], "l": left, "r": right,
                    **self.line_of(op)}
        return left

    def parse_unary(self):
        tok = self.peek()
        if tok["t"] in ("&", "*", "!", "-", "+", "~"):
            self.eat()
            return {"k": "unary", "op": tok["t"], "e": self.parse_unary(),
                    **self.line_of(tok)}
        if tok["k"] == "ident" and tok["t"] in ("reinterpret_cast", "static_cast", "bitcast"):
            self.eat()
            self.eat("<")
            ty = self.parse_type()
            if self.at(">>"):
                here = self.t[self.i]
                self.t[self.i:self.i + 1] = [
                    {"k": "punct", "t": ">", "line": here["line"], "col": here["col"]},
                    {"k": "punct", "t": ">", "line": here["line"], "col": here["col"] + 1},
                ]
            self.eat(">")
            self.eat("(")
            e = self.parse_expr()
            self.eat(")")
            return {"k": "cast", "type": ty, "e": e, "builtin": True, **self.line_of(tok)}
        if tok["t"] == "sizeof":
            self.eat()
            if self.at("("):
                save = self.i
                self.eat("(")
                try:
                    ty = self.parse_type()
                    self.eat(")")
                    return {"k": "sizeof", "type": ty, **self.line_of(tok)}
                except ParseError:
                    self.i = save
            return {"k": "sizeof", "type": None, "e": self.parse_unary(),
                    **self.line_of(tok)}
        return self.parse_postfix()

    def parse_postfix(self):
        e = self.parse_primary()
        while True:
            tok = self.peek()
            if tok["t"] in (".", "->", "::"):
                self.eat()
                name = self.ident("member name")
                e = {"k": "member" if tok["t"] != "::" else "qual",
                     "base": e, "name": name["t"], "arrow": tok["t"] == "->",
                     **self.line_of(name)}
            elif tok["t"] == "[":
                self.eat()
                idx = self.parse_expr()
                self.eat("]")
                e = {"k": "index", "base": e, "idx": idx, **self.line_of(tok)}
            elif tok["t"] == "(":
                self.eat()
                args = []
                if not self.at(")"):
                    while True:
                        args.append(self.parse_expr())
                        if self.at(","):
                            self.eat()
                            continue
                        break
                self.eat(")")
                e = {"k": "call", "fn": e, "args": args, **self.line_of(tok)}
            else:
                return e

    def parse_primary(self):
        tok = self.eat()
        if tok["t"] == "(":
            # A cast is (Type)expr. Only try when the shape says "type": an
            # identifier followed by a closing bracket or a type suffix. Trying
            # every parenthesised expression is exponential on nested ().
            save = self.i
            head = self.peek()
            end = self.scan_type(0)
            if (head["k"] == "ident" and head["t"] not in ("this", "true", "false")
                    and end is not None and self.peek(end)["t"] == ")"):
                try:
                    ty = self.parse_type()
                    self.eat(")")
                    nxt = self.peek()
                    if nxt["k"] in ("ident", "num", "str") or nxt["t"] in (
                            "(", "&", "*", "!", "~", "this", "true", "false"):
                        return {"k": "cast", "type": ty, "e": self.parse_unary(),
                                **self.line_of(tok)}
                except ParseError:
                    pass
                self.i = save
            e = self.parse_expr()
            self.eat(")")
            return {"k": "paren", "e": e, **self.line_of(tok)}
        if tok["t"] == "this":
            return {"k": "this", **self.line_of(tok)}
        if tok["k"] == "num":
            return {"k": "num", "text": tok["t"], **self.line_of(tok)}
        if tok["k"] == "str":
            return {"k": "str", "text": tok["t"], **self.line_of(tok)}
        if tok["k"] == "ident":
            node = {"k": "ident", "name": tok["t"], **self.line_of(tok)}
            if self.at("<") and self.scan_generic_call():
                save = self.i
                try:
                    node["generic"] = self.parse_type_args()
                except ParseError:
                    self.i = save
            return node
        raise ParseError("unexpected %r" % (tok["t"],), tok)


def walk(node, fn):
    """Depth-first walk over any nested structure of dicts, lists and scalars."""
    if isinstance(node, dict):
        fn(node)
        for v in node.values():
            walk(v, fn)
    elif isinstance(node, list):
        for v in node:
            walk(v, fn)


def stats(items):
    acc = {"structs": 0, "fields": 0, "methods": 0, "funcs": 0, "externs": 0,
           "imports": 0, "unsafe": 0, "unverified": 0, "errors": 0, "decls": 0}

    def visit(node):
        k = node.get("k")
        if k == "struct":
            acc["structs"] += 1
        elif k == "field":
            acc["fields"] += 1
        elif k == "method":
            acc["methods"] += 1
        elif k == "func":
            acc["funcs"] += 1
        elif k == "extern":
            acc["externs"] += 1
        elif k == "import":
            acc["imports"] += 1
        elif k == "unsafe":
            acc["unsafe"] += 1
        elif k == "unverified":
            acc["unverified"] += 1
        elif k == "error":
            acc["errors"] += 1
        elif k == "decl":
            acc["decls"] += 1

    walk(items, visit)
    return acc


def parse_source(src, path="<src>"):
    toks = lex(src, path)
    p = Parser(toks, path)
    items = p.parse_program()
    return items, p.recovered


def parse_file(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        src = fh.read()
    items, recovered = parse_source(src, path)
    return items, recovered


def vyn_files(root, include_corpus=False):
    for dp, dn, fn in os.walk(root):
        if not include_corpus and "corpus" in dp.split(os.sep):
            continue
        for f in sorted(fn):
            if f.endswith(".vyn"):
                yield os.path.join(dp, f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--up", help="vyn checkout to read")
    ap.add_argument("--file", help="parse a single file and print its stats")
    ap.add_argument("--ast", action="store_true", help="dump the AST as JSON")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.file:
        items, rec = parse_file(a.file)
        if a.ast:
            print(json.dumps(items, indent=1))
            return 0
        print(json.dumps({"stats": stats(items), "recovered": len(rec)}, indent=2))
        for line, why in rec[:20]:
            print("  recovered %d: %s" % (line, why))
        return 0
    if not a.up:
        ap.error("one of --up or --file is required")
    report = {}
    total_rec = 0
    for tree in ("selfhost", "std"):
        root = os.path.join(a.up, tree)
        acc = {"files": 0, "ok": 0, "recovered": 0, "lexerrors": 0}
        st = {}
        for path in vyn_files(root):
            acc["files"] += 1
            try:
                items, rec = parse_file(path)
            except LexError as e:
                acc["lexerrors"] += 1
                print("  lex %s" % e)
                continue
            s = stats(items)
            for k, v in s.items():
                st[k] = st.get(k, 0) + v
            acc["recovered"] += len(rec)
            if rec:
                print("  %-52s recovered %d  first: %s" % (
                    os.path.relpath(path, root), len(rec), rec[0][1][:70]))
            else:
                acc["ok"] += 1
        acc["stats"] = st
        total_rec += acc["recovered"]
        report[tree] = acc
    if a.json:
        print(json.dumps(report, indent=2))
        return 0
    for tree, acc in report.items():
        st = acc["stats"]
        print("%-9s files=%d clean=%d recovered=%d lexerrors=%d" % (
            tree, acc["files"], acc["ok"], acc["recovered"], acc["lexerrors"]))
        print("  structs=%d fields=%d methods=%d funcs=%d externs=%d imports=%d" % (
            st.get("structs", 0), st.get("fields", 0), st.get("methods", 0),
            st.get("funcs", 0), st.get("externs", 0), st.get("imports", 0)))
        print("  unsafe=%d unverified=%d decls=%d errors=%d" % (
            st.get("unsafe", 0), st.get("unverified", 0), st.get("decls", 0),
            st.get("errors", 0)))
    return 0 if total_rec == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())