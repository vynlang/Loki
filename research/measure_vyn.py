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
    out = []
    i = 0
    n = len(src)
    instr = False
    while i < n:
        c = src[i]
        if instr:
            if c == BS:
                out.append(" ")
                i += 1
                if i < n:
                    out.append(src[i] if src[i] == NL else " ")
                    i += 1
                continue
            if c == chr(34):
                instr = False
            out.append(c if c == NL else " ")
            i += 1
            continue
        if c == chr(34):
            instr = True
            out.append(" ")
            i += 1
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            while i < n and src[i] != NL:
                out.append(" ")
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
    ok, bad = [], []
    for p in vyn_files(root):
        r = subprocess.run([sys.executable, L1, "--check", p],
                           capture_output=True, text=True)
        (ok if r.returncode == 0 else bad).append(os.path.relpath(p, root))
    return {"parsed": len(ok), "failed": len(bad), "failures": bad[:10]}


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
        print("parse: %d ok, %d failed" % (out["parse"]["parsed"], out["parse"]["failed"]))
        for f in out["parse"]["failures"]:
            print("  failed", f)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())