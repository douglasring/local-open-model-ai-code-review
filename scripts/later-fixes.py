#!/usr/bin/env python3
"""Did the developers later rewrite the lines the third model called real?

    python3 later-fixes.py BASE LATER [LATER...]      e.g.  python3 later-fixes.py v1 v2 v3
    python3 later-fixes.py --selftest

Run from the trial folder, after check-read.py. BASE is the tag of the version under
review; each LATER is a later tag in the same git history (the code folder, RUN_CODE,
default "code"). Uses only `git diff` between tags: nothing is checked out, run,
installed or fetched, and no model is involved. Reads groups/checks.csv,
../review-grading/verdicts.csv and, if there, known-verdicts.csv. Reads only.

For each LATER version and each check (a file and a line in BASE):
  line changed    : that line was changed or removed by LATER
  near a change   : a changed, removed or added line lies within 3 lines of it
                    (a fix is often a line added just before the faulty one)
  expected        : the share of the file's lines that are near a change. This is what
                    "near a change" would be if the line had been picked at random in
                    the same file, so busy files do not flatter the result.
Checks in files that LATER removed altogether are counted apart.

How to read it: if the YES group is near a change clearly more often than its own
expected rate, and more than the NO group is, the third model's YES points at code the
developers went on to rewrite. If YES and NO look alike, it does not. A changed line is
not proof of a flaw (code is rewritten for many reasons); this is a signal in bulk.
"""
import csv
import os
import re
import subprocess
import sys

GRADING = os.path.join("..", "review-grading")
CODE = os.environ.get("RUN_CODE", "code")
NEAR = 3
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def parse_diff(text):
    """{old path: {"removed": bool, "spans": [(first old line, last old line)]}}.

    A span is the old lines a hunk changed or removed; for lines only added, the two old
    lines the addition sits between.
    """
    out, cur, old, gone = {}, None, None, False
    for line in text.split("\n"):
        if line.startswith("diff --git "):
            cur, old, gone = None, None, False
        elif line.startswith("deleted file mode"):
            gone = True
        elif line.startswith("rename from "):
            old = line[len("rename from "):]
        elif line.startswith("--- "):
            p = line[4:].strip()
            if p != "/dev/null":
                old = p[2:] if p.startswith("a/") else p
        elif line.startswith("+++ "):
            if old is not None:
                cur = out.setdefault(old, {"removed": gone, "spans": []})
        elif line.startswith("@@") and cur is not None:
            m = HUNK.match(line)
            if m:
                a, b = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
                cur["spans"].append((a, a + b - 1) if b else (a, a + 1))
    return out


def changed(spans, n):
    return any(lo <= n <= hi for lo, hi in spans)


def near(spans, n):
    return any(lo - NEAR <= n <= hi + NEAR for lo, hi in spans)


def share_near(spans, total):
    if not total:
        return 0.0
    hit = set()
    for lo, hi in spans:
        hit.update(range(max(1, lo - NEAR), min(total, hi + NEAR) + 1))
    return len(hit) / total


def selftest():
    d = ("diff --git a/x.php b/x.php\n--- a/x.php\n+++ b/x.php\n@@ -10,2 +10,3 @@ f\n-a\n-b\n+c\n@@ -40,0 +42,2 @@\n+n\n"
         "diff --git a/gone.php b/gone.php\ndeleted file mode 100644\n--- a/gone.php\n+++ /dev/null\n@@ -1,5 +0,0 @@\n"
         "diff --git a/old.php b/new.php\nrename from old.php\nrename to new.php\n--- a/old.php\n+++ b/new.php\n@@ -3 +3 @@\n"
         "diff --git a/add.php b/add.php\nnew file mode 100644\n--- /dev/null\n+++ b/add.php\n@@ -0,0 +1,2 @@\n")
    p = parse_diff(d)
    assert p["x.php"]["spans"] == [(10, 11), (40, 41)] and not p["x.php"]["removed"], p["x.php"]
    assert p["gone.php"]["removed"] and p["old.php"]["spans"] == [(3, 3)] and "add.php" not in p
    s = p["x.php"]["spans"]
    assert changed(s, 10) and not changed(s, 12) and near(s, 14) and not near(s, 15) and near(s, 38) and not near(s, 36)
    assert abs(share_near([(10, 11)], 100) - 0.08) < 1e-9
    print("selftest: ok (hunks, added-only lines, removed and renamed files, the random-line rate)")


def main():
    args = sys.argv[1:]
    if args == ["--selftest"]:
        return selftest()
    if len(args) < 2:
        print("usage: python3 later-fixes.py BASE LATER [LATER...]   |   --selftest")
        return 2
    base, laters = args[0], args[1:]
    with open(os.path.join(GRADING, os.environ.get("VERDICTS", "verdicts.csv")), newline="", encoding="utf-8") as f:
        verdict = {r["check"]: r["verdict"] for r in csv.DictReader(f)}
    known = set()
    kp = os.path.join(GRADING, "known-verdicts.csv")
    if os.path.exists(kp):
        with open(kp, newline="", encoding="utf-8") as f:
            known = {r["check"] for r in csv.DictReader(f) if r["level"] == "SAME PLACE"}
    checks = []
    with open(os.environ.get("CHECK_LIST", os.path.join("groups", "checks.csv")), newline="", encoding="utf-8") as f:
        for c in csv.DictReader(f):
            if c["check"] in verdict and str(c["line"]).isdigit():
                checks.append((c["check"], c["file"], int(c["line"]), verdict[c["check"]]))
    lines_in = {}
    for _c, path, _n, _v in checks:
        if path not in lines_in:
            try:
                with open(os.path.join(CODE, path), "rb") as f:
                    data = f.read()
                lines_in[path] = data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)
            except OSError:
                lines_in[path] = 0
    pct = lambda a, b: "%3d%%" % round(100.0 * a / b) if b else "   -"
    for later in laters:
        got = subprocess.run(["git", "-C", CODE, "diff", "-U0", "-M", "--no-color", "--no-ext-diff", base, later],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if got.returncode != 0:
            print("later-fixes: git could not compare %s with %s: %s" % (base, later,
                  got.stderr.decode("utf-8", "replace").strip()[:200]))
            return 2
        diff = parse_diff(got.stdout.decode("utf-8", "replace"))
        print("%s -> %s   (files changed in all: %d; removed: %d)" % (
            base, later, len(diff), sum(1 for v in diff.values() if v["removed"])))
        print("  %-26s %7s  %12s  %13s  %9s  %12s" % ("", "checks", "line changed", "near a change", "expected", "file removed"))
        groups = [("YES", lambda c, v: v == "YES"), ("NO", lambda c, v: v == "NO"),
                  ("CANNOT TELL", lambda c, v: v == "CANNOT TELL"), ("all checks", lambda c, v: True),
                  ("known real (same place)", lambda c, v: c in known)]
        for label, want in groups:
            n = ch = nr = rem = 0
            exp = 0.0
            for cid, path, line, v in checks:
                if not want(cid, v):
                    continue
                d = diff.get(path)
                if d and d["removed"]:
                    rem += 1
                    continue
                n += 1
                spans = d["spans"] if d else []
                ch += changed(spans, line)
                nr += near(spans, line)
                exp += share_near(spans, lines_in.get(path, 0))
            print("  %-26s %7d  %12s  %13s  %9s  %12d" % (label, n, pct(ch, n), pct(nr, n), pct(exp, n), rem))
    return 0


if __name__ == "__main__":
    sys.exit(main())
