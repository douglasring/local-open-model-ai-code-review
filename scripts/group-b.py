#!/usr/bin/env python3
"""The facts about each file, first half (group-b3.py is the second).

Run from the trial folder: python3 group-b.py
Reads groups/files.csv (from group-a.py) and code/; calls read-php.php (B1) in
batches of 200 files; writes groups/facts.csv (file,line,kind,name,detail) and
groups/unresolved.csv (file,line,kind,text). Facts are taken for own files; for
borrowed and generated files only calls and defines. Python 3, standard library
only. Nothing from code/ is ever run: B1 only splits text into tokens, and this
script only reads the token lists B1 prints.
"""
import csv
import json
import os
import re
import subprocess
import sys

CODE = "code"
B1_CMD = ["php", "-d", "short_open_tag=1", "-d", "memory_limit=-1", "read-php.php"]
BATCH = 200

INPUT_VARS = ("$_GET", "$_POST", "$_REQUEST", "$_COOKIE", "$_FILES", "$_SERVER")
INCLUDE_TYPES = {"T_INCLUDE", "T_INCLUDE_ONCE", "T_REQUIRE", "T_REQUIRE_ONCE"}
CLASS_LIKE = {"T_CLASS": "class", "T_TRAIT": "trait",
              "T_INTERFACE": "interface", "T_ENUM": "enum"}
DEF_TYPES = {"T_FUNCTION"} | set(CLASS_LIKE)
SKIP_STMT_TYPES = INCLUDE_TYPES | DEF_TYPES | {
    "T_NAMESPACE", "T_USE", "T_DECLARE", "T_CONST"}
NOISE = {"T_WHITESPACE", "T_COMMENT", "T_DOC_COMMENT", "T_OPEN_TAG"}
NEW_WORDS = {"match", "enum", "readonly", "fn"}  # words added to PHP after 2018
ASSIGN_TYPES = {"=", "T_PLUS_EQUAL", "T_MINUS_EQUAL", "T_MUL_EQUAL",
                "T_DIV_EQUAL", "T_MOD_EQUAL", "T_POW_EQUAL", "T_CONCAT_EQUAL",
                "T_AND_EQUAL", "T_OR_EQUAL", "T_XOR_EQUAL", "T_SL_EQUAL",
                "T_SR_EQUAL", "T_COALESCE_EQUAL"}
NOT_ASSIGN = {"T_IS_EQUAL", "T_IS_NOT_EQUAL", "T_IS_IDENTICAL",
              "T_IS_NOT_IDENTICAL", "T_IS_SMALLER_OR_EQUAL",
              "T_IS_GREATER_OR_EQUAL", "T_DOUBLE_ARROW", "T_SPACESHIP",
              "T_COALESCE"}
METHOD_OPS = {"T_OBJECT_OPERATOR", "T_NULLSAFE_OBJECT_OPERATOR",
              "T_DOUBLE_COLON"}


def strip_quotes(s):
    inner = s[1:-1] if len(s) >= 2 and s[0] in "'\"" and s[-1] == s[0] else s
    return re.sub(r"\\([\\'\"])", r"\1", inner)


def join_texts(texts):
    out = ""
    for t in texts:
        if out and re.match(r"\w", out[-1]) and re.match(r"\w", t[:1]):
            out += " "
        out += t
    return out


def resolve(rel, path, code_set):
    """Try the file's own folder, then the top of code/, then the base name."""
    p = path.replace("\\", "/").lstrip("/")
    if not p:
        return None
    for cand in (os.path.normpath(os.path.join(os.path.dirname(rel), p)),
                 os.path.normpath(p)):
        if cand in code_set:
            return cand
    hits = [f for f in sorted(code_set)
            if os.path.basename(f) == os.path.basename(p)]
    return hits[0] if len(hits) == 1 else None


def read_tokens(paths):
    """Call B1 in batches; return ({rel: tokens}, {rel: error})."""
    toks, errors = {}, {}
    for start in range(0, len(paths), BATCH):
        chunk = paths[start:start + BATCH]
        data = "\n".join(os.path.join(CODE, p) for p in chunk) + "\n"
        try:
            proc = subprocess.run(B1_CMD, input=data, capture_output=True,
                                  text=True)
        except FileNotFoundError:
            sys.exit("group-b.py: php not found; B1 needs PHP on this machine")
        if proc.returncode != 0:
            sys.exit("group-b.py: read-php.php failed:\n" + proc.stderr.strip())
        for line in proc.stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            rel = os.path.relpath(rec["file"], CODE)
            if "error" in rec:
                errors[rel] = rec["error"]
            else:
                toks[rel] = [(t[0], t[1], t[2]) for t in rec["tokens"]]
    return toks, errors


