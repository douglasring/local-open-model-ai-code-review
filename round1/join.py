#!/usr/bin/env python3
"""Join a reviewer's findings that ended up split over several saved files into one complete file.

Why: a round rewrote FINDINGS.md, so the reviewer's findings now live in more than one .md/.csv piece.
Given the pieces oldest-first, this builds one findings file per file on the
worklist, checks every ticked file has exactly one entry, and writes everything into NAME/:
  - FINDINGS-joined.md    one entry per file, worklist order, in the reviewer's own format
  - joined.csv            columns of findings.csv plus a piece column
  - second-entries.md     entries a later piece had for a file an earlier piece already covered
  - JOIN-REPORT.md        counts, gaps, extras, and a COMPLETE / NOT COMPLETE verdict

Run from the trial folder:  python3 join.py ds ds/piece1.csv:1-665 ds/piece2.md ds/piece3.md
Read-only on every input; writes only the four outputs above.
"""
import csv, re, sys
from collections import OrderedDict
from pathlib import Path
from summarize import read_findings, kind_of   # reuse the parser; never write a second one


def norm_path(p):
    """Strip backticks and a leading ./ ; a path not under code/ gets code/ in front."""
    p = p.strip().strip("`")
    if p.startswith("./"):
        p = p[2:]
    if not p.startswith("code/"):
        p = "code/" + p
    return p


def heading_file(line):
    """The file a '## ' heading names, normalized (dropping the ': no findings' marker)."""
    return norm_path(line[3:].split(": no findings")[0].strip())


def parse_piece(arg):
    """('path', from_line or None, to_line or None) for a piece argument like ds/xxx.csv:1-665."""
    if ":" in arg:
        path_part, _, range_part = arg.rpartition(":")
        if re.match(r"^\d+-\d+$", range_part):
            lo, hi = range_part.split("-", 1)
            return path_part, int(lo), int(hi)
    return arg, None, None


def dedupe(rows):
    """Keep all findings for a file, dropping only exact repeats (line, type text, code)."""
    seen, out, dropped = set(), [], 0
    for r in rows:
        key = (r["line"], r["type_as_written"], r["code"])
        if key in seen:
            dropped += 1
            continue
        seen.add(key)
        out.append(r)
    return out, dropped


def csv_rows(path):
    """Read a findings.csv-style piece into read_findings-shaped dicts, paths normalized."""
    rows = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            rows.append({"file": norm_path(r["file"]), "line": r["line"],
                         "type_as_written": r.get("type_as_written", ""),
                         "type": r.get("type", ""), "severity": r.get("severity", ""),
                         "confidence": r.get("confidence", ""), "code": r.get("code", ""),
                         "why": r.get("why", "")})
    return rows


def md_entries(path):
    """(file -> rows) and (file -> is_covered) for a reviewer .md piece, reusing read_findings."""
    covered, rows = set(), {}
    for raw in Path(path).read_text(errors="replace").splitlines():
        if raw.startswith("## "):
            covered.add(heading_file(raw))
    for r in read_findings(Path(path)):
        f = norm_path(r["file"])
        r["file"] = f
        rows.setdefault(f, []).append(r)
    return covered, rows


def piece_entries(arg, worklist):
    """The entries a single piece provides: {file: ('findings', rows) | ('none', None)}.

    Also returns the piece's own counts and the number of exact repeats dropped inside it.
    """
    path, lo, hi = parse_piece(arg)
    p = Path(path)
    entries, covered, rows = OrderedDict(), set(), OrderedDict()
    if p.suffix == ".csv":
        # A csv piece covers every [x] file whose worklist line is in the FROM-TO range; one with no rows counts as no findings.
        for i in (i for i, (mark, _) in enumerate(worklist, 1) if lo is None or (lo <= i <= hi)):
            mark, f = worklist[i - 1]
            if mark == "x":
                covered.add(f)
        # Any file the csv names is also part of this piece, even if it fell outside the range.
        for r in csv_rows(p):
            covered.add(r["file"])
            rows.setdefault(r["file"], []).append(r)
    else:
        covered, rows = md_entries(p)

    dropped = 0
    for f in sorted(covered):
        fr, d = dedupe(rows.get(f, []))
        dropped += d
        entries[f] = ("findings", fr) if fr else ("none", None)

    # The piece's own counts (before any later piece is discarded).
    with_f = sum(1 for kind, rr in entries.values() if kind == "findings" and rr)
    n_find = sum(len(rr) for kind, rr in entries.values() if kind == "findings")
    return entries, {"covered": len(entries), "with_findings": with_f, "findings": n_find}, dropped


