"""Compare Heimdall's Vyn token stream with the upstream driver (READ ONLY).

The driver can dump its lexer output with `--lex`. Heimdall has its own Vyn
lexer, so the two can be compared token by token: same line, same column,
same spelling. This is the check that turns "44/44 files parse" into
"the lexer agrees with the compiler that produced the corpus".

    python research/ast_diff.py --up D:\\tmp\\vyn-upstream --copy D:\\tmp\\loki-ast

`--copy` must be a writable copy of `selfhost/` + `std/`: the driver writes
a `.vym` module interface next to every file it compiles, and the checkout
itself is never written to.
"""

import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import vyn_front

RX = re.compile(r"^(\d+):(\d+)\t(\S+)\t'(.*)'$")


def driver_tokens(driver, path, incs, cwd):
    cmd = [driver, "--lex", path]
    for d in incs:
        cmd += ["-I", d]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd,
                       encoding="utf-8", errors="replace")
    toks = []
    for line in r.stdout.splitlines():
        m = RX.match(line)
        if m:
            toks.append((int(m.group(1)), int(m.group(2)), m.group(4)))
    return toks, r.returncode, (r.stderr or "")


def mine_tokens(src, path):
    """Heimdall tokens, with `#pragma ...` split the way the driver splits it."""
    lines = src.split(chr(10))
    out = []
    for t in vyn_front.lex(src, path):
        if t["k"] == "eof":
            continue  # the driver does not print an end-of-file sentinel
        if t["k"] == "directive":
            # The driver splits "#pragma vyn cnumber" into four tokens and
            # puts '#' and 'pragma' on adjacent columns (no space after '#').
            text = lines[t["line"] - 1]
            i = t["col"] - 1
            while i < len(text) and text[i] == "#":
                out.append((t["line"], i + 1, "#"))
                i += 1
            while i < len(text):
                if text[i] == " ":
                    i += 1
                    continue
                j = i
                while j < len(text) and text[j] not in " \t":
                    j += 1
                out.append((t["line"], i + 1, text[i:j]))
                i = j
        else:
            out.append((t["line"], t["col"], t["t"]))
    # The driver counts columns in UTF-8 bytes (an em dash shifts the rest of
    # the line by two). Convert ours so the comparison is about tokens, not
    # about two defensible definitions of "column".
    fixed = []
    for lno, colno, text in out:
        raw = lines[lno - 1] if lno - 1 < len(lines) else ""
        byte_col = len(raw[:colno - 1].encode("utf-8")) + 1
        fixed.append((lno, byte_col, text))
    return fixed


RX_DECL = re.compile(r"^\s+return\s+.+?\s(\w+)\(", re.M)


def driver_decls(driver, path, incs, cwd):
    """Declaration names the driver prints for a module interface.

    On a module file `--ast` prints the interface, not the body tree: every
    extern declaration the module exports. That is still a check: those names
    must exist in our AST too.
    """
    r = subprocess.run([driver, "--ast", path] + sum((["-I", d] for d in incs), []),
                       capture_output=True, text=True, cwd=cwd,
                       encoding="utf-8", errors="replace")
    names = RX_DECL.findall(r.stdout)
    ok = "error" not in (r.stderr or "").lower()
    return names, ok


def mine_decl_names(items):
    names = set()
    for it in items:
        for k in ("name",):
            if it.get(k):
                names.add(it[k])
    vyn_front.walk(items, lambda n: names.add(n["name"]) if n.get("name") else None)
    return names


def compare(up, copy, driver):
    incs = [os.path.join(copy, "selfhost"), os.path.join(copy, "std")]
    files = []
    for tree in ("selfhost", "std"):
        for p in vyn_front.vyn_files(os.path.join(copy, tree), include_corpus=(tree == "std")):
            if os.sep + "corpus" + os.sep in p:
                continue
            files.append(p)
    # Determinism: the driver writes a .vym interface next to each source and
    # later files can resolve imports through those, so leftover files from an
    # earlier run would change the numbers. Clean, then warm up in passes so
    # every module sees its imports before the measured pass.
    for p in files:
        v = os.path.splitext(p)[0] + ".vym"
        if os.path.exists(v):
            os.remove(v)
    for _ in range(3):
        for p in files:
            driver_decls(driver, p, incs, copy)

    res = {"files": len(files), "compared": 0, "skipped": [], "tokens": 0,
           "match": 0, "diff_files": [], "samples": {},
           "ast_files": 0, "ast_decls": 0, "ast_missing": [], "ast_skipped": [],
           "ast_errors": []}
    for p in files:
        rel = os.path.relpath(p, copy)
        src = open(p, encoding="utf-8", errors="replace").read()
        theirs, rc, err = driver_tokens(driver, p, incs, copy)
        if not theirs:
            res["skipped"].append(rel)
            continue
        ours = mine_tokens(src, p)
        res["compared"] += 1
        res["tokens"] += len(theirs)
        n = min(len(ours), len(theirs))
        bad = [i for i in range(n) if ours[i] != theirs[i]]
        names, ast_ok = driver_decls(driver, p, incs, copy)
        if not ast_ok:
            res["ast_errors"].append(rel)
        elif not names:
            res["ast_skipped"].append(rel)
        if names:
            items, _ = vyn_front.parse_file(p)
            have = mine_decl_names(items)
            res["ast_files"] += 1
            res["ast_decls"] += len(names)
            for nm in names:
                if nm not in have:
                    res["ast_missing"].append("%s:%s" % (rel, nm))
        if len(ours) == len(theirs) and not bad:
            res["match"] += 1
            continue
        res["diff_files"].append(rel)
        res["samples"][rel] = {
            "len_mine": len(ours), "len_driver": len(theirs),
            "first": [(ours[i], theirs[i]) for i in bad[:3]] or
                     [(ours[n - 1] if n else None, theirs[n - 1] if n else None)],
        }
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--up", required=True, help="pinned vyn checkout (read only)")
    ap.add_argument("--copy", required=True, help="writable copy the driver may write .vym into")
    ap.add_argument("--driver", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    up = os.path.abspath(a.up)
    copy = os.path.abspath(a.copy)
    if up == copy or copy.startswith(up + os.sep):
        print("refusing: --copy must be outside the checkout (the driver writes .vym files)")
        return 2
    res = compare(up, copy, a.driver)
    status = subprocess.run(["git", "-C", up, "status", "--porcelain"],
                            capture_output=True, text=True).stdout.strip()
    res["checkout_dirty"] = status
    if a.json:
        print(json.dumps(res, indent=2))
        return 0
    print("compared %d/%d files, %d tokens" % (res["compared"], res["files"], res["tokens"]))
    print("exact token match: %d files" % res["match"])
    print("skipped (driver printed no tokens): %d" % len(res["skipped"]))
    print("interface decls: %d in %d files, missing from our AST: %d"
          % (res["ast_decls"], res["ast_files"], len(res["ast_missing"])))
    print("  %d files export no functions, %d files the driver could not dump"
          % (len(res["ast_skipped"]), len(res["ast_errors"])))
    for m in res["ast_missing"][:5]:
        print("  missing", m)
    for rel, s in list(res["samples"].items())[:5]:
        print("  %s  mine=%d driver=%d" % (rel, s["len_mine"], s["len_driver"]))
        for m, d in s["first"]:
            print("    mine=%s driver=%s" % (m, d))
    print("checkout dirty lines: %d" % len([l for l in status.split(chr(10)) if l]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
