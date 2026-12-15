#!/usr/bin/env python3
"""Make the list of checks for the third model: one check per distinct problem.

    python3 check-make.py MIN_READINGS [MAX_READINGS] [--new-both]
                                         e.g.  python3 check-make.py 3 --new-both
    A second list (say the problems with 1 or 2 readings) is made with its own file and its
    own check numbers:  CHECK_LIST=groups/checks-low.csv CHECK_PREFIX=L python3 check-make.py 1 2
    python3 check-make.py --selftest

Run from the trial folder after bucket-index.py (with the follow-up runs in it, if
--new-both is used) and bucket-merge.py. Reads ../review-grading/merged.sqlite and
index.sqlite. Writes groups/checks.csv and refuses to overwrite one. Sends nothing.

Which problems: every problem reported by at least MIN_READINGS of the readings; with
--new-both, also the new problems from the follow-up runs that more than one follow-up
run reported.

One problem was often reported many times, in different words. The third model is
shown ONE of those reports. Which one is fixed by a shuffle, not by any judgment and
not by which model wrote it: the report whose label (file, line, run, pass, bucket,
number) has the smallest SHA-256. A report with no words of its own is passed over.

What is shown of a report: its file, its line, and its words. Not shown: which model
wrote it, how many readings reported the problem, its area, severity or confidence,
and the code the reviewer quoted (the third model must copy the code from the file
itself). The reviewer's quoted code is the first ``` block, or else the first line.

checks.csv: check, kind (main or new), problem, file, line, readings, run, pass,
bucket, n, report. Ordered by file then line, so checks of one file are sent together.
"""
import csv
import hashlib
import os
import sqlite3
import sys

GRADING = os.path.join("..", "review-grading")
OUT = os.environ.get("CHECK_LIST", os.path.join("groups", "checks.csv"))
PREFIX = os.environ.get("CHECK_PREFIX", "C")
WITHIN = 3


def words_of(body):
    """The report's own words: the body without the code the reviewer quoted."""
    lines = body.replace("\r\n", "\n").split("\n")
    out, inside, seen = [], False, False
    for line in lines:
        if line.strip().startswith("```"):
            if not seen or inside:
                inside = not inside
                seen = True
                continue
        if inside:
            continue
        out.append(line)
    if not seen:                       # no fence: the quoted code is the first non-empty line
        k = next((i for i, l in enumerate(out) if l.strip()), None)
        if k is not None:
            out = out[k + 1:]
    text = "\n".join(out).strip()
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text


def pick(members):
    """members: dicts with file, line_start, run, pass, bucket, n, body. The one shown."""
    def key(m):
        label = "%s|%s|%s|%s|%s|%s" % (m["file"], m["line_start"], m["run"], m["pass"], m["bucket"], m["n"])
        return hashlib.sha256(label.encode("utf-8")).hexdigest()
    for m in sorted(members, key=key):
        if len(words_of(m["body"] or "")) >= 20:
            return m
    return None


def selftest():
    b1 = "```\n$x = $_GET['a'];\n```\nThe value is used without a check. A developer can print it."
    b2 = "$x = $_GET['a'];\nUsed without a check, which lets anyone change it."
    assert words_of(b1) == "The value is used without a check. A developer can print it.", words_of(b1)
    assert words_of(b2) == "Used without a check, which lets anyone change it.", words_of(b2)
    assert words_of("```\ncode only\n```") == ""
    ms = [dict(file="a.php", line_start=5, run=r, **{"pass": p}, bucket=1, n=1, body=b1)
          for r in ("m1", "m2") for p in (1, 2, 3)]
    a, b = pick(ms), pick(list(reversed(ms)))
    assert a is b, "the pick must not depend on the order given"
    assert pick([dict(file="a", line_start=1, run="m", **{"pass": 1}, bucket=1, n=1, body="```\nx\n```")]) is None
    print("selftest: ok (quoted code removed, pick is fixed and order-free, wordless reports passed over)")


def main():
    args = sys.argv[1:]
    if args == ["--selftest"]:
        return selftest()
    new_both = "--new-both" in args
    args = [a for a in args if a != "--new-both"]
    if len(args) not in (1, 2) or not all(a.isdigit() for a in args):
        print("usage: python3 check-make.py MIN_READINGS [MAX_READINGS] [--new-both]   |   --selftest")
        return 2
    least = int(args[0])
    most = int(args[1]) if len(args) == 2 else 10 ** 9
    if os.path.exists(OUT):
        print("check-make: %s is already there; it is not overwritten." % OUT)
        return 2
    m = sqlite3.connect(os.path.join(GRADING, "merged.sqlite"))
    ix = sqlite3.connect(os.path.join(GRADING, "index.sqlite"))
    ix.row_factory = sqlite3.Row
    ix.execute("create index if not exists f_key on findings(run, pass, bucket, n)")
    ix.execute("create index if not exists f_file on findings(file, line_start)")

    def finding(run, pas, bucket, n):
        return dict(ix.execute("select run, pass, bucket, n, file, line_start, body from findings "
                               "where run=? and pass=? and bucket=? and n=?", (run, pas, bucket, n)).fetchone())

    rows, skipped = [], 0
    for pid, file, readings in m.execute(
            "select id, file, readings from problems where readings>=? and readings<=? order by id", (least, most)):
        members = [finding(*r) for r in m.execute(
            "select run, pass, bucket, n from problem_findings where problem_id=?", (pid,))]
        one = pick(members)
        if one is None:
            skipped += 1
            continue
        rows.append(("main", pid, file, one["line_start"], readings, one))
    n_main = len(rows)
    if new_both:
        main_runs = set((m.execute("select value from settings where key='runs'").fetchone() or [""])[0].split())
        for file, first, runs in m.execute(
                "select file, line_first, runs from new_problems where runs like '%;%' order by file, line_first"):
            members = [dict(r) for r in ix.execute(
                "select run, pass, bucket, n, file, line_start, body from findings where file=? and "
                "line_start between ? and ? and quote in ('all','some')", (file, first, first + WITHIN))
                if r["run"] not in main_runs]
            one = pick(members)
            if one is None:
                skipped += 1
                continue
            rows.append(("new", "", file, one["line_start"], len({x["run"] for x in members}), one))
    rows.sort(key=lambda r: (r[2], r[3], r[0], str(r[1])))
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["check", "kind", "problem", "file", "line", "readings", "run", "pass", "bucket", "n", "report"])
        for i, (kind, pid, file, line, readings, one) in enumerate(rows, 1):
            w.writerow(["%s%06d" % (PREFIX, i), kind, pid, file, line, readings, one["run"], one["pass"],
                        one["bucket"], one["n"], words_of(one["body"])])
    print("checks written: %d  (problems with %d to %s readings: %d; new from follow-ups, both: %d)"
          % (len(rows), least, most if most < 10 ** 9 else "all", n_main, len(rows) - n_main))
    print("passed over, no report with words of its own: %d" % skipped)
    print("files: %d" % len({r[2] for r in rows}))
    by = {}
    for r in rows:
        by[r[5]["run"]] = by.get(r[5]["run"], 0) + 1
    print("whose report is shown: " + ", ".join("%s %d" % kv for kv in sorted(by.items())))
    print("wrote %s" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