def render_rows(rows):
    out = []
    for r in rows:
        out.append("- line %s | %s | %s | confidence: %s" % (r["line"], r["type_as_written"], r["severity"], r["confidence"]))
        if r["code"]:
            out.append("  code: `%s`" % r["code"])
        if r["why"]:
            out.append("  why: %s" % r["why"])
    return "\n".join(out)


def main():
    name = sys.argv[1]
    pieces = sys.argv[2:]
    root = Path(name)

    worklist = []          # (mark, path) in file order
    for raw in (root / "WORKLIST.md").read_text(errors="replace").splitlines():
        m = re.match(r"^\[(.)\]\s*(.*)$", raw)
        if m:
            worklist.append((m.group(1), norm_path(m.group(2))))

    winning = OrderedDict()            # path -> (('findings', rows) | ('none', None), piece)
    second = OrderedDict()             # path -> [(piece, entry), ...]
    per_piece = []
    total_drops = 0
    for arg in pieces:
        entries, counts, dropped = piece_entries(arg, worklist)
        per_piece.append((arg, counts))
        total_drops += dropped
        for f, entry in entries.items():
            if f in winning:
                second.setdefault(f, []).append((arg, entry))
            else:
                winning[f] = (entry, arg)

    marks = {f: mark for mark, f in worklist}
    gaps, extras, joined = [], [], []      # joined: (path, rows|None|'gap', piece)
    for mark, f in worklist:
        if mark != "x":
            continue
        if f in winning:
            entry, piece = winning[f]
            joined.append((f, entry[1] if entry[0] == "findings" else None, piece))
        else:
            gaps.append(f)
            joined.append((f, "gap", None))
    extras = [f for f in winning if marks.get(f) != "x"]

    # FINDINGS-joined.md
    out = []
    for f, rows, _ in joined:
        if rows == "gap":
            out.append("## %s: NO ENTRY (ticked, text lost)" % f)
        elif rows:
            out.append("## %s\n%s" % (f, render_rows(rows)))
        else:
            out.append("## %s: no findings" % f)
    (root / "FINDINGS-joined.md").write_text("\n".join(out) + "\n" if out else "")

    # joined.csv
    with open(root / "joined.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["file", "line", "type_as_written", "type", "severity", "confidence", "code", "why", "piece"])
        w.writeheader()
        for f, rows, piece in joined:
            if rows and rows != "gap":
                for r in rows:
                    w.writerow({**r, "piece": piece})

    # second-entries.md
    sec_lines = []
    for f, items in second.items():
        for piece, entry in items:
            if entry[0] == "findings" and entry[1]:
                sec_lines.append("## %s\n(from: %s)\n%s" % (f, piece, render_rows(entry[1])))
            else:
                sec_lines.append("## %s: no findings\n(from: %s)" % (f, piece))
    (root / "second-entries.md").write_text("\n".join(sec_lines) + "\n" if sec_lines else "")

    # report
    n_entries = len(joined)
    with_findings = sum(1 for _, rows, _ in joined if rows and rows != "gap")
    n_find = sum(len(rows) for _, rows, _ in joined if rows and rows != "gap")
    report = ["# JOIN report (%s)" % name, "",
              "- Files on the list: %d" % len(worklist),
              "- Ticked: %d" % sum(1 for m, _ in worklist if m == "x"),
              "- Stuck: %d" % sum(1 for m, _ in worklist if m == "!"),
              "- Entries in FINDINGS-joined.md: %d" % n_entries,
              "- Files with findings: %d" % with_findings,
              "- Findings: %d" % n_find, "",
              "## Per piece", ""]
    for arg, c in per_piece:
        report += ["### %s" % arg,
                   "- Files covered: %d" % c["covered"],
                   "- Files with findings: %d" % c["with_findings"],
                   "- Findings: %d" % c["findings"], ""]
    report += ["## Gaps (%d)" % len(gaps), ""] + ["- %s" % g for g in gaps] + [""]
    report += ["## Extras (%d)" % len(extras), ""] + ["- %s" % x for x in extras] + [""]
    report += ["## Second entries: %d" % sum(len(v) for v in second.values()),
               "## Exact repeats dropped: %d" % total_drops, "",
               "COMPLETE: every ticked file has exactly one entry" if not gaps
               else "NOT COMPLETE: %d gaps" % len(gaps)]
    (root / "JOIN-REPORT.md").write_text("\n".join(report) + "\n")
    print("\n".join(report))


if __name__ == "__main__":
    main()
