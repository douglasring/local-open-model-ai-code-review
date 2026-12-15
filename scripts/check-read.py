#!/usr/bin/env python3
"""Read the third model's answers: the verdict, and whether the code it copied is real.

    python3 check-read.py NAME [NAME...]        e.g.  python3 check-read.py mimo-a mimo-b
    python3 check-read.py --selftest

Run from the trial folder. Reads ../review-grading/check-NAME/replies and jobs.csv and
groups/checks.csv (CHECK_LIST overrides). Writes ../review-grading/verdicts.csv (VERDICTS
overrides the file name) and prints the counts. Reads only; judges nothing.

For each answer: VERDICT must be YES, NO or CANNOT TELL (anything else: "unreadable").
A last line that is only one of those three, without the word VERDICT in front, is read
as the verdict (seen in the first hundred answers on Nov 30); nothing else is guessed.
The lines under CODE must be found, word for word (spaces squeezed, a leading line
number dropped), in the file the report names, and near the report's line (within 5).
The same test, without the line, for OTHER CODE unless it is NONE. An answer whose CODE
is not really in the file is counted apart: its verdict rests on code it made up.
"""
import csv
import os
import re
import sys

GRADING = os.path.join("..", "review-grading")
CODE = os.environ.get("RUN_CODE", "code")
NUM = re.compile(r"^\s*\d+(\s*[\t:|]\s*|\s+)")
KEYS = ("CODE", "DOES", "OTHER CODE", "REASON", "VERDICT")


def squeeze(s):
    return " ".join(s.split())


def parse(text):
    """Returns dict key -> (rest of the header line, [lines under it])."""
    out, cur = {}, None
    for line in text.replace("\r\n", "\n").split("\n"):
        s = line.strip().strip("`*")
        hit = next((k for k in sorted(KEYS, key=len, reverse=True)
                    if s.upper().startswith(k + " |") or s.upper().startswith(k + "|")), None)
        if hit:
            cur = hit
            if hit not in out:
                out[hit] = (s.split("|", 1)[1].strip(), [])
            else:
                cur = None
        elif cur and not line.strip().startswith("```"):
            out[cur][1].append(line)
    return out


def verdict_of(p, text=""):
    v = squeeze(p.get("VERDICT", ("", []))[0]).upper().strip(" .*")
    if v in ("YES", "NO", "CANNOT TELL"):
        return v
    if "VERDICT" not in p:      # no VERDICT line at all: a bare last line that is exactly a verdict
        last = [l for l in text.replace("\r\n", "\n").split("\n") if l.strip()]
        bare = squeeze(last[-1]).upper().strip(" .*`") if last else ""
        if bare in ("YES", "NO", "CANNOT TELL"):
            return bare
    return "unreadable"


def found(lines, file_rows, near=None):
    """all / some / none of the copied lines are in the file; and whether one is near the line."""
    wanted = [l for l in lines if len(squeeze(l).replace(" ", "")) >= 8]
    if not wanted:
        return "no code", False
    hits, close = 0, False
    for raw in wanted:
        forms = {squeeze(raw), squeeze(NUM.sub("", raw))}
        where = [i for i, row in enumerate(file_rows, 1) if any(f and f in row for f in forms)]
        if where:
            hits += 1
            if near is not None and any(abs(i - near) <= 5 for i in where):
                close = True
    return ("all" if hits == len(wanted) else "some" if hits else "none"), close


def rows_of(path, cache={}):
    if path not in cache:
        try:
            with open(os.path.join(CODE, path), encoding="utf-8", errors="replace") as f:
                t = f.read().replace("\r\n", "\n").replace("\r", "\n").split("\n")
            cache[path] = [squeeze(r) for r in t]
        except OSError:
            cache[path] = []
    return cache[path]


def selftest():
    a = "CODE | a.php | 3\n$x = $_GET['a'];\nDOES | Reads a value.\nOTHER CODE | NONE\nREASON | It is used as is.\nVERDICT | YES"
    p = parse(a)
    assert verdict_of(p) == "YES" and p["OTHER CODE"][0] == "NONE"
    rows = ["<?php", "// top", "$x = $_GET['a'];", "echo $x;"]
    assert found(p["CODE"][1], rows, 3) == ("all", True)
    assert found(["3\t$x = $_GET['a'];"], rows, 3) == ("all", True)
    assert found(["$y = something_else();"], rows, 3) == ("none", False)
    assert found(p["CODE"][1], rows, 40) == ("all", False)
    assert verdict_of(parse("VERDICT | one of: YES, NO, CANNOT TELL")) == "unreadable"
    assert verdict_of(parse("**VERDICT | Cannot tell**")) == "CANNOT TELL"
    t = "CODE | a | 1\nx\nREASON | It depends.\n\nCANNOT TELL"
    assert verdict_of(parse(t), t) == "CANNOT TELL"
    t = "REASON | I think yes, probably.\nIt is fine."
    assert verdict_of(parse(t), t) == "unreadable"
    t = "VERDICT | maybe\nYES"
    assert verdict_of(parse(t), t) == "unreadable"
    print("selftest: ok (form read, copied code checked against the file and the line, bad verdicts caught)")


