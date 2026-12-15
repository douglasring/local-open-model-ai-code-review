#!/usr/bin/env python3
"""Turn the findings of every reading into a list of distinct problems. Mechanical.

    python3 bucket-merge.py NAME [NAME...]          e.g.  python3 bucket-merge.py deepseek-t1 glm
    python3 bucket-merge.py NAME [NAME...] --new-in ASKNAME [ASKNAME...]
    python3 bucket-merge.py --selftest              checks the rule on made-up findings

--new-in: after the usual table, says what each follow-up run added. A follow-up
finding REPEATS a known problem when it is in the same file and its first line is
from that problem's first line to 3 lines after it (it would have joined that
group). Otherwise it is NEW; the new ones are grouped among themselves by the same
rule. The follow-up runs never change the main table or its count of readings.

Run from the trial folder, after bucket-index.py. Reads ../review-grading/index.sqlite.
Writes ../review-grading/merged.sqlite (rebuilt each time) and prints the counts.
Reads the answers' index only; sends nothing to any model; judges nothing.

THE RULE (decided Nov 25, 2026, before the three-pass results existed):
  Two findings are the same problem when they are in the same file and close together.
  - Only findings whose quoted code was found in the file (quote check "all" or
    "some") and that state a line number are merged. The others are kept, counted
    and marked, never merged.
  - Within a file, findings are taken in order of their first line number. The first
    one starts a group. Every following finding whose first line is within 3 of the
    GROUP'S FIRST line joins it. The next one that is not starts a new group. No
    chaining: a group never spans more than 4 lines of starts.
  - The type (security, bug, quality, performance) does not have to match. The
    problem lists every type and every severity reported there.
  Known cost, accepted: two different problems on the same lines become one entry.

A READING is one model's one pass over the whole program. With two models and three
passes there are six. For each problem the script counts how many readings reported
it (1 to 6), which models, and how many separate answers.

Tables written:
  problems(id, file, line_first, line_last, readings, models, runs, findings,
           answers, areas, severities, top_severity, roles)
  problem_findings(problem_id, run, pass, bucket, n)      -> rows of index.sqlite findings
  unmerged(run, pass, bucket, n, file, why)               -> kept, marked, not merged
"""
import os
import sqlite3
import sys

WITHIN = 3
GRADING = os.path.join("..", "review-grading")
SEV_ORDER = {"high": 3, "medium": 2, "low": 1}


def group(rows):
    """rows: findings of ONE file, each a dict with line_start. Returns list of groups."""
    rows = sorted(rows, key=lambda r: (r["line_start"], r["run"], r["pass"], r["bucket"], r["n"]))
    groups, first = [], None
    for r in rows:
        if first is None or r["line_start"] - first > WITHIN:
            groups.append([])
            first = r["line_start"]
        groups[-1].append(r)
    return groups


def merge(findings):
    """findings: iterable of dicts. Returns (problems, unmerged)."""
    by_file, unmerged = {}, []
    for r in findings:
        if r["quote"] not in ("all", "some"):
            unmerged.append((r, "quoted code not found in the file"))
        elif not r["file"]:
            unmerged.append((r, "no file"))
        elif r["line_start"] is None:
            unmerged.append((r, "no line number"))
        else:
            by_file.setdefault(r["file"], []).append(r)
    problems = []
    for file in sorted(by_file):
        for g in group(by_file[file]):
            readings = sorted({(r["run"], r["pass"]) for r in g})
            runs = sorted({r["run"] for r in g})
            sevs = sorted({(r["severity"] or "").lower() for r in g} - {""},
                          key=lambda s: -SEV_ORDER.get(s, 0))
            problems.append({
                "file": file,
                "line_first": g[0]["line_start"],
                "line_last": max(r["line_start"] for r in g),
                "readings": len(readings),
                "models": len(runs),
                "runs": ";".join(runs),
                "findings": len(g),
                "answers": len({(r["run"], r["pass"], r["bucket"]) for r in g}),
                "areas": ";".join(sorted({(r["area"] or "").lower() for r in g} - {""})),
                "severities": ";".join(sevs),
                "top_severity": sevs[0] if sevs else "",
                "roles": ";".join(sorted({r["role"] or "" for r in g} - {""})),
                "members": g,
            })
    return problems, unmerged


