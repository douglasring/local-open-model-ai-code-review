#!/usr/bin/env python3
"""The "more facts" pass for the group model.

The program under review lives read-only in code/. Round 2 groups the files that
interact so that a review can see a problem that sits between files. The groups built
from these facts are given to the reviewing models.

This script is the second half of the step that writes down the facts about each file
(group-b.py is the first half). Below, B1 means read-php.php and B2 means group-b.py.
It does NOT re-do what group-b.py does (calls, defines, uses, input, flags, page). Its output covers the remaining fact kinds:

    table-save / table-read   - the tables a file writes to / reads from
    key                       - a setting key: a call to an own function with a
                                string first argument, $GLOBALS[KEY] (set or use),
                                or define(KEY)
    sends-to                  - a form action / link / src / url: / location that
                                points at a code file
    disk-save / disk-open /
    disk-run                  - places the program saves a file to, opens one from,
                                or runs one (an include/require whose path is not a
                                plain literal)
    danger-db / danger-system/
    danger-output             - the dangerous spots (database, system, output)
    gate                      - a sign-in gate (a flag-check followed within 8 lines
                                by a redirect)

Run from the trial folder, after group-b.py:
    python3 group-b3.py

Reads only:
    groups/files.csv   (file,label,why,lines,bytes)  - the own files to work on
    groups/facts.csv   (file,line,kind,name,detail)  - the `defines` and `calls`
                       facts, plus the `flag-check` facts used for the gate test
    code/              - read-only source text, never included, evaluated or run
    read-php.php       - B1, the PHP tokenizer reader (PHP 8.6)

Writes:
    groups/facts-more.csv      (file,line,kind,name,detail)      sorted
    groups/unresolved-more.csv (file,line,kind,text)             sorted

B1 is called exactly as B2 calls it: `php -d short_open_tag=1 read-php.php`, the
file names on standard input (one per line), one JSON line per file whose tokens are
[TYPE, TEXT, LINE]. Own files only. Python 3, standard library only. Deterministic,
no randomness, nothing in code/ is changed.
"""
import csv, json, os, posixpath, re, subprocess, sys
from pathlib import Path

CODE = "code"
GROUPS = "groups"
FILES_CSV = os.path.join(GROUPS, "files.csv")
FACTS_CSV = os.path.join(GROUPS, "facts.csv")
OUT_FACTS = os.path.join(GROUPS, "facts-more.csv")
OUT_UNRESOLVED = os.path.join(GROUPS, "unresolved-more.csv")

PHP = "php"
B1 = "read-php.php"
BATCH = 200                       # files per B1 call, as B2 does

# Tokens the scanner treats as insignificant between code tokens.
SKIP = {"T_WHITESPACE", "T_COMMENT", "T_DOC_COMMENT", "T_OPEN_TAG", "T_CLOSE_TAG"}
STRING_TYPES = {"T_CONSTANT_ENCAPSED_STRING", "T_ENCAPSED_AND_WHITESPACE", "T_ENCAPSED_STRING"}
LITERAL_TYPES = {"T_CONSTANT_ENCAPSED_STRING", "T_LNUMBER", "T_DNUMBER",
                 "T_ENCAPSED_AND_WHITESPACE"}
ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", ".=", "%=", "&=", "|=", "^=", "**=", "??="}

SQL_KEYWORD = re.compile(r"(?i)(\bINSERT\s+INTO|\bREPLACE\s+INTO|\bDELETE\s+FROM"
                         r"|\bUPDATE|\bFROM|\bJOIN)")
SQL_TABLE = re.compile(r"\s*([`\w]+)")

# --- table fact keywords: (keyword as written, kind of fact) -------------------
SQL_SAVE = ("INSERT INTO", "REPLACE INTO", "DELETE FROM", "UPDATE")
SQL_READ = ("FROM", "JOIN")

DISK_SAVE_FUNCS = {"fopen", "file_put_contents", "move_uploaded_file", "copy",
                   "rename", "unlink", "mkdir"}
