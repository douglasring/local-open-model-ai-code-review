#!/usr/bin/env python3
"""Which findings can be published: is the code they quote still in the current version?

    python3 publish-sort.py REPO TAG [TAG...]     e.g.  python3 publish-sort.py ../review-later.git v9 v8
    python3 publish-sort.py --selftest

Run from the trial folder. REPO is a git folder that holds the program's CURRENT
versions (a separate copy from the read-only review copy); each TAG is a version
people still run. Uses `git ls-tree` and `git cat-file` only: nothing is checked out,
run, installed or fetched here, and no model is involved. Reads the lists and verdict
files named in CHECK_LISTS (default: groups/checks.csv with verdicts.csv, and
groups/checks-low.csv with verdicts-low.csv; a missing pair is skipped), the review copy
(RUN_CODE, default "code") and ../review-grading/index.sqlite. Reads only.
Writes ../review-grading/publish-sort.csv and prints the counts.

THE RULE (Dec 1, 2026):
  For each check, take the one report that was shown to the third model and the code it
  quotes. Find the whole source lines of the reviewed version that hold that quoted
  code (near the report's line if any are; otherwise wherever they are in its file).
  A source line counts only if it has at least 12 characters once spaces are removed,
  so that a bare brace or a one-word line decides nothing.
    STILL THERE : at least one of those source lines appears, as a whole line and
                  ignoring all spacing, somewhere in one of the current versions.
                  The finding is held back.
    GONE        : none of them appears anywhere in any of the current versions.
                  The finding can be published in full.
    UNDECIDED   : no source line long enough to test. Held back.
  Known weakness: a flaw can live on in reworded code. Its old lines are GONE and the
  problem is not.
"""
import csv
import hashlib
import importlib.util
import os
import re
import sqlite3
import subprocess
import sys

GRADING = os.path.join("..", "review-grading")
CODE = os.environ.get("RUN_CODE", "code")
MIN_CHARS = 12
NUM_PREFIX = re.compile(r"^\s*\d+(\s*[\t:|]\s*|\s+)")
DEFAULT_LISTS = "groups/checks.csv:verdicts.csv,groups/checks-low.csv:verdicts-low.csv"


def bare(s):
    return "".join(s.split())


def key(s):
    return hashlib.blake2b(bare(s).encode("utf-8", "replace"), digest_size=8).digest()


def squeeze(s):
    return " ".join(s.split())


def quoted_lines(body):
    """Same reading as bucket-index.py: the first ``` block, else the first non-empty line."""
    inside, out, seen = False, [], False
    rows = body.replace("\r\n", "\n").split("\n")
    for line in rows:
        if line.strip().startswith("```"):
            if inside:
                break
            inside, seen = True, True
            continue
        if inside:
            out.append(line)
    if not seen:
        out = [l for l in rows if l.strip()][:1]
    return out


def source_lines(file_rows, body, line):
    """The whole lines of the reviewed file that hold the quoted code."""
    picked = []
    for raw in quoted_lines(body):
        q, alt = squeeze(raw), squeeze(NUM_PREFIX.sub("", raw))
        if len(q.replace(" ", "")) < 8:
            continue
        where = [i for i, row in enumerate(file_rows, 1)
                 if q in squeeze(row) or (len(alt) >= 8 and alt in squeeze(row))]
        close = [i for i in where if line is not None and abs(i - line) <= 5]
        picked += [file_rows[i - 1] for i in (close or where)]
    return picked


def decide(rows, present):
    telling = [r for r in rows if len(bare(r)) >= MIN_CHARS]
    if not telling:
        return "UNDECIDED"
    return "STILL THERE" if any(key(r) in present for r in telling) else "GONE"


