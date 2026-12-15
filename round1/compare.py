#!/usr/bin/env python3
"""Compare the first reading of the code with the second reading (the repeat list).

Why: each reviewer read every file once (NAME/joined.csv), then read a repeat list of files a
second time (NAME-repeat/joined.csv and NAME-repeat2/joined.csv, taken together). This script asks,
for each repeat-list file: when the same model reads the same file twice, how often does it say the
same thing?

Run from the trial folder:  python3 compare.py NAME
Read-only on every input; writes only compare/NAME-REPORT.md, compare/NAME-files.csv,
compare/NAME-findings.csv, and prints the report to the screen. Deterministic, no randomness.
"""
import csv, re, sys
from pathlib import Path
from join import norm_path     # reuse the path cleaner; never write a second one

NEAR = 5          # two findings pair if their line numbers are no more than this apart
SEV_ORDER = ("high", "medium", "low", "not stated")


def read_worklist(path):
    """The paths named on a WORKLIST.md, normalized. Lines start with a mark such as '[x] '."""
    files = []
    for raw in path.read_text(errors="replace").splitlines():
        m = re.match(r"^\[(.)\]\s*(.*)$", raw)
        if m:
            files.append(norm_path(m.group(2)))
    return files


def load_findings(path):
    """The findings of NAME/joined.csv (one reading) as simple dicts, paths normalized."""
    rows = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            rows.append({
                "file": norm_path(r["file"]),
                "line": (r.get("line") or "").strip(),
                "type": r.get("type") or "",
                "severity": r.get("severity") or "",
            })
    return rows


def parse_line(line):
    """The integer line number, or None if the finding has no (usable) line number."""
    try:
        return int(line)
    except (TypeError, ValueError):
        return None


def pair_file(first, second):
    """[(first_index, second_index), ...] pairing first-reading with second-reading findings.

    Two findings may pair when their line numbers are no more than NEAR apart. A finding with no
    line number never pairs. Walk the possible pairs in a fixed order (distance, then first-reading
    line, then second-reading line, then the row order in the csv) and take a pair when neither
    finding is already paired, so the result is always the same.
    """
    possible = []
    for fi, f in enumerate(first):
        fl = parse_line(f["line"])
        if fl is None:
            continue
        for si, s in enumerate(second):
            sl = parse_line(s["line"])
            if sl is None:
                continue
            d = abs(fl - sl)
            if d <= NEAR:
                possible.append((d, fl, sl, fi, si))
    possible.sort()
    used_f, used_s, taken = set(), set(), []
    for _d, _fl, _sl, fi, si in possible:
        if fi in used_f or si in used_s:
            continue
        used_f.add(fi)
        used_s.add(si)
        taken.append((fi, si))
    return taken


def pct(a, b):
    """Percentage as one decimal; a percentage of nothing is 'n/a'."""
    if b == 0:
        return "n/a"
    return "%.1f%%" % (100.0 * a / b)


def kappa(a, b, c, d):
    """Cohen's kappa over the 2x2 agreement table, or 'not defined' on division by zero.

    a = flagged both, b = flagged first only, c = flagged second only, d = clean both.
    """
    n = a + b + c + d
    if n == 0:
        return "not defined"
    p_o = (a + d) / n
    first_flagged = (a + b) / n
    second_flagged = (a + c) / n
    p_e = first_flagged * second_flagged + (1 - first_flagged) * (1 - second_flagged)
    denom = 1 - p_e
    if denom == 0:
        return "not defined"
    return "%.2f" % ((p_o - p_e) / denom)


def sev_label(sev):
    """The seriousness bucket for a finding; blank or 'not stated' counts as 'not stated'."""
    s = (sev or "").strip().lower()
    if s in ("", "not stated", "notstated", "none"):
        return "not stated"
    return s