DISK_OPEN_FUNCS = {"file_get_contents", "readfile", "fpassthru", "file"}
WRITE_MODES = ("w", "a", "x", "c")     # fopen modes that write/append; else read

SYSTEM_FUNCS = {"exec", "system", "passthru", "shell_exec", "popen", "proc_open",
                "eval", "assert", "create_function", "unserialize",
                "call_user_func", "call_user_func_array"}
DB_PREFIXES = ("mysql_", "mysqli_", "pg_", "sqlite_")
DB_METHODS = ("query", "prepare", "execute", "exec")

INCLUDE_TYPES = {"T_INCLUDE", "T_INCLUDE_ONCE", "T_REQUIRE", "T_REQUIRE_ONCE"}

HEADER = "header"
LOCATION_MARK = "location"

GATE_WINDOW = 8                   # flag-check followed within 8 lines by a redirect
HELPER_LEVELS = 3                 # danger-db helper propagation, up to 3 levels

SEND_PATTERNS = (
    re.compile(r"(?i)\b(action|href|src|location(?:\.href)?)\s*=\s*([^\s>]+)"),
    re.compile(r"(?i)\burl\s*:\s*([^\s;)]+)"),
)


def norm_rel(path):
    """A code-folder path as a '/' path relative to code/."""
    p = path.strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    if p.startswith(CODE + "/"):
        p = p[len(CODE) + 1:]
    return p


def phys(rel):
    """A path on disk that actually exists for a code-folder-relative path."""
    for cand in (rel, os.path.join(CODE, rel)):
        if Path(cand).is_file():
            return cand
    return os.path.join(CODE, rel)   # best guess; B1 will report an error


def unquote(s):
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        return s[1:-1]
    return s


# --- B1: the PHP tokenizer reader ----------------------------------------------