def analyze(rel, toks, label, code_set, facts, unres):
    own = label == "own"
    n = len(toks)
    depth = 0            # brace depth
    paren = 0            # paren depth
    unset_stack = []     # inner paren depths of open unset( calls
    bodies = set()       # brace depths that open a function or class body
    pending_def = False  # a def was seen; its next "{" opens a body
    stmt = []            # significant tokens of the current top-level statement
    page_done = False
    def_name_at = -1     # index of the name token of the definition just seen

    def sig(i):
        while i < n and toks[i][0] in NOISE:
            i += 1
        return i

    def prev_sig(i):
        j = i - 1
        while j >= 0 and toks[j][0] in NOISE:
            j -= 1
        return j

    def in_body():
        return any(depth >= b for b in bodies)

    def emit(kind, line, name="", detail=""):
        facts.append([rel, line, kind, name, detail])

    def page(line, text_mode):
        nonlocal page_done
        if own and not page_done:
            page_done = True
            emit("page", line, "", "page text" if text_mode else "runnable code")

    def eval_stmt():
        types = {t[0] for t in stmt}
        if types and not (types & SKIP_STMT_TYPES):
            page(stmt[0][2], bool(types & {"T_ECHO", "T_PRINT",
                                           "T_OPEN_TAG_WITH_ECHO"}))

    def index_key(i):
        """Key of VAR[...] starting at i: (key or "*", index of key token)."""
        j = sig(i + 1)
        if j < n and toks[j][1] == "[":
            j2 = sig(j + 1)
            if j2 < n:
                if toks[j2][0] == "T_CONSTANT_ENCAPSED_STRING":
                    return strip_quotes(toks[j2][1]), j2
                return "*", j2
        return "*", i

    def include_from(i, line):
        """Parse the expression after an include word; emit calls or unresolved."""
        expr, d = [], 0
        j = sig(i + 1)
        while j < n:
            t = toks[j]
            if t[0] == "T_CLOSE_TAG" or (d == 0 and t[1] in (";", ",", ")", "]")):
                break
            if t[1] in ("(", "["):
                d += 1
            elif t[1] in (")", "]"):
                d -= 1
            expr.append(t)
            j = sig(j + 1)
        if expr and expr[0][1] == "(" and expr[-1][1] == ")":  # wrapping parens
            dd, wraps = 0, True
            for k, t in enumerate(expr):
                if t[1] == "(":
                    dd += 1
                elif t[1] == ")":
                    dd -= 1
                    if dd == 0 and k != len(expr) - 1:
                        wraps = False
                        break
            if wraps:
                expr = expr[1:-1]
        written = join_texts([t[1] for t in expr])
        parts, ok, k = [], True, 0
        while k < len(expr):
            typ, txt = expr[k][0], expr[k][1]
            if typ == "T_CONSTANT_ENCAPSED_STRING":
                inner = strip_quotes(txt)
                if txt[0] == '"' and re.search(r"\$", inner):
                    ok = False  # interpolated: a variable in the path
                    break
                parts.append(inner)
            elif typ == "T_DIR":  # __DIR__
                pass
            elif typ == "T_STRING" and txt == "dirname" and \
                    k + 3 < len(expr) and expr[k + 1][1] == "(" and \
                    expr[k + 2][0] == "T_FILE" and expr[k + 3][1] == ")":
                k += 3  # dirname(__FILE__)
            elif typ == "T_CONCAT" or txt == ".":
                pass
            else:
                ok = False
                break
            k += 1
        if ok and parts:
            target = resolve(rel, "".join(parts), code_set)
            if target:
                emit("calls", line, target, written)
                return
        # The path starts with something that cannot be read here (a variable, a setting, a
        # constant) but ends in plain text naming a file. If exactly one code file's path ends
        # that way, that is the file. General rule, added after the first run on real
        # code resolved under half of the include lines.
        tail = ""
        for typ2, txt2, _ in reversed(expr):
            if typ2 == "T_CONSTANT_ENCAPSED_STRING":
                inner = strip_quotes(txt2)
                if txt2[0] == '"' and "$" in inner:
                    inner = re.split(r"\$\{?[A-Za-z_][A-Za-z0-9_\[\]'\->]*\}?", inner)[-1]
                    tail = inner + tail
                    break
                tail = inner + tail
            elif typ2 == "T_ENCAPSED_AND_WHITESPACE":
                tail = txt2 + tail
            elif txt2 in (".", '"'):
                continue
            else:
                break
        tail = tail.replace("\\", "/").lstrip("/")
        while tail.startswith("../") or tail.startswith("./"):
            tail = tail.split("/", 1)[1]
        if tail and re.search(r"\.[A-Za-z0-9_]+$", tail):
            hits = [c for c in code_set if c == tail or c.endswith("/" + tail)]
            if len(hits) == 1:
                emit("calls", line, hits[0], (written + "  [matched by its ending]").strip())
                return
        unres.append([rel, line, "calls", written or "(no readable path)"])

    i = 0
    while i < n:
        typ, txt, line = toks[i]
        if typ == "T_INLINE_HTML":
            if txt.strip() and not in_body():
                page(line, True)
        elif typ in NOISE:
            pass
        elif typ == "T_CLOSE_TAG":
            eval_stmt()
            stmt.clear()
        elif txt == "(":
            p = prev_sig(i)
            if p >= 0 and toks[p][0] == "T_UNSET":
                unset_stack.append(paren + 1)
            paren += 1
        elif txt == ")":
            if unset_stack and unset_stack[-1] == paren:
                unset_stack.pop()
            paren -= 1
        elif txt == "{":
            eval_stmt()
            stmt.clear()
            depth += 1
            if pending_def:
                bodies.add(depth)
                pending_def = False
        elif txt == "}":
            eval_stmt()
            stmt.clear()
            pending_def = False
            if depth in bodies:
                bodies.discard(depth)
            depth -= 1
        elif txt == ";":
            eval_stmt()
            stmt.clear()
            pending_def = False
        elif typ == "T_VARIABLE" and txt == "$_SESSION":
            key, kidx = index_key(i)
            kind = "flag-check"
            if unset_stack and paren >= unset_stack[-1]:
                kind = "flag-clear"
            else:
                a = sig(kidx + 1)
                if a < n and toks[a][1] == "]":
                    a = sig(a + 1)
                if a < n and (toks[a][0] == "=" or
                              (toks[a][0] in ASSIGN_TYPES and
                               toks[a][0] not in NOT_ASSIGN)):
                    kind = "flag-set"
            emit(kind, line, key or "*")
        elif own and typ == "T_VARIABLE" and txt in INPUT_VARS:
            key, _ = index_key(i)
            emit("input", line, key or "*")
        elif typ == "T_FUNCTION":
            j = sig(i + 1)
            if j < n and toks[j][1] == "&":
                j = sig(j + 1)
            pending_def = True
            if not in_body():
                stmt.append(toks[i])     # so a statement that defines is not taken for page code
            if j < n and toks[j][1] != "(" and re.match(r"[A-Za-z_]", toks[j][1]):
                def_name_at = j          # the name being defined is not a use of it
                emit("defines", toks[j][2], toks[j][1],
                     "method" if in_body() else "function")
        elif typ == "T_FN":
            pending_def = True
            if not in_body():
                stmt.append(toks[i])
        elif typ in CLASS_LIKE:
            p = prev_sig(i)
            ptyp = toks[p][0] if p >= 0 else ""
            j = sig(i + 1)
            if ptyp == "T_DOUBLE_COLON":     # Foo::class
                pass
            elif ptyp == "T_NEW" or (j < n and toks[j][1] in ("(", "{")):
                pending_def = True           # anonymous class
            elif j < n and re.match(r"[A-Za-z_]", toks[j][1]):
                pending_def = True
                if not in_body():
                    stmt.append(toks[i])
                emit("defines", toks[j][2], toks[j][1], CLASS_LIKE[typ])
        else:
            p = prev_sig(i)
            ptyp = toks[p][0] if p >= 0 else ""
            nxt = sig(i + 1)
            is_word = typ == "T_STRING" or (
                typ.startswith("T_") and re.match(r"[A-Za-z_]", txt))
            if ptyp in METHOD_OPS and is_word:
                if own and nxt < n and toks[nxt][1] == "(":
                    emit("uses", line, txt, "method")
            elif own and nxt < n and toks[nxt][1] == "(" and ptyp != "T_NEW" and i != def_name_at:
                if typ == "T_STRING" or (txt in NEW_WORDS and typ != "T_FN"):
                    emit("uses", line, txt, "")
            if typ in INCLUDE_TYPES:
                include_from(i, line)
            if not in_body():
                stmt.append(toks[i])
        i += 1