def main():
    if len(sys.argv) < 2:
        print("usage: python3 compare.py NAME")
        return
    name = sys.argv[1]
    base = Path(name)
    rep1 = Path(name + "-repeat")
    rep2 = Path(name + "-repeat2")

    inputs = {
        "first reading": base / "joined.csv",
        "second reading 1": rep1 / "joined.csv",
        "second reading 2": rep2 / "joined.csv",
        "repeat list 1": rep1 / "WORKLIST.md",
        "repeat list 2": rep2 / "WORKLIST.md",
        "main worklist": base / "WORKLIST.md",
    }
    missing = [p for p in inputs.values() if not p.is_file()]
    if missing:
        print("nothing written: missing input(s): " + ", ".join(str(p) for p in missing))
        return

    # Repeat list, from both repeat worklists, taken together.
    repeat1 = read_worklist(rep1 / "WORKLIST.md")
    repeat2 = read_worklist(rep2 / "WORKLIST.md")
    overlap = sorted(set(repeat1) & set(repeat2))
    if overlap:
        print("nothing written: path(s) on both repeat lists: " + ", ".join(overlap))
        return

    repeat_files = repeat1 + repeat2
    repeat_set = set(repeat_files)
    base_files = set(read_worklist(base / "WORKLIST.md"))
    not_in_main = sorted(p for p in repeat_files if p not in base_files)
    if not_in_main:
        print("nothing written: repeat-list path(s) not in %s/WORKLIST.md: %s"
              % (name, ", ".join(not_in_main)))
        return

    second_rows = load_findings(rep1 / "joined.csv") + load_findings(rep2 / "joined.csv")
    stray = sorted({r["file"] for r in second_rows} - repeat_set)
    if stray:
        print("nothing written: second reading has finding(s) for file(s) not on the repeat list: "
              + ", ".join(stray))
        return

    # First-reading findings for repeat files only; findings in other files are ignored.
    first_rows = [r for r in load_findings(base / "joined.csv") if r["file"] in repeat_set]

    # Group findings per repeat file, keeping csv row order.
    first_by_file = {f: [] for f in repeat_files}
    second_by_file = {f: [] for f in repeat_files}
    for r in first_rows:
        first_by_file[r["file"]].append(r)
    for r in second_rows:
        second_by_file[r["file"]].append(r)

    # ---- Measure 1: whole files ------------------------------------------
    flagged_both = clean_both = first_only = second_only = 0
    file_rows = []          # for NAME-files.csv
    pair_rows = []          # for NAME-findings.csv

    first_paired = []       # (severity, paired_bool) per first-reading finding, over repeat files
    second_paired = []      # paired bool per second-reading finding
    same_kind = different_kind = 0
    total_pairs = 0

    for f in sorted(repeat_files):
        first = first_by_file[f]
        second = second_by_file[f]
        taken = pair_file(first, second)

        has_first = len(first) > 0
        has_second = len(second) > 0
        if has_first and has_second:
            result = "flagged both"
            flagged_both += 1
        elif (not has_first) and (not has_second):
            result = "clean both"
            clean_both += 1
        elif has_first:
            result = "first only"
            first_only += 1
        else:
            result = "second only"
            second_only += 1

        file_rows.append((f, len(first), len(second), len(taken), result))

        taken_first = {fi for fi, _ in taken}
        taken_second = {si for _, si in taken}

        for fi, r in enumerate(first):
            first_paired.append((r["severity"], fi in taken_first))
        for si, r in enumerate(second):
            second_paired.append(si in taken_second)

        for fi, si in taken:
            total_pairs += 1
            if first[fi]["type"] == second[si]["type"]:
                same_kind += 1
            else:
                different_kind += 1

        # NAME-findings.csv rows: first reading.
        for fi, r in enumerate(first):
            if fi in taken_first:
                si = next(s for s in taken if s[0] == fi)[1]
                pair_rows.append((f, "first", r["line"], r["type"], r["severity"],
                                  "yes", second[si]["line"],
                                  "yes" if r["type"] == second[si]["type"] else "no"))
            else:
                pair_rows.append((f, "first", r["line"], r["type"], r["severity"],
                                  "no", "", ""))
        # NAME-findings.csv rows: second reading.
        for si, r in enumerate(second):
            if si in taken_second:
                fi = next(ff for ff in taken if ff[1] == si)[0]
                pair_rows.append((f, "second", r["line"], r["type"], r["severity"],
                                  "yes", first[fi]["line"],
                                  "yes" if first[fi]["type"] == r["type"] else "no"))
            else:
                pair_rows.append((f, "second", r["line"], r["type"], r["severity"],
                                  "no", "", ""))

    # ---- Measure 2: single findings --------------------------------------
    first_total = len(first_paired)
    first_found = sum(1 for _sev, paired in first_paired if paired)
    second_total = len(second_paired)
    second_found = sum(1 for paired in second_paired if paired)

    # Found again by seriousness of the first-reading finding.
    sev = {}
    for s, paired in first_paired:
        lbl = sev_label(s)
        c, f = sev.get(lbl, (0, 0))
        sev[lbl] = (c + 1, f + (1 if paired else 0))
    extra_sevs = sorted(k for k in sev if k not in SEV_ORDER)
    sev_order = list(SEV_ORDER) + extra_sevs

    # ---- Outputs ---------------------------------------------------------
    out_dir = Path("compare")
    out_dir.mkdir(exist_ok=True)

    lines = []
    lines.append("# Compare report: %s" % name)
    lines.append("")
    lines.append("- Reviewer: %s" % name)
    lines.append("- Repeat files: %d" % len(repeat_files))
    lines.append("- NEAR: %d" % NEAR)
    lines.append("")
    lines.append("# Whole files")
    lines.append("")
    lines.append("- Flagged both times: %d" % flagged_both)
    lines.append("- Clean both times: %d" % clean_both)
    lines.append("- Flagged first time only: %d" % first_only)
    lines.append("- Flagged second time only: %d" % second_only)
    same = flagged_both + clean_both
    lines.append("- Same answer both times: %.1f%%" % (100.0 * same / len(repeat_files)) if repeat_files else "- Same answer both times: n/a")
    lines.append("- Agreement beyond chance (kappa): %s" % kappa(flagged_both, first_only,
                                                                 second_only, clean_both))
    lines.append("")
    lines.append("# Single findings")
    lines.append("")
    lines.append("- First-reading findings: %d; found again (paired): %d (%s)"
                 % (first_total, first_found, pct(first_found, first_total)))
    lines.append("- Second-reading findings: %d; also in the first reading (paired): %d (%s)"
                 % (second_total, second_found, pct(second_found, second_total)))
    lines.append("- Of the pairs, same kind: %d" % same_kind)
    lines.append("- Of the pairs, different kind: %d" % different_kind)
    lines.append("")
    lines.append("# Found again by seriousness of the first-reading finding")
    lines.append("")
    for lbl in sev_order:
        if lbl not in sev:
            continue
        c, f = sev[lbl]
        lines.append("- %s: count %d, found again %d, %s" % (lbl, c, f, pct(f, c)))

    report_text = "\n".join(lines) + "\n"
    (out_dir / ("%s-REPORT.md" % name)).write_text(report_text)

    with open(out_dir / ("%s-files.csv" % name), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "first_findings", "second_findings", "paired", "result"])
        w.writerows(file_rows)

    # Sort findings by file, reading, line (blank line numbers first), then original row order.
    def line_key(v):
        n = parse_line(v)
        return (0 if n is None else 1, n if n is not None else 0)
    pair_rows.sort(key=lambda r: (r[0], 0 if r[1] == "first" else 1, line_key(r[2])))
    with open(out_dir / ("%s-findings.csv" % name), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "reading", "line", "type", "severity", "paired", "paired_line", "same_kind"])
        w.writerows(pair_rows)

    print(report_text)


if __name__ == "__main__":
    main()
