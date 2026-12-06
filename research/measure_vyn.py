"""Measure a Vyn checkout without writing to it (READ ONLY).

Prints the numbers the Loki extension plan quotes: source size, `unsafe { }`
blocks, syntax density, and optionally how many files the Loki front-end can
parse.

    python research/measure_vyn.py --up D:\\tmp\\vyn-upstream
    python research/measure_vyn.py --up D:\\tmp\\vyn-upstream --check --json
"""

import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
L1 = os.path.join(ROOT, "heimdall_l1.py")
NL = chr(10)
BS = chr(92)


def strip_comments_and_strings(src):
    """Blank comments, string literals and char literals; keep offsets.

    Char literals matter: without them, the char literal in
    `c != '"'` (emitter.vyn:1064) opens a string that runs for 30 lines and
    hides a real unsafe block. Block comments matter for the same reason.
    """
    out = []
    i = 0
    n = len(src)
    quote = None
    while i < n:
        c = src[i]
        if quote is not None:
            if c == BS:
                out.append(" ")
                i += 1
                if i < n:
                    out.append(src[i] if src[i] == NL else " ")
                    i += 1
                continue
            if c == quote:
                quote = None
            out.append(c if c == NL else " ")
            i += 1
            continue
        if c in (chr(34), chr(39)):
            quote = c
            out.append(" ")
            i += 1
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            while i < n and src[i] != NL:
                out.append(" ")
                i += 1
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            end = src.find("*/", i + 2)
            end = n if end < 0 else end + 2
            while i < end:
                out.append(src[i] if src[i] == NL else " ")
                i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def vyn_files(root, include_corpus=False):
    for dp, dn, fn in os.walk(root):
        if not include_corpus and "corpus" in dp.split(os.sep):
            continue
        for f in sorted(fn):
            if f.endswith(".vyn"):
                yield os.path.join(dp, f)


PATS = [
    ("unsafe {", r"\bunsafe\s*\{"),
    ("unverified {", r"\bunverified\s*\{"),
    ("#pragma", r"^\s*#pragma\b"),
    ("export module", r"^\s*export\s+module\b"),
    ("export struct", r"^\s*export\s+struct\b"),
    ("import", r"^\s*import\b"),
    ("cast (T*)", r"\(\s*[A-Za-z_][A-Za-z0-9_]*\s*\*\s*\)"),
    ("pointer type T*", r"\b(char|int|long|short|float|double|void|bool|byte|usize)\s*\*(?!\*)"),
    ("generic Name<T>", r"\b[A-Za-z_][A-Za-z0-9_]*\s*<\s*[A-Za-z_]"),
    ("lifetime<$a>", r"\blifetime\s*<"),
    ("template<", r"\btemplate\s*<"),
    ("nullptr", r"\bnullptr\b"),
    ("move(", r"\bmove\s*\("),
]


def measure_tree(root, include_corpus=False):
    files = list(vyn_files(root, include_corpus))
    acc = {"files": len(files), "loc": 0}
    for name, rx in PATS:
        acc[name] = 0
    acc["extern C"] = 0
    for p in files:
        with open(p, encoding="utf-8", errors="replace") as fh:
            src = fh.read()
        acc["loc"] += src.count(NL)
        acc["extern C"] += len(re.findall(r"\bextern\s+" + chr(34) + "C" + chr(34), src))
        code = strip_comments_and_strings(src)
        for name, rx in PATS:
            acc[name] += len(re.findall(rx, code, re.M))
    return acc


def parse_check(root):
    """Run the Heimdall Vyn front-end over the tree (read only).

    Clean means: the lexer accepted the file and every statement parsed
    without recovery. The unsafe/unverified counts are a cross-check: the AST
    has to reproduce the regex count of the same tree.
    """
    sys.path.insert(0, ROOT)
    import vyn_front
    files = []
    for tree, corpus in (("selfhost", False), ("std", True)):
        files.extend(vyn_files(os.path.join(root, tree), include_corpus=corpus))
    clean = 0
    recovered = 0
    lexerrors = []
    st = {}
    for p in files:
        try:
            items, rec = vyn_front.parse_file(p)
        except vyn_front.LexError as e:
            lexerrors.append(os.path.relpath(p, root))
            print("  lex %s" % e)
            continue
        s = vyn_front.stats(items)
        for k, v in s.items():
            st[k] = st.get(k, 0) + v
        recovered += len(rec)
        if not rec:
            clean += 1
    return {"files": len(files), "clean": clean, "recovered": recovered,
            "lexerrors": lexerrors, "unsafe": st.get("unsafe", 0),
            "unverified": st.get("unverified", 0),
            "statements": st.get("decls", 0) + st.get("unsafe", 0)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--up", required=True, help="vyn checkout to read (never written)")
    ap.add_argument("--check", action="store_true", help="run the Loki front-end too")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    out = {"selfhost": measure_tree(os.path.join(a.up, "selfhost")),
           "std": measure_tree(os.path.join(a.up, "std"), include_corpus=True),
           "corpus": measure_tree(os.path.join(a.up, "selfhost", "corpus"), include_corpus=True)}
    if a.check:
        out["parse"] = parse_check(a.up)
    if a.json:
        print(json.dumps(out, indent=2))
        return 0
    for tree in ("selfhost", "std", "corpus"):
        m = out[tree]
        print("%-9s files=%d loc=%d" % (tree, m["files"], m["loc"]))
        for name, _ in PATS:
            print("  %-18s %d" % (name, m[name]))
        print("  %-18s %d" % ("extern C(raw)", m["extern C"]))
    if a.check:
        pr = out["parse"]
        print("parse: %d/%d files clean, %d statements recovered, %d lex errors"
              % (pr["clean"], pr["files"], pr["recovered"], len(pr["lexerrors"])))
        print("  ast unsafe=%d unverified=%d" % (pr["unsafe"], pr["unverified"]))
        for f in pr["lexerrors"]:
            print("  lex failed", f)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())