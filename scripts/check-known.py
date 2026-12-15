#!/usr/bin/env python3
"""How did the third model vote on problems that are known to be real?

    python3 check-known.py            (after check-read.py)
    python3 check-known.py --selftest

Run from the trial folder. Reads groups/checks.csv, ../review-grading/verdicts.csv,
index.sqlite, known.csv and known-precise.csv. Reads only; sends nothing; judges nothing.

A known-real problem is one the 2018 audit reported. Whether a report matches the audit
is decided by the FROZEN rule of audit-compare.py, which this script loads and uses as it
stands (same word lists, same input test, same place test); nothing is matched by hand.
What is tested is the one report the third model was SHOWN for each check:

  SAME PLACE : the shown report is in an audited file, speaks of that kind of problem,
               and sits within 5 lines of the audit's lines or quotes the audit's code.
  SAME INPUT : the same, and it names an input the audit names.
  FILE + KIND: in an audited file and speaks of that kind (may be another problem of
               that kind in the same file, so this level is loose).

For each level it prints how the third model voted, beside its votes on everything else.
If it says YES far more often to known-real problems than to the rest, its YES carries
information. If the rates are alike, it does not. Writes ../review-grading/known-verdicts.csv.
"""
import csv
import importlib.util
import os
import sqlite3
import sys

GRADING = os.path.join("..", "review-grading")


