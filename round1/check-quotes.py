#!/usr/bin/env python3
"""Check that every finding quotes real code.

Why: each finding gives a file, a line number and a code: quote. Before anyone grades
whether a finding is right, we check something simpler that needs no judgment: is the
quoted code really in that file, near that line? A finding that quotes code which is
not there was made up.

Run from the trial folder:  python3 check-quotes.py FOLDER
Read-only on every input; writes only quotes/FOLDER-REPORT.md and quotes/FOLDER-quotes.csv.
Running again with the same inputs gives the same outputs, byte for byte.
"""
import csv, re, sys
from collections import Counter
from pathlib import Path
from join import norm_path

NEAR = 5
MIN_PART = 8
SEVERITIES = ("high", "medium", "low")

# One result per finding, reported in this order (results with a count of 0 are left out).
RESULT_ORDER = ["file missing", "no quote", "quote too short",
                "found in file, no line given", "found in file, line past end",
                "found near line", "found elsewhere in file", "not found"]


def squeeze(s):
    """Every whitespace character removed."""
    return re.sub(r"\s", "", s)


def prepare_parts(code):
    """The squeezed parts of a quote, split at '...' or '…', keeping parts >= MIN_PART.

    Returns the squeezed parts; an empty list means the quote is too short.
    """
    code = code.strip().strip("`").strip()
    out = []
    for p in re.split(r"\.\.\.|…", code):
        sp = squeeze(p)
        if len(sp) >= MIN_PART:
            out.append(sp)
    return out


def line_number(line_str):
    """The line as an int, or None if it is not a whole number."""
    ls = line_str.strip()
    return int(ls) if re.fullmatch(r"\d+", ls) else None


def found_in(squeezed_stretch, parts):
    """True if every remaining part appears in the squeezed stretch."""
    return all(p in squeezed_stretch for p in parts)


def pct(count, total):
    return "%.1f" % (100.0 * count / total) if total else "0.0"


def main():
    folder = sys.argv[1]
    joined = Path(folder) / "joined.csv"
    if not joined.exists():
        print("no joined.csv in %s; nothing to check" % folder)
        return

    rows = list(csv.DictReader(open(joined, newline="")))
    file_cache = {}          # normalized path -> list of lines, or None if missing

    def lines_of(path):
        if path not in file_cache:
            p = Path(path)
            if p.is_file():
                try:
                    file_cache[path] = p.read_text(errors="replace").splitlines()
                except OSError:
                    file_cache[path] = None
            else:
                file_cache[path] = None
        return file_cache[path]

    results = []             # (file, line, type, severity, result, quote) in joined.csv order
    for r in rows:
        path = norm_path(r["file"])
        code = r["code"]
        lines = lines_of(path)
        if lines is None:
            result = "file missing"
        elif not code.strip():
            result = "no quote"
        else:
            parts = prepare_parts(code)
            if not parts:
                result = "quote too short"
            else:
                whole = squeeze("".join(lines))
                num_lines = len(lines)
                n = line_number(r["line"])
                if n is None:
                    result = "found in file, no line given" if found_in(whole, parts) else "not found"
                elif n > num_lines:
                    result = "found in file, line past end" if found_in(whole, parts) else "not found"
                else:
                    lo = max(1, n - NEAR)
                    hi = min(num_lines, n + NEAR)
                    window = squeeze("".join(lines[lo - 1:hi]))
                    if found_in(window, parts):
                        result = "found near line"
                    elif found_in(whole, parts):
                        result = "found elsewhere in file"
                    else:
                        result = "not found"
        sev = r["severity"].strip().lower()
        sev = sev if sev in SEVERITIES else "not stated"
        results.append((r["file"], r["line"], r["type"], sev, result, code))

    total = len(results)
    res_counts = Counter(r[4] for r in results)
    sev_order = ("high", "medium", "low", "not stated")
    sev_counts = {s: Counter(r[4] for r in results if r[3] == s) for s in sev_order}

    out = ["# Check-quotes report (%s)" % folder, "",
           "- NEAR: %d" % NEAR,
           "- MIN_PART: %d" % MIN_PART,
           "- Findings: %d" % total, ""]
    for res in RESULT_ORDER:
        c = res_counts.get(res, 0)
        if c:
            out.append("- %s: %d (%s%%)" % (res, c, pct(c, total)))
    for s in sev_order:
        if sev_counts[s].total() == 0:
            continue
        out += ["", "## By severity: %s" % s]
        for res in RESULT_ORDER:
            c = sev_counts[s].get(res, 0)
            if c:
                out.append("- %s: %d (%s%%)" % (res, c, pct(c, sev_counts[s].total())))
    report_text = "\n".join(out) + "\n"

    quotes_dir = Path("quotes")
    quotes_dir.mkdir(exist_ok=True)
    (quotes_dir / ("%s-REPORT.md" % folder)).write_text(report_text)
    with open(quotes_dir / ("%s-quotes.csv" % folder), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["file", "line", "type", "severity", "result", "quote"])
        w.writeheader()
        for file_, line, typ, sev, result, code in results:
            w.writerow({"file": file_, "line": line, "type": typ,
                        "severity": sev, "result": result, "quote": code})

    print(report_text.rstrip("\n"))


if __name__ == "__main__":
    main()