def cross_checks(entries, facts, unres, toks):
    per = {}
    unres_calls = {}     # includes already listed as not worked out are not a disagreement
    for u in unres:
        if u[2] == "calls":
            unres_calls[u[0]] = unres_calls.get(u[0], 0) + 1
    for r in facts:
        per.setdefault(r[0], {}).setdefault(r[2], 0)
        per[r[0]][r[2]] += 1
    for rel, _ in entries:
        t = toks.get(rel)
        if t is None:
            continue
        s = "".join(x[1] for x in t
                    if x[0] not in ("T_WHITESPACE", "T_COMMENT", "T_DOC_COMMENT"))
        k = per.get(rel, {})
        checks = [
            ("session", len(re.findall(r"\$_SESSION\b", s)),
             k.get("flag-set", 0) + k.get("flag-clear", 0) +
             k.get("flag-check", 0)),
            ("input", len(re.findall(r"\$_(?:GET|POST|REQUEST|COOKIE|FILES|SERVER)\b", s)),
             k.get("input", 0)),
            ("include", len(re.findall(r"\b(?:include_once|require_once|include|require)\b", s)),
             k.get("calls", 0) + unres_calls.get(rel, 0)),
        ]
        for name, n_text, n_facts in checks:
            if n_facts < n_text:
                unres.append([rel, 0, "cross-check",
                              "%s: facts=%d, text=%d" % (name, n_facts, n_text)])


