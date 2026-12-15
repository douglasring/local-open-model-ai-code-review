#!/usr/bin/env python3
"""How many of the human audit's items did each model report? A mechanical count.

    python3 audit-compare.py [PASS] NAME [NAME...]        (PASS defaults to 1; "all" = every pass together)

FROZEN on Nov 25, 2026 at 2:00 PM. The rule, the word lists and the tests below are
not to be changed again, whatever a later look shows.

Run from the trial folder, after bucket-index.py. Reads known.csv (the audit's
items: section, kind, files, detail) and ../review-grading/index.sqlite. Reads only.

THE RULE, fixed on Nov 25 before any comparison was looked at:
  One check = one audit item in one of its files.
  A model FOUND a check if, in that pass, it reported a finding
    - in that same file,
    - whose quoted code is really in the file (quote check all or some),
    - and whose text speaks of that kind of problem (the word lists below).
The word lists are chosen by the kind's name only. A kind no list fits is shown
as "no rule" and counted as not found; nothing is matched by hand.
For scale it also prints how many checks have ANY finding at all in the file.

STRICTER TESTS, added Nov 25, from known-precise.csv (the lines,
inputs and code the public 2018 report itself gives for each item):
  SAME INPUT: found as above, and the finding names an input the report names
              (for the portal sign-in item: the files and flag the report gives as
              the root cause).
  SAME PLACE: found as above, and the finding's line numbers come within 5 lines of
              the report's, or the finding quotes a line of code the report quotes.
A check can only pass a stricter test if the report gives something to test
against; for the others the report names a file and nothing more, and they are
counted apart. It also writes ../review-grading/audit-evidence.md: every check,
what the report says, and each model's best-matching finding word for word, so
that a person can see for themselves.

Round 1 by the same rule: a name written r1:NAME (r1:ds, r1:glm) is read from
NAME/joined.csv, the first one-file-at-a-time reading (columns file, line,
type_as_written, type, severity, confidence, code, why). Its "code" column is put
through the same quote check as round 2 (bucket-index.py's), and the text looked
at is the type as written, the type, the code and the why. PASS does not apply.
"""
import csv
import os
import re
import sqlite3
import sys

# (words that pick the rule from the audit's "kind" text, test on the finding's text)
RULES = [
    (("sql",), lambda t: ("sql" in t and "inject" in t) or bool(re.search(r"\bsqli\b", t))),
    (("csrf", "request forgery"), lambda t: "csrf" in t or "request forgery" in t),
    (("xss", "cross-site scripting", "cross site scripting"),
     lambda t: "xss" in t or "cross-site scripting" in t or "cross site scripting" in t
     or "script injection" in t or "html injection" in t),
    (("sign-in", "sign in", "login", "authentication", "without logging", "bypass"),
     lambda t: any(w in t for w in ("authenticat", "auth bypass", "not logged in", "without logging",
                                    "without a login", "login check", "session check",
                                    "access control", "authoriz", "unauthoriz"))),
    (("upload",), lambda t: "upload" in t),
    (("command", "code execution", "rce"),
     lambda t: any(w in t for w in ("command injection", "code execution", "remote code",
                                    "shell_exec", "arbitrary command", "os command", "exec("))
     or bool(re.search(r"\brce\b", t))),
    (("file read", "file disclosure", "arbitrary file", "traversal", "file inclusion",
      "file write", "file delet", "file action"),
     lambda t: any(w in t for w in ("traversal", "arbitrary file", "file inclusion", "local file",
                                    "file read", "file write", "file delet", "unlink"))),
    (("disclosure", "information", "leak"),
     lambda t: any(w in t for w in ("disclos", "leak", "exposes", "exposed", "phpinfo"))),
]


def rule_for(kind):
    k = kind.lower()
    for triggers, test in RULES:
        if any(w in k for w in triggers):
            return test
    return None


def sq(t):
    return " ".join(t.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"')
                    .replace("\u201d", '"').split()).lower()