def added(problems, extra):
    """What follow-up findings add to the known problems. Returns (repeats, new_problems, unmerged)."""
    starts = {}
    for p in problems:
        starts.setdefault(p["file"], []).append(p["line_first"])
    usable, apart = [], 0
    for r in extra:
        if r["quote"] in ("all", "some") and r["file"] and r["line_start"] is not None:
            usable.append(r)
        else:
            apart += 1
    repeats, fresh = [], []
    for r in usable:
        if any(0 <= r["line_start"] - f <= WITHIN for f in starts.get(r["file"], ())):
            repeats.append(r)
        else:
            fresh.append(r)
    new_problems, _ = merge(fresh)
    return repeats, new_problems, apart


def selftest():
    def f(run, pas, bucket, n, file, line, quote="all", area="security", sev="medium"):
        return {"run": run, "pass": pas, "bucket": bucket, "n": n, "file": file, "line_start": line,
                "quote": quote, "area": area, "severity": sev, "role": "under review"}
    fs = [
        f("a", 1, 1, 1, "x.php", 10), f("b", 1, 1, 1, "x.php", 12, area="bug", sev="high"),
        f("a", 2, 1, 1, "x.php", 13), f("a", 3, 1, 1, "x.php", 14),     # 14 is 4 from 10: new group
        f("b", 2, 9, 2, "x.php", 17),                                   # 17 is 3 from 14: joins it
        f("a", 1, 2, 1, "x.php", 18),                                   # 18 is 4 from 14: new group
        f("a", 1, 2, 2, "y.php", 10),                                   # other file: never merged
        f("a", 1, 2, 3, "x.php", 11, quote="none"),                     # quote not found: kept apart
        f("a", 1, 2, 4, "x.php", None),                                 # no line: kept apart
        f("a", 1, 5, 1, "x.php", 10), f("a", 1, 6, 1, "x.php", 10),     # same reading, more answers
    ]
    ps, un = merge(fs)
    got = [(p["file"], p["line_first"], p["line_last"], p["findings"], p["readings"], p["models"]) for p in ps]
    want = [("x.php", 10, 13, 5, 3, 2), ("x.php", 14, 17, 2, 2, 2), ("x.php", 18, 18, 1, 1, 1),
            ("y.php", 10, 10, 1, 1, 1)]
    assert got == want, got
    assert ps[0]["areas"] == "bug;security" and ps[0]["top_severity"] == "high", ps[0]
    assert ps[0]["answers"] == 5, ps[0]["answers"]
    assert sorted(w for _, w in un) == ["no line number", "quoted code not found in the file"], un
    assert sum(p["findings"] for p in ps) + len(un) == len(fs)
    ex = [f("x", 1, 1, 1, "x.php", 13), f("x", 1, 1, 2, "x.php", 9),      # 13 repeats group 10; 9 is before it: new
          f("x", 1, 1, 3, "x.php", 30), f("y", 1, 1, 1, "x.php", 32),     # new, one problem, two runs
          f("x", 1, 1, 4, "z.php", 5), f("x", 1, 1, 5, "x.php", 12, quote="none")]
    rep, newp, apart = added(ps, ex)
    assert len(rep) == 1 and apart == 1, (len(rep), apart)
    assert [(p["file"], p["line_first"], p["models"]) for p in newp] == \
        [("x.php", 9, 1), ("x.php", 30, 2), ("z.php", 5, 1)], newp
    print("selftest: ok (grouping, no chaining, files kept apart, unmerged kept, nothing lost)")