def main():
    files_csv = os.path.join("groups", "files.csv")
    if not os.path.exists(files_csv):
        sys.exit("group-b.py: %s not found - run group-a.py first" % files_csv)
    entries, seen = [], set()
    with open(files_csv, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rel = row["file"].replace("\\", "/")
            if rel and rel not in seen:
                seen.add(rel)
                entries.append((rel, row["label"]))
    if not entries:
        sys.exit("group-b.py: no files listed in %s" % files_csv)
    code_set = {rel for rel, _ in entries}
    toks, errors = read_tokens(sorted(code_set))
    facts, unres = [], []
    for rel, label in entries:
        t = toks.get(rel)
        if t is None:
            unres.append([rel, 0, "error", errors.get(rel, "B1 gave no tokens")])
            continue
        analyze(rel, t, label, code_set, facts, unres)
    # A file whose only top-level lines call other files, and that no file calls, is still a page
    # a visitor can open (added after the first test: such a file was being left out).
    called = {r[3] for r in facts if r[2] == "calls"}
    has_page = {r[0] for r in facts if r[2] == "page"}
    asks = {}
    for r in facts:
        if r[2] == "calls":
            asks.setdefault(r[0], r[1])
    for u in unres:
        if u[2] == "calls":
            asks[u[0]] = min(asks.get(u[0], u[1]), u[1])
    labels = dict(entries)
    for rel in sorted(asks):
        if labels.get(rel) == "own" and rel not in has_page and rel not in called:
            facts.append([rel, asks[rel], "page", "", "only calls other files; nothing calls it"])
    cross_checks(entries, facts, unres, toks)
    facts.sort(key=lambda r: (r[0], r[1], r[2], r[3], r[4]))
    unres.sort(key=lambda r: (r[0], r[1], r[2], r[3]))
    with open(os.path.join("groups", "facts.csv"), "w", newline="",
              encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file", "line", "kind", "name", "detail"])
        w.writerows(facts)
    with open(os.path.join("groups", "unresolved.csv"), "w", newline="",
              encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file", "line", "kind", "text"])
        w.writerows(unres)
    counts = {}
    for r in facts:
        counts[r[2]] = counts.get(r[2], 0) + 1
    print("facts.csv: %d rows (%s)" % (
        len(facts), ", ".join("%s=%d" % kv for kv in sorted(counts.items()))))
    print("unresolved.csv: %d rows" % len(unres))


if __name__ == "__main__":
    main()