def frozen():
    spec = importlib.util.spec_from_file_location("audit_compare", "audit-compare.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def levels(ac, precise, audit, file, text, lo, hi):
    """The best level the report reaches against any audit check of its file, and which checks."""
    best, hits = None, []
    low, s = text.lower(), ac.sq(text)
    for i, (sec, kind, path, _detail) in enumerate(audit):
        if path != file:
            continue
        test = ac.rule_for(kind)
        if not (test and test(low)):
            continue
        pr = ac.precise_for(precise, sec, path)
        b = bool(pr and any(ac.names_input(low, x) for x in pr["inputs"]))
        c = bool(pr and ((lo is not None and any(lo - 5 <= b2 and (hi if hi is not None else lo) + 5 >= a2
                                                 for a2, b2 in pr["lines"]))
                         or any(code in s for code in pr["code"])))
        level = "SAME PLACE" if c else "SAME INPUT" if b else "FILE + KIND"
        hits.append((i, sec, kind, level))
        order = ("FILE + KIND", "SAME INPUT", "SAME PLACE")
        if best is None or order.index(level) > order.index(best):
            best = level
    return best, hits


def selftest():
    ac = frozen()
    audit = [("9.9", "SQL injection", "a/x.php", "")]
    precise = [{"section": "9.9", "file": "x.php", "lines": [(40, 42)], "inputs": ["catid"], "code": []}]
    t = "security the value $catid goes into the query: sql injection"
    assert levels(ac, precise, audit, "a/x.php", t, 41, 41)[0] == "SAME PLACE"
    assert levels(ac, precise, audit, "a/x.php", t, 300, 300)[0] == "SAME INPUT"
    assert levels(ac, precise, audit, "a/x.php", "security sql injection through another value", 300, 300)[0] == "FILE + KIND"
    assert levels(ac, precise, audit, "a/x.php", "bug the loop never ends", 41, 41)[0] is None
    assert levels(ac, precise, audit, "a/y.php", t, 41, 41)[0] is None
    print("selftest: ok (uses the frozen rule; place, input, kind and no-match told apart)")


def main():
    if sys.argv[1:] == ["--selftest"]:
        return selftest()
    ac = frozen()
    precise = ac.load_precise()
    db = sqlite3.connect(os.path.join(GRADING, "index.sqlite"))
    in_buckets = [r[0] for r in db.execute("select distinct file from job_files")]
    audit = []
    with open("known.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for path in [p.strip() for p in r["files"].split(";") if p.strip()]:
                if path not in in_buckets:              # same bare-name rule as the frozen script
                    ends = [x for x in in_buckets if x.endswith("/" + path)]
                    if len(ends) == 1:
                        path = ends[0]
                audit.append((r["section"], r["kind"], path, r.get("detail", "")))
    audit_files = {a[2] for a in audit}
    with open(os.path.join(GRADING, "verdicts.csv"), newline="", encoding="utf-8") as f:
        verdict = {r["check"]: r["verdict"] for r in csv.DictReader(f)}
    db.execute("create index if not exists f_key on findings(run, pass, bucket, n)")
    groups = {"SAME PLACE": [], "SAME INPUT": [], "FILE + KIND": [], "other reports in audited files": [],
              "everything else": []}
    rows, covered = [], {}
    with open(os.path.join("groups", "checks.csv"), newline="", encoding="utf-8") as f:
        for c in csv.DictReader(f):
            v = verdict.get(c["check"])
            if v is None:
                continue
            if c["file"] not in audit_files:
                groups["everything else"].append(v)
                continue
            got = db.execute("select area, body, line_start, line_end from findings where run=? and pass=? "
                             "and bucket=? and n=?", (c["run"], c["pass"], c["bucket"], c["n"])).fetchone()
            if not got:
                groups["everything else"].append(v)
                continue
            area, body, lo, hi = got
            best, hits = levels(ac, precise, audit, c["file"], (area or "") + " " + (body or ""), lo, hi)
            groups[best or "other reports in audited files"].append(v)
            for i, sec, kind, level in hits:
                rows.append([c["check"], c["file"], c["line"], c["readings"], sec, kind, level, v])
                covered.setdefault(i, []).append((level, v))
    with open(os.path.join(GRADING, "known-verdicts.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["check", "file", "line", "readings", "audit_section", "audit_kind", "level", "verdict"])
        w.writerows(rows)
    pct = lambda a, b: "%3d%%" % round(100.0 * a / b) if b else "   -"
    print("How the third model voted, by whether the report it was shown matches the 2018 audit:")
    print("  %-32s %8s   %5s %5s %12s %10s" % ("", "reports", "YES", "NO", "CANNOT TELL", "unreadable"))
    for label in ("SAME PLACE", "SAME INPUT", "FILE + KIND", "other reports in audited files", "everything else"):
        g = groups[label]
        n = len(g)
        print("  %-32s %8d   %5s %5s %12s %10s" % (label, n, pct(g.count("YES"), n), pct(g.count("NO"), n),
                                                    pct(g.count("CANNOT TELL"), n), pct(g.count("unreadable"), n)))
    tight = groups["SAME PLACE"] + groups["SAME INPUT"]
    print("  %-32s %8d   %5s %5s %12s %10s" % ("SAME PLACE or SAME INPUT", len(tight), pct(tight.count("YES"), len(tight)),
          pct(tight.count("NO"), len(tight)), pct(tight.count("CANNOT TELL"), len(tight)),
          pct(tight.count("unreadable"), len(tight))))
    print("Of the audit's %d checks:" % len(audit))
    for name, want in (("a shown report at SAME PLACE or SAME INPUT", ("SAME PLACE", "SAME INPUT")),
                       ("a shown report at any level", ("SAME PLACE", "SAME INPUT", "FILE + KIND"))):
        have = [i for i, hv in covered.items() if any(l in want for l, _ in hv)]
        yes = [i for i in have if any(l in want and v == "YES" for l, v in covered[i])]
        no_only = [i for i in have if not any(l in want and v == "YES" for l, v in covered[i])
                   and any(l in want and v == "NO" for l, v in covered[i])]
        print("  with %-44s %3d;  at least one YES: %3d;  no YES and at least one NO: %3d" % (
            name + ":", len(have), len(yes), len(no_only)))
    kinds = {}
    for r in rows:
        if r[6] in ("SAME PLACE", "SAME INPUT"):
            kinds.setdefault(r[5][:40], []).append(r[7])
    if kinds:
        print("SAME PLACE or SAME INPUT, by the audit's kind (a report can count under more than one check):")
        for k, g in sorted(kinds.items(), key=lambda kv: -len(kv[1])):
            print("  %-42s %4d   YES %s  NO %s  CANNOT TELL %s" % (k, len(g), pct(g.count("YES"), len(g)),
                                                                   pct(g.count("NO"), len(g)), pct(g.count("CANNOT TELL"), len(g))))
    print("wrote %s" % os.path.join(GRADING, "known-verdicts.csv"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