def run_php(files):
    """Tokenize `files` (physical paths) via B1. Returns {file_path: json_object}.

    B1 is called exactly as B2 calls it: `php -d short_open_tag=1 read-php.php`
    with the file names on standard input, one per line, one JSON line per file.
    A file B1 cannot read comes back with an "error" key.
    """
    payload = ("\n".join(files) + "\n").encode("utf-8")
    proc = subprocess.run([PHP, "-d", "short_open_tag=1", "-d", "memory_limit=-1", B1], input=payload,
                          capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError("B1 returned code %s: %s" % (proc.returncode,
                                                        proc.stderr.decode("utf-8", "replace")))
    result = {}
    for line in proc.stdout.decode("utf-8", "replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        path = obj.get("file")
        if path:
            result[path] = obj
    return result


def tokens_of(obj):
    if "tokens" not in obj:
        return []
    return [[t[0], t[1], int(t[2])] for t in obj["tokens"]]


# --- token helpers -------------------------------------------------------------

def next_sig(tokens, i):
    n = len(tokens)
    j = i + 1
    while j < n and tokens[j][0] in SKIP:
        j += 1
    return j


def prev_sig(tokens, i):
    j = i - 1
    while j >= 0 and tokens[j][0] in SKIP:
        j -= 1
    return j


def is_call(tokens, i):
    """True if token i is an identifier used as a call name (`name(`)."""
    if i + 1 >= len(tokens):
        return False
    j = next_sig(tokens, i)
    return j < len(tokens) and tokens[j][1] == "("


def first_string(tokens, i):
    """The content of the string literal that is the first argument of the call
    opened at index i (which holds `(`), or None."""
    j = next_sig(tokens, i)
    if j < len(tokens) and tokens[j][0] in STRING_TYPES:
        return unquote(tokens[j][1])
    return None


def find_matching(tokens, i, open_ch, close_ch):
    """Index of the token matching the open at index i, or None."""
    depth = 0
    n = len(tokens)
    for k in range(i, n):
        ch = tokens[k][1]
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return k
    return None


def function_ranges(tokens):
    """[{name, start, end}] for each function body, by token index.

    start is the body's opening brace index, end its matching close. Anonymous
    closures get name None and are tracked too so their bodies nest correctly.
    """
    n = len(tokens)
    funcs = []
    # Brace pairing: open-brace index -> close-brace index.
    pairs = {}
    stack = []
    for k in range(n):
        ch = tokens[k][1]
        if ch == "{":
            stack.append(k)
        elif ch == "}":
            if stack:
                pairs[stack.pop()] = k
    for k in range(n):
        if tokens[k][0] != "T_FUNCTION":
            continue
        j = next_sig(tokens, k)
        name = None
        if j < n and tokens[j][0] == "T_STRING":
            name = tokens[j][1]
        # The parameter list is the first '(' after the keyword/name.
        p = next_sig(tokens, k)
        while p < n and tokens[p][1] != "(":
            p = next_sig(tokens, p)
        if p >= n:
            continue
        close = find_matching(tokens, p, "(", ")")
        if close is None:
            continue
        body = next_sig(tokens, close)
        if body >= n or tokens[body][1] != "{":
            continue
        end = pairs.get(body)
        if end is None:
            continue
        funcs.append({"name": name, "start": body, "end": end})
    return funcs


def enclosing(funcs, i):
    """The innermost function name containing token index i (or None at top level)."""
    best = None
    for f in funcs:
        if f["start"] <= i <= f["end"]:
            span = f["end"] - f["start"]
            if best is None or span < best[1]:
                best = (f["name"], span)
    return best[0] if best else None




# --- file-name resolution (same rules as `calls` in B2) ------------------------

def resolve_code(rel, literal, code_files, code_set):
    """Resolve a path a file names against the code tree, or None.

    Rule (from B2 `calls`): try the file's own folder, then the top of code/, then,
    if exactly one code file has that base name, that file. Anything with a variable,
    a scheme (`:`), a query or a fragment in it is not resolved.
    """
    lit = (literal or "").strip()
    if not lit:
        return None
    if any(c in lit for c in ("$", "{", "}", "?", "#", ":")):
        return None
    if "//" in lit:
        return None
    lit = "/".join(p for p in lit.split("/") if p not in ("", "."))
    if not lit:
        return None
    folder = posixpath.dirname(rel)
    cand = posixpath.normpath(posixpath.join(folder, lit)) if folder else posixpath.normpath(lit)
    if cand in code_set:
        return cand
    cand2 = posixpath.normpath(lit)
    if cand2 in code_set:
        return cand2
    base = posixpath.basename(lit)
    matches = [f for f in code_files if posixpath.basename(f) == base]
    if len(matches) == 1:
        return matches[0]
    return None


# --- per-file fact extraction ---------------------------------------------------

def table_facts(tokens):
    """[(line, kind, name, detail)] for table-save / table-read facts."""
    out = []
    for typ, text, line in tokens:
        if typ not in STRING_TYPES:
            continue
        body = unquote(text)
        seen = set()
        for m in SQL_KEYWORD.finditer(body):
            kw = m.group(1).upper()
            if kw in SQL_SAVE:
                kind, key = "table-save", kw
            elif kw in SQL_READ:
                if kw == "FROM" and body[:m.start()].rstrip().endswith("DELETE"):
                    continue    # part of DELETE FROM, already the save keyword
                kind, key = "table-read", kw
            else:
                continue
            tm = SQL_TABLE.match(body, m.end())
            if not tm:
                continue
            table = tm.group(1).strip("`")
            if table in seen:
                continue
            seen.add(table)
            out.append((line, kind, table, key))
    return out


def key_facts(tokens, defined):
    """[(line, kind, name, detail)] for `key` facts.

    - a call of a function defined in own code whose first argument is a string
      literal: name is the literal, detail the function
    - $GLOBALS[KEY] : detail is GLOBALS-set or GLOBALS-use
    - define(KEY)   : detail is define
    """
    out = []
    n = len(tokens)
    for k in range(n):
        typ, text, line = tokens[k]
        if typ == "T_STRING" and is_call(tokens, k):
            name = text
            prev = prev_sig(tokens, k)
            prev_ch = tokens[prev][1] if prev >= 0 else ""
            is_method = prev_ch in ("->", "::")
            if name == "define" and not is_method:
                lit = first_string_arg(tokens, k)
                if lit is not None:
                    out.append((line, "key", lit, "define"))
            elif name in defined:
                lit = first_string_arg(tokens, k)
                if lit is not None:
                    out.append((line, "key", lit, name))
        if typ == "T_VARIABLE" and text == "$GLOBALS":
            b = next_sig(tokens, k)
            if b < n and tokens[b][1] == "[":
                c = b + 1
                while c < n and tokens[c][0] in SKIP:
                    c += 1
                key = "*"
                if c < n and tokens[c][0] in STRING_TYPES:
                    key = unquote(tokens[c][1])
                close = find_matching(tokens, b, "[", "]")
                if close is not None:
                    after = next_sig(tokens, close)
                    detail = "GLOBALS-set" if (after < n and tokens[after][1] in ASSIGN_OPS) \
                        else "GLOBALS-use"
                    out.append((line, "key", key, detail))
        # `define(KEY` is caught above via the T_STRING path when define is a name.
    return out


def first_string_arg(tokens, k):
    """The string literal that is the first argument of the call whose name is at
    index k (k points at the call name; its `(` follows)."""
    j = next_sig(tokens, k)
    if j < len(tokens) and tokens[j][1] == "(":
        return first_string(tokens, j)
    return None


def sends_to_facts(tokens, rel, code_files, code_set):
    """[(line, kind, name, detail)] and unresolved [(line, text)] for sends-to."""
    facts, unresolved, seen = [], [], set()
    for typ, text, line in tokens:
        if typ not in ("T_INLINE_HTML",) and typ not in STRING_TYPES:
            continue
        for pat in SEND_PATTERNS:
            for m in pat.finditer(text):
                if pat.pattern.startswith("(?i)\\b(action"):
                    attr, value = m.group(1).lower(), m.group(2)
                else:
                    attr, value = "url", m.group(1)
                value = value.strip("'\"")
                target = resolve_code(rel, value, code_files, code_set)
                if target is None:
                    if value and (value.lower().endswith(".php") or value.lower().endswith(".inc")):
                        if (line, value) not in seen:
                            seen.add((line, value))
                            unresolved.append((line, value))
                    continue
                key = (line, target, attr)
                if key in seen:
                    continue
                seen.add(key)
                facts.append((line, "sends-to", target, attr))
    return facts, unresolved


def disk_facts(tokens):
    """[(line, kind, name, detail)] for disk-save / disk-open / disk-run."""
    out = []
    n = len(tokens)
    for k in range(n):
        typ, text, line = tokens[k]
        if typ == "T_STRING" and is_call(tokens, k):
            call = text.lower()
            is_method = tokens[prev_sig(tokens, k)][1] in ("->", "::") \
                if prev_sig(tokens, k) >= 0 else False
            if call == "fopen":
                mode = mode_of(tokens, k)
                if mode in WRITE_MODES:
                    out.append((line, "disk-save", first_path(tokens, k)
                                or "*", "fopen"))
                else:
                    out.append((line, "disk-open", first_path(tokens, k) or "*", "fopen"))
            elif call in DISK_SAVE_FUNCS and not is_method:
                out.append((line, "disk-save", first_path(tokens, k) or "*", call))
            elif call in DISK_OPEN_FUNCS and not is_method:
                out.append((line, "disk-open", first_path(tokens, k) or "*", call))
        if typ in INCLUDE_TYPES:
            if not plain_literal_include(tokens, k):
                out.append((line, "disk-run", first_include_literal(tokens, k) or "*",
                            text.lower()))
    return out


def first_include_literal(tokens, k):
    """The first string literal in an include/require argument, or None."""
    a = next_sig(tokens, k)
    for m in range(a, min(len(tokens), a + 20)):
        ch = tokens[m][1]
        if tokens[m][0] in STRING_TYPES:
            return unquote(tokens[m][1])
        if ch in (";", ")"):
            break
    return None


def mode_of(tokens, k):
    """The fopen mode (second argument) as a string, or '' if not a literal."""
    j = next_sig(tokens, k)
    if j >= len(tokens) or tokens[j][1] != "(":
        return ""
    # first arg
    a = next_sig(tokens, j)
    if a >= len(tokens):
        return ""
    # step to the comma after the first arg
    depth = 0
    m = a
    while m < len(tokens):
        ch = tokens[m][1]
        if ch == "(":
            depth += 1
        elif ch == ")":
            if depth == 0:
                break
            depth -= 1
        elif ch == "," and depth == 0:
            break
        m += 1
    if m >= len(tokens) or tokens[m][1] != ",":
        return ""
    c = next_sig(tokens, m)
    if c < len(tokens) and tokens[c][0] in STRING_TYPES:
        return unquote(tokens[c][1])
    return ""


def first_path(tokens, k):
    """The first string literal in a call's arguments, or None."""
    j = next_sig(tokens, k)
    if j >= len(tokens) or tokens[j][1] != "(":
        return None
    # first argument is the path for these calls
    a = next_sig(tokens, j)
    if a < len(tokens) and tokens[a][0] in STRING_TYPES:
        return unquote(tokens[a][1])
    for m in range(a, min(len(tokens), a + 12)):
        if tokens[m][0] in STRING_TYPES:
            return unquote(tokens[m][1])
    return None


def plain_literal_include(tokens, k):
    """True if the include/require argument is a single plain string literal
    (a `calls` fact in B2, not a disk-run)."""
    j = next_sig(tokens, k)
    if j >= len(tokens) or tokens[j][1] != "(":
        # one form:  include 'x.php';  (no parens)
        a = next_sig(tokens, k)
        if a < len(tokens) and tokens[a][0] in STRING_TYPES:
            after = next_sig(tokens, a)
            return after < len(tokens) and tokens[after][1] == ";"
        return False
    a = next_sig(tokens, j)
    if a >= len(tokens) or tokens[a][0] not in STRING_TYPES:
        return False
    after = next_sig(tokens, a)
    return after < len(tokens) and tokens[after][1] in (",", ")")


def danger_facts(tokens, defined, funcs):
    """(direct_facts, direct_calls) for the dangerous-spot facts.

    Returns the list of (line, kind, name, detail) facts for danger-db (direct),
    danger-system and danger-output, and the set of own function names that hold a
    direct danger-db call (for the helper propagation in the caller).
    """
    db_direct = []          # (line, name_of_primitive, enclosing func)
    system, output = [], []
    n = len(tokens)
    for k in range(n):
        typ, text, line = tokens[k]
        if typ == "T_STRING" and is_call(tokens, k):
            call = text
            prev = prev_sig(tokens, k)
            prev_ch = tokens[prev][1] if prev >= 0 else ""
            is_method = prev_ch in ("->", "::")
            low = call.lower()
            if (is_method and low in DB_METHODS) or (not is_method and low.startswith(DB_PREFIXES)):
                db_direct.append((line, call, enclosing(funcs, k)))
            if not is_method and low in SYSTEM_FUNCS:
                system.append((line, "danger-system", call, low))
        if typ == "T_EXIT":
            output.append((line, "danger-output", "*", text.lower()))
        if typ == "T_OPEN_TAG_WITH_ECHO":
            output.append((line, "danger-output", "*", "<?="))
        if typ in ("T_ECHO", "T_PRINT"):
            if echo_not_literal(tokens, k):
                output.append((line, "danger-output", "*", text.lower()))
        if text == "`":
            system.append((line, "danger-system", "`", "backtick"))
    db_direct_set = set()
    for _line, name, func in db_direct:
        if func:
            db_direct_set.add(func)
    facts = [(line, "danger-db", name, "direct") for line, name, _f in db_direct]
    facts += system
    facts += output
    return facts, db_direct_set


def echo_not_literal(tokens, k):
    """True if an echo/print operand is not a plain literal."""
    j = next_sig(tokens, k)
    if j >= len(tokens) or tokens[j][1] == "(":
        # echo (expr) or plain; treat as non-literal unless the operand is a literal
        a = next_sig(tokens, j) if tokens[j][1] == "(" else j
        if a < len(tokens) and tokens[a][0] in LITERAL_TYPES:
            return False
        return True
    if tokens[j][0] in LITERAL_TYPES:
        # only plain literal if nothing else follows before ';'
        after = next_sig(tokens, j)
        return not (after < len(tokens) and tokens[after][1] in (";", ","))
    return True


def helper_caller_lines(tokens, dangerous):
    """[(line, name)] of call sites in this file that call a dangerous own
    function; these become `danger-db` facts with detail `helper`."""
    out = []
    n = len(tokens)
    for k in range(n):
        if tokens[k][0] == "T_STRING" and is_call(tokens, k):
            name = tokens[k][1]
            if name in dangerous:
                out.append((tokens[k][2], name))
    return out


def gate_facts(tokens, flag_checks, rel):
    """[(line, kind, name, detail)] for `gate` facts in this file.

    A gate is an own file with a flag-check followed within 8 lines by a redirect
    (`header(` with `Location`), `exit` or `die`. name lists the flags checked.
    """
    redirects = []            # (line, detail)
    n = len(tokens)
    for k in range(n):
        typ, text, line = tokens[k]
        if typ == "T_STRING" and text == HEADER and is_call(tokens, k):
            lit = first_string_arg(tokens, k)
            if lit and LOCATION_MARK in lit.lower():
                redirects.append((line, "header Location"))
        elif typ == "T_EXIT":
            redirects.append((line, text.lower()))
    out = []
    for rline, detail in redirects:
        flags = [flag for (fline, flag) in flag_checks if fline < rline <= fline + GATE_WINDOW]
        if flags:
            out.append((rline, "gate", ",".join(sorted(set(flags))), detail))
    return out




# --- loads ---------------------------------------------------------------------

def load_files():
    """Set of own file rel-paths and the full set of code rel-paths."""
    own, all_files = set(), []
    with open(FILES_CSV, newline="") as f:
        for r in csv.DictReader(f):
            rel = norm_rel(r["file"])
            all_files.append(rel)
            if r.get("label") == "own":
                own.add(rel)
    return own, all_files


def load_facts():
    """(defined, flag_checks, calls) from facts.csv.

    defined    : set of names own code defines (functions, classes, methods)
    flag_checks: {file_rel: [(line, flag)]}
    calls      : {file_rel: [(line, resolved_rel)]}
    """
    defined = set()
    flag_checks = {}
    calls = {}
    with open(FACTS_CSV, newline="") as f:
        for r in csv.DictReader(f):
            rel = norm_rel(r["file"])
            kind = r.get("kind", "")
            try:
                line = int(r.get("line", ""))
            except (TypeError, ValueError):
                line = 0
            name = r.get("name", "")
            if kind == "defines" and name:
                defined.add(name)
            elif kind == "flag-check" and name:
                flag_checks.setdefault(rel, []).append((line, name))
            elif kind == "calls" and name:
                calls.setdefault(rel, []).append((line, norm_rel(name)))
    return defined, flag_checks, calls


# --- main ----------------------------------------------------------------------

def main():
    if not Path(FILES_CSV).is_file():
        print("group-b3: no %s (run group-a.py first)" % FILES_CSV)
        return 1
    if not Path(FACTS_CSV).is_file():
        print("group-b3: no %s (run group-b.py first)" % FACTS_CSV)
        return 1
    if not Path(B1).is_file():
        print("group-b3: no %s (read-php.php must be in the trial folder)" % B1)
        return 1

    own_files, all_code_files = load_files()
    code_set = set(all_code_files)
    defined, flag_checks, calls = load_facts()

    own = sorted(own_files)
    if not own:
        print("group-b3: no own files in %s" % FILES_CSV)
        return 1

    # Tokenize all own files through B1.
    tokens = {}
    for start in range(0, len(own), BATCH):
        batch = own[start:start + BATCH]
        phys_batch = [phys(f) for f in batch]
        result = run_php(phys_batch)
        for f in batch:
            obj = result.get(phys(f))
            if obj is None:
                obj = result.get(f)
            if obj is None:
                for p, o in result.items():
                    if norm_rel(p) == f:
                        obj = o
                        break
            if obj is None or "tokens" not in obj:
                continue
            tokens[f] = tokens_of(obj)
    if not tokens:
        print("group-b3: B1 returned no tokens for any own file")
        return 1

    facts = []          # (file, line, kind, name, detail)
    unresolved = []     # (file, line, kind, text)

    # Pass 1: per-file facts that need only the file's own tokens.
    call_graph = {}                 # caller func -> set(callee func)  (per file merged)
    direct_danger_funcs = set()
    own_func_bodies = {}            # func name -> list of (file, line) call sites

    for rel in own:
        if rel not in tokens:
            continue
        tk = tokens[rel]
        funcs = function_ranges(tk)

        for line, kind, name, detail in table_facts(tk):
            facts.append((rel, line, kind, name, detail))
        for line, kind, name, detail in key_facts(tk, defined):
            facts.append((rel, line, kind, name, detail))
        s_facts, s_unres = sends_to_facts(tk, rel, all_code_files, code_set)
        for line, kind, name, detail in s_facts:
            facts.append((rel, line, kind, name, detail))
        for line, text in s_unres:
            unresolved.append((rel, line, "sends-to", text))
        for line, kind, name, detail in disk_facts(tk):
            facts.append((rel, line, kind, name, detail))
        d_facts, direct_set = danger_facts(tk, defined, funcs)
        for line, kind, name, detail in d_facts:
            facts.append((rel, line, kind, name, detail))
        direct_danger_funcs |= direct_set

        # call graph among own functions in this file
        for f in funcs:
            if f["name"] in defined:
                call_graph.setdefault(f["name"], set())
        for k in range(len(tk)):
            if tk[k][0] == "T_STRING" and is_call(tk, k):
                callee = tk[k][1]
                if callee in defined:
                    caller = enclosing(funcs, k)
                    if caller in defined:
                        call_graph.setdefault(caller, set()).add(callee)

    # Propagate danger-db up to HELPER_LEVELS, record helper call sites.
    dangerous = set(direct_danger_funcs)
    for _ in range(HELPER_LEVELS):
        new = {c for c, callees in call_graph.items()
               if (callees & dangerous) and c not in dangerous}
        if not new:
            break
        dangerous |= new

    for rel in own:
        if rel not in tokens:
            continue
        tk = tokens[rel]
        funcs = function_ranges(tk)
        for line, name in helper_caller_lines(tk, dangerous):
            facts.append((rel, line, "danger-db", name, "helper"))

    # Gate facts.
    gates = {}      # gate rel -> list of (line, flags)
    for rel in own:
        if rel not in tokens:
            continue
        flag_list = flag_checks.get(rel, [])
        g_facts = gate_facts(tokens[rel], flag_list, rel)
        if g_facts:
            gates[rel] = []
        for line, kind, name, detail in g_facts:
            facts.append((rel, line, kind, name, detail))
            gates[rel].append((line, name))

    # Write outputs.
    fact_rows = sorted(set(facts))
    (Path(GROUPS)).mkdir(exist_ok=True)
    with open(OUT_FACTS, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "line", "kind", "name", "detail"])
        w.writerows(fact_rows)
    unres_rows = sorted(set(unresolved))
    with open(OUT_UNRESOLVED, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "line", "kind", "text"])
        w.writerows(unres_rows)

    kinds = {}
    for f, line, kind, name, detail in fact_rows:
        kinds[kind] = kinds.get(kind, 0) + 1
    print("group-b3: wrote %s (%d facts) and %s (%d unresolved)"
          % (OUT_FACTS, len(fact_rows), OUT_UNRESOLVED, len(unres_rows)))
    for kind in sorted(kinds):
        print("  %-14s %d" % (kind, kinds[kind]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