def names_input(text, name):
    n = re.escape(name.lower())
    if len(name) >= 6 or "_" in name or "." in name:
        return bool(re.search(r"(?<![a-z0-9_])%s(?![a-z0-9_])" % n, text)) or ("input_" + name.lower()) in text
    return bool(re.search(r"""(['"`]%s['"`]|\$%s(?![a-z0-9_])|input_%s(?![a-z0-9_]))""" % (n, n, n), text))


def ranges(text):
    out = []
    for part in text.split(";"):
        nums = [int(x) for x in re.findall(r"\d+", part)]
        if nums:
            out.append((min(nums), max(nums)))
    return out


def load_precise():
    rows = []
    if os.path.exists("known-precise.csv"):
        with open("known-precise.csv", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                rows.append({"section": r["section"], "file": r["file"],
                             "lines": ranges(r["lines"]),
                             "inputs": [x.strip() for x in r["inputs"].split(";") if x.strip()],
                             "code": [sq(c) for c in r["code"].split("///") if len(sq(c)) >= 12]})
    return rows


def precise_for(precise, section, path):
    for r in precise:
        if r["section"] == section and (r["file"] == "*" or path == r["file"]
                                        or path.endswith("/" + r["file"])):
            return r
    return None


def round1_findings(name):
    """file -> [(text, lo, hi, label)] for round 1's first reading, quote-checked the same way."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("bucket_index", "bucket-index.py")
    bi = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bi)
    out = {}
    with open(os.path.join(name, "joined.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            path = r["file"].strip().strip("`")
            while path.startswith("./"):
                path = path[2:]
            if path.startswith("code/"):
                path = path[5:]
            code = (r.get("code") or "")
            quote, _ = bi.check_quote(path, ["```"] + code.split("\n") + ["```"], None, None)
            if quote not in ("all", "some"):
                continue
            nums = [int(x) for x in re.findall(r"\d+", r.get("line") or "")]
            text = " ".join([r.get("type_as_written") or "", r.get("type") or "", code, r.get("why") or ""])
            out.setdefault(path, []).append((text, min(nums) if nums else None,
                                             max(nums) if nums else None, "line %s" % (r.get("line") or "?")))
    return out


def main():
    args = sys.argv[1:]
    pas = 1
    if args and args[0].isdigit():
        pas, args = int(args[0]), args[1:]
    elif args and args[0] == "all":       # every pass taken together: found in any of them
        pas, args = None, args[1:]
    if not args:
        print("usage: python3 audit-compare.py [PASS] NAME [NAME...]   (r1:NAME for round 1)")
        return 2
    db = sqlite3.connect(os.path.join("..", "review-grading", "index.sqlite"))
    precise = load_precise()
    checks = []
    in_buckets = [r[0] for r in db.execute("select distinct file from job_files")]
    with open("known.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for path in [p.strip() for p in r["files"].split(";") if p.strip()]:
                # The list gives a few files by name only; such a name stands for the one
                # file in the program whose path ends with it (Nov 25).
                if path not in in_buckets:
                    ends = [x for x in in_buckets if x.endswith("/" + path)]
                    if len(ends) == 1:
                        path = ends[0]
                checks.append((r["section"], r["kind"], path, r.get("detail", "")))
    finds = {}
    for name in args:
        if name.startswith("r1:"):
            for file, items in round1_findings(name[3:]).items():
                finds[(name, file)] = items
            continue
        for file, body, area, lo, hi, job, line_raw in db.execute(
                "select file, body, area, line_start, line_end, job, line_raw from findings "
                "where run=? and (pass=? or ? is null) and file<>'' and quote in ('all','some')",
                (name, pas, pas)):
            finds.setdefault((name, file), []).append(
                (area + " " + (body or ""), lo, hi, "%s, line %s" % (job, line_raw)))
    A = {n: set() for n in args}; B = {n: set() for n in args}; C = {n: set() for n in args}
    anyf = {n: set() for n in args}
    canB, canC, norule, best = set(), set(), set(), {}
    for i, (sec, kind, path, detail) in enumerate(checks):
        test = rule_for(kind)
        if test is None:
            norule.add(kind)
        pr = precise_for(precise, sec, path)
        if pr and pr["inputs"]:
            canB.add(i)
        if pr and (pr["lines"] or pr["code"]):
            canC.add(i)
        for n in args:
            items = finds.get((n, path), [])
            if items:
                anyf[n].add(i)
            top = None
            for text, lo, hi, label in items:
                low = text.lower()
                if not (test and test(low)):
                    continue
                s = sq(text)
                b = bool(pr and any(names_input(low, x) for x in pr["inputs"]))
                c = bool(pr and ((lo is not None and any(lo - 5 <= b2 and hi + 5 >= a2 for a2, b2 in pr["lines"]))
                                 or any(code in s for code in pr["code"])))
                rank = (c, b)
                if top is None or rank > top[0]:
                    top = (rank, label, text)
                A[n].add(i)
                if b:
                    B[n].add(i)
                if c:
                    C[n].add(i)
            best[(i, n)] = top
    N = len(checks)

    def line(label, sets, among=None):
        base = set(range(N)) if among is None else among
        bits = []
        for n in args:
            bits.append("%s %d" % (n, len(sets[n] & base)))
        groups = []
        for glabel, group in (("round 1 either", [n for n in args if n.startswith("r1:")]),
                              ("round 2 either", [n for n in args if not n.startswith("r1:")])):
            if len(group) > 1:
                groups.append("%s %d" % (glabel, len(set().union(*(sets[n] for n in group)) & base)))
        print("  %-34s of %2d:  %s   | %s" % (label, len(base), "  ".join(bits), "  ".join(groups)))

    print("Audit items: %d.  Checks (item x file): %d.  %s." % (
        len({c[0] for c in checks}), N, "Pass %d" % pas if pas else "All passes so far, taken together"))
    print("  findings with a real quote, in all:  " + "  ".join(
        "%s %d" % (n, sum(len(v) for (r, _f), v in finds.items() if r == n)) for n in args))
    line("any finding at all in the file", anyf)
    line("FOUND: file + kind of problem", A)
    line("SAME INPUT (where the report names one)", B, canB)
    line("SAME PLACE (where the report gives one)", C, canC)
    rest = set(range(N)) - canB - canC
    line("found, report gives nothing stricter", A, rest)
    print("By kind, FOUND / SAME PLACE (- where the report gives no place):")
    kinds = []
    for c in checks:
        if c[1] not in kinds:
            kinds.append(c[1])
    for k in kinds:
        idx = set(i for i, c in enumerate(checks) if c[1] == k)
        cells = []
        for n in args:
            cells.append("%s %d/%s" % (n, len(A[n] & idx), len(C[n] & idx) if idx & canC else "-"))
        print("  %3d  %-44s %s%s" % (len(idx), k[:44], "  ".join(cells), "   (no rule)" if k in norule else ""))
    absent = sorted({c[2] for c in checks} - {r[0] for r in db.execute("select distinct file from job_files")})
    if absent:
        print("Files in the audit list that are in no bucket: %d" % len(absent))
    out = os.path.join("..", "review-grading", "audit-evidence.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("# Evidence: each audit check and each model's best-matching finding\n\n"
                "Made by audit-compare.py. %s. Nothing here was judged by a person.\n\n"
                % ("Pass %d" % pas if pas else "All passes so far"))
        for i, (sec, kind, path, detail) in enumerate(checks):
            pr = precise_for(precise, sec, path)
            f.write("## %d. %s: %s\n\n- File: `%s`\n- The list says: %s\n" % (i + 1, sec, kind, path, detail))
            if pr:
                f.write("- The report gives: lines %s; inputs %s\n" % (
                    ", ".join("%d-%d" % x for x in pr["lines"]) or "none", ", ".join(pr["inputs"]) or "none"))
            if path in absent:
                f.write("- This file is in no bucket.\n")
            f.write("\n")
            for n in args:
                top = best.get((i, n))
                if not top:
                    f.write("**%s:** not found%s\n\n" % (n, "" if i in anyf[n] else " (no finding at all in this file)"))
                    continue
                (c, b), label, text = top
                tier = "SAME PLACE" if c else ("SAME INPUT" if b else "found (file + kind)")
                f.write("**%s:** %s. %s\n\n```\n%s\n```\n\n" % (n, tier, label, text.strip()[:1500]))
    print("wrote %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