def main():
    names = sys.argv[1:]
    if names == ["--selftest"]:
        return selftest()
    if not names:
        print("usage: python3 check-read.py NAME [NAME...]   |   --selftest")
        return 2
    with open(os.environ.get("CHECK_LIST", os.path.join("groups", "checks.csv")), newline="", encoding="utf-8") as f:
        checks = {r["check"]: r for r in csv.DictReader(f)}
    out_path = os.path.join(GRADING, os.environ.get("VERDICTS", "verdicts.csv"))
    out_rows, secs = [], []
    for name in names:
        work = os.path.join(GRADING, "check-" + name)
        jobs = {}
        jp = os.path.join(work, "jobs.csv")
        if os.path.exists(jp):
            with open(jp, newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    jobs[r["check"]] = r
        for fn in sorted(os.listdir(os.path.join(work, "replies"))):
            cid = fn[:-4]
            c = checks.get(cid)
            if not c:
                continue
            with open(os.path.join(work, "replies", fn), encoding="utf-8", errors="replace") as f:
                text = f.read()
            p = parse(text)
            rows = rows_of(c["file"])
            line = int(c["line"]) if str(c["line"]).isdigit() else None
            code, near = found(p.get("CODE", ("", []))[1], rows, line)
            oc = p.get("OTHER CODE", ("", []))
            other = "NONE" if squeeze(oc[0]).upper().startswith("NONE") else found(oc[1], rows)[0]
            out_rows.append([cid, name, c["kind"], c["problem"], c["file"], c["line"], c["readings"], verdict_of(p, text),
                             code, "yes" if near else "no", other, squeeze(p.get("REASON", ("", []))[0])[:400]])
            try:
                secs.append(float(jobs.get(cid, {}).get("seconds") or 0))
            except ValueError:
                pass
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["check", "run", "kind", "problem", "file", "line", "readings", "verdict", "code_found",
                    "code_near_line", "other_code", "reason"])
        w.writerows(out_rows)
    n = len(out_rows)
    pct = lambda a, b: "%d%%" % round(100.0 * a / b) if b else "-"
    cnt = lambda f: sum(1 for r in out_rows if f(r))
    print("Answers read: %d" % n)
    for v in ("YES", "NO", "CANNOT TELL", "unreadable"):
        k = cnt(lambda r: r[7] == v)
        print("  %-12s %7d  %s" % (v, k, pct(k, n)))
    real = cnt(lambda r: r[8] in ("all", "some"))
    print("  copied code really in the file: %s;  and near the report's line: %s;  made up: %s" % (
        pct(real, n), pct(cnt(lambda r: r[9] == "yes"), n), pct(cnt(lambda r: r[8] == "none"), n)))
    print("  OTHER CODE: none given %s;  given and real %s;  given and made up %s" % (
        pct(cnt(lambda r: r[10] == "NONE"), n), pct(cnt(lambda r: r[10] in ("all", "some")), n),
        pct(cnt(lambda r: r[10] == "none"), n)))
    print("  YES rate by how many readings reported the problem (only answers whose copied code is real):")
    for k in sorted({r[6] for r in out_rows}, key=lambda x: -int(x) if str(x).isdigit() else 0):
        g = [r for r in out_rows if r[6] == k and r[8] in ("all", "some") and r[2] == "main"]
        if g:
            print("    %s readings: %5d answers, YES %s, NO %s, CANNOT TELL %s" % (
                k, len(g), pct(sum(1 for r in g if r[7] == "YES"), len(g)),
                pct(sum(1 for r in g if r[7] == "NO"), len(g)), pct(sum(1 for r in g if r[7] == "CANNOT TELL"), len(g))))
    g = [r for r in out_rows if r[2] == "new" and r[8] in ("all", "some")]
    if g:
        print("    new from follow-ups: %d answers, YES %s" % (len(g), pct(sum(1 for r in g if r[7] == "YES"), len(g))))
    if secs:
        s = sorted(secs)
        print("  seconds per answer: middle %.0f, slowest tenth from %.0f" % (s[len(s) // 2], s[int(len(s) * 0.9)]))
    print("wrote %s" % out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