def main():
    args = sys.argv[1:]
    if args == ["--selftest"]:
        return selftest()
    extras = []
    if "--new-in" in args:
        k = args.index("--new-in")
        args, extras = args[:k], args[k + 1:]
    if not args:
        print("usage: python3 bucket-merge.py NAME [NAME...] [--new-in ASKNAME...]   |   --selftest")
        return 2
    src = os.path.join(GRADING, "index.sqlite")
    if not os.path.exists(src):
        print("bucket-merge: %s is not there. Run bucket-index.py first." % src)
        return 2
    db = sqlite3.connect(src)
    db.row_factory = sqlite3.Row
    marks = ",".join("?" * len(args))
    rows = [dict(r) for r in db.execute(
        "select run, pass, bucket, n, file, role, line_start, area, severity, quote from findings "
        "where run in (%s)" % marks, args)]
    possible = db.execute("select count(*) from (select distinct run, pass from jobs where run in (%s))"
                          % marks, args).fetchone()[0]
    extra_rows = {}
    for x in extras:
        extra_rows[x] = [dict(r) for r in db.execute(
            "select run, pass, bucket, n, file, role, line_start, area, severity, quote from findings "
            "where run=?", (x,))]
    db.close()
    if not rows:
        print("bucket-merge: no findings for %s in the index." % ", ".join(args))
        return 2
    problems, unmerged = merge(rows)
    assert sum(p["findings"] for p in problems) + len(unmerged) == len(rows)

    out = os.path.join(GRADING, "merged.sqlite")
    if os.path.exists(out):
        os.remove(out)
    o = sqlite3.connect(out)
    o.executescript("""
    create table problems(id integer primary key, file, line_first int, line_last int, readings int,
                          models int, runs, findings int, answers int, areas, severities,
                          top_severity, roles);
    create table problem_findings(problem_id int, run, pass int, bucket int, n int);
    create table unmerged(run, pass int, bucket int, n int, file, why);
    create table settings(key, value);
    """)
    for i, p in enumerate(problems, 1):
        o.execute("insert into problems values(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (i, p["file"], p["line_first"], p["line_last"], p["readings"], p["models"], p["runs"],
                   p["findings"], p["answers"], p["areas"], p["severities"], p["top_severity"], p["roles"]))
        o.executemany("insert into problem_findings values(?,?,?,?,?)",
                      [(i, r["run"], r["pass"], r["bucket"], r["n"]) for r in p["members"]])
    o.executemany("insert into unmerged values(?,?,?,?,?,?)",
                  [(r["run"], r["pass"], r["bucket"], r["n"], r["file"], why) for r, why in unmerged])
    o.executemany("insert into settings values(?,?)",
                  [("runs", " ".join(args)), ("within_lines", str(WITHIN)), ("readings_possible", str(possible))])
    o.commit()
    o.close()

    n = len(problems)
    pct = lambda a, b: "%d%%" % round(100.0 * a / b) if b else "-"
    print("Findings read: %d.  Merged: %d.  Kept apart, not merged: %d." %
          (len(rows), len(rows) - len(unmerged), len(unmerged)))
    why = {}
    for _, w in unmerged:
        why[w] = why.get(w, 0) + 1
    for w in sorted(why, key=lambda k: -why[k]):
        print("   %-36s %d" % (w, why[w]))
    print("Distinct problems (same file, first lines within %d): %d   in %d files" %
          (WITHIN, n, len({p["file"] for p in problems})))
    print("Readings possible: %d (one model's one pass = one reading)" % possible)
    print("  reported by how many readings      problems   share   with a high   both models")
    for k in range(possible, 0, -1):
        g = [p for p in problems if p["readings"] == k]
        print("  %d of %d %s %8d   %5s   %11d   %11d" % (
            k, possible, " " * 24, len(g), pct(len(g), n),
            sum(1 for p in g if p["top_severity"] == "high"), sum(1 for p in g if p["models"] > 1)))
    for run in args:
        only = sum(1 for p in problems if p["runs"] == run)
        print("  only %-28s %8d   %5s" % (run, only, pct(only, n)))
    both = sum(1 for p in problems if p["models"] > 1)
    print("  more than one model %s %8d   %5s" % (" " * 13, both, pct(both, n)))
    print("  on a file under review: %d;  only ever seen as a context file: %d" % (
        sum(1 for p in problems if "under review" in p["roles"].split(";")),
        sum(1 for p in problems if "under review" not in p["roles"].split(";"))))
    if extras:
        o = sqlite3.connect(out)
        o.execute("create table new_problems(file, line_first int, line_last int, runs, findings int, "
                  "areas, severities, top_severity)")
        print("What the follow-up runs added (kept apart from the table above):")
        everything = []
        for x in extras:
            rep, newp, apart = added(problems, extra_rows[x])
            everything += extra_rows[x]
            print("  %s: %d findings; %d kept apart (no real quote or no line); %d repeat a known problem; "
                  "%d are new, in %d distinct new problems (%d with a high)" % (
                      x, len(extra_rows[x]), apart, len(rep), sum(p["findings"] for p in newp), len(newp),
                      sum(1 for p in newp if p["top_severity"] == "high")))
        rep, newp, apart = added(problems, everything)
        if len(extras) > 1:
            print("  together: %d distinct new problems; %d of them reported by more than one follow-up run" % (
                len(newp), sum(1 for p in newp if p["models"] > 1)))
        o.executemany("insert into new_problems values(?,?,?,?,?,?,?,?)",
                      [(p["file"], p["line_first"], p["line_last"], p["runs"], p["findings"], p["areas"],
                        p["severities"], p["top_severity"]) for p in newp])
        o.commit()
        o.close()
    print("wrote %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