def current_lines(repo, tags):
    """Keys of every line (12+ characters without spaces) of every text file in the tags."""
    blobs = set()
    for tag in tags:
        got = subprocess.run(["git", "-C", repo, "ls-tree", "-r", tag], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if got.returncode != 0:
            raise SystemExit("publish-sort: git cannot list %s in %s: %s" % (
                tag, repo, got.stderr.decode("utf-8", "replace").strip()[:200]))
        for row in got.stdout.decode("utf-8", "replace").split("\n"):
            parts = row.split(None, 3)
            if len(parts) == 4 and parts[1] == "blob":
                blobs.add(parts[2])
    present, files = set(), 0
    p = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for sha in sorted(blobs):
        p.stdin.write((sha + "\n").encode()); p.stdin.flush()
        head = p.stdout.readline().split()
        if len(head) < 3:
            continue
        size = int(head[2])
        data = p.stdout.read(size); p.stdout.read(1)
        if b"\0" in data[:8000]:
            continue
        files += 1
        for line in data.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            if len(bare(line)) >= MIN_CHARS:
                present.add(key(line))
    p.stdin.close(); p.wait()
    return present, files


def selftest():
    rows = ["<?php", "$id = $_GET['id'];", "  $q = \"select * from t where id = $id\";", "}", "echo 'x';"]
    body = "```\n$q = \"select * from t where id = $id\";\n```\nThe value goes into the query."
    got = source_lines(rows, body, 3)
    assert got == [rows[2]], got
    present = {key("$q   =   \"select * from t where id = $id\";")}
    assert decide(got, present) == "STILL THERE"          # spacing ignored
    assert decide(got, {key("$q = \"select * from t where id = ?\";")}) == "GONE"   # the line was rewritten
    assert decide(["}"], present) == "UNDECIDED" and decide([], present) == "UNDECIDED"
    assert source_lines(rows, "3\t$q = \"select * from t where id = $id\";\nwords", 3) == [rows[2]]
    two = rows + ["// filler line number %d here" % i for i in range(20)] + ["$id = $_GET['id'];"]
    assert source_lines(two, "```\n$id = $_GET['id'];\n```\nw", 2) == [rows[1]]      # the one near the line
    assert len(source_lines(two, "```\n$id = $_GET['id'];\n```\nw", None)) == 2      # no line: every place
    print("selftest: ok (quoted code traced to whole lines, spacing ignored, rewritten = gone, short = undecided)")


def main():
    args = sys.argv[1:]
    if args == ["--selftest"]:
        return selftest()
    if len(args) < 2:
        print("usage: python3 publish-sort.py REPO TAG [TAG...]   |   --selftest")
        return 2
    repo, tags = args[0], args[1:]
    present, nfiles = current_lines(repo, tags)
    print("current versions %s: %d text files read, %d different lines of %d+ characters" % (
        ", ".join(tags), nfiles, len(present), MIN_CHARS))
    db = sqlite3.connect(os.path.join(GRADING, "index.sqlite"))
    db.execute("create index if not exists f_key on findings(run, pass, bucket, n)")
    cache, out = {}, []
    for pair in os.environ.get("CHECK_LISTS", DEFAULT_LISTS).split(","):
        lst, ver = pair.split(":")
        vp = os.path.join(GRADING, ver)
        if not (os.path.exists(lst) and os.path.exists(vp)):
            print("skipped (not there yet): %s with %s" % (lst, ver))
            continue
        with open(vp, newline="", encoding="utf-8") as f:
            verdict = {r["check"]: r["verdict"] for r in csv.DictReader(f)}
        with open(lst, newline="", encoding="utf-8") as f:
            for c in csv.DictReader(f):
                if c["file"] not in cache:
                    try:
                        with open(os.path.join(CODE, c["file"]), encoding="utf-8", errors="replace") as g:
                            cache[c["file"]] = g.read().replace("\r\n", "\n").replace("\r", "\n").split("\n")
                    except OSError:
                        cache[c["file"]] = []
                got = db.execute("select body from findings where run=? and pass=? and bucket=? and n=?",
                                 (c["run"], c["pass"], c["bucket"], c["n"])).fetchone()
                line = int(c["line"]) if str(c["line"]).isdigit() else None
                rows = source_lines(cache[c["file"]], (got[0] if got else "") or "", line)
                out.append([c["check"], lst, c["kind"], c["file"], c["line"], c["readings"],
                            verdict.get(c["check"], "not checked"), decide(rows, present)])
    with open(os.path.join(GRADING, "publish-sort.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["check", "list", "kind", "file", "line", "readings", "verdict", "status"])
        w.writerows(out)
    n = len(out)
    pct = lambda a, b: "%3d%%" % round(100.0 * a / b) if b else "   -"
    print("Checks sorted: %d" % n)
    print("  %-14s %8s  %6s    %s" % ("", "checks", "share", "of which the third model said YES / NO / CANNOT TELL"))
    for status, what in (("GONE", "can be published in full"), ("STILL THERE", "held back"), ("UNDECIDED", "held back")):
        g = [r for r in out if r[7] == status]
        print("  %-14s %8d  %6s    %d / %d / %d    (%s)" % (
            status, len(g), pct(len(g), n), sum(1 for r in g if r[6] == "YES"), sum(1 for r in g if r[6] == "NO"),
            sum(1 for r in g if r[6] == "CANNOT TELL"), what))
    print("wrote %s" % os.path.join(GRADING, "publish-sort.csv"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
