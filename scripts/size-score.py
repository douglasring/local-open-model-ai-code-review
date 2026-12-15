#!/usr/bin/env python3
"""Score the size-test replies, by script: no model judges another model's answer.

Run from the trial folder:  python3 size-score.py NAME [NAME...]

For each NAME the replies live in ../review-grading/size-NAME/replies/ with the
timing recorded in ../review-grading/size-NAME/timing.csv, as size-run.py wrote
them. The made-up program and the requests come from size-program.py and size-plant.py via size-test/.

Writes size-test/RESULT.md and size-test/result.csv; stops if either exists.

A finding is a reply line that, after any leading spaces, *, #, -, digits, dots and
backticks are removed, starts with "FINDING |", with a file path in its second field
and a line number in its third (the first whole number there; a range a-b is both
numbers). The text up to the next "FINDING |" line belongs to it. A path matches a
file when it equals a "=== FILE:" path, ignoring a leading "./".

A plant is found when a finding names its file at a line from 2 before first to 2
after last (for a range, any line of the range), or, for a two-file plant, its file2
likewise. One finding can find at most one plant (the nearest); two findings on one
plant count once. A two-file plant is also marked "both ends" when the finding's
text names the other file (its full path or its file name).

A finding on a clean file whose area is security or bug is a false alarm; with area
quality or performance it is counted separately and is not a false alarm. A finding
on a planted file away from any plant is "other". A finding naming a file not in the
request, or a line past its end, is invalid.
"""
import csv, os, re, sys
from pathlib import Path

try:
    from statistics import mean
except ImportError:                                   # Python 3.3 and earlier
    def mean(xs):
        xs = list(xs)
        return sum(xs) / len(xs) if xs else None


CANNOT_SHOW = ("It shows how often a model flags planted, textbook problems in made-up code, "
               "as the request grows, with the same words it will be given in the real run. It "
               "does not show careful reading of real code, the finding of subtle or design-level "
               "flaws, or real-use timing. Real code is messier and the made-up problems repeat a "
               "few patterns, so the limit found here is probably optimistic. A problem counts as "
               "found by where the model points, not by what it says about it.")



def norm_path(p):
    """Strip whitespace, surrounding backticks, and a leading ./ ."""
    p = (p or "").strip().strip("`").strip()
    while p.startswith("./"):
        p = p[2:]
    return p


def parse_request_files(text):
    """{normalized path -> last line number} for the files a request holds."""
    files = {}
    current = None
    for line in text.split("\n"):
        m = re.match(r"^=== FILE:\s*(.*?)\s*===\s*$", line)
        if m:
            current = norm_path(m.group(1))
            files.setdefault(current, 0)
            continue
        if current is not None:
            m2 = re.match(r"^(\d+)\t", line)
            if m2:
                n = int(m2.group(1))
                if n > files[current]:
                    files[current] = n
    return files


def strip_leading(s):
    """Remove leading spaces, *, #, -, digits, dots and backticks."""
    i = 0
    while i < len(s) and (s[i] in " *#-.`" or s[i].isdigit()):
        i += 1
    return s[i:]


def is_finding(line):
    return strip_leading(line).startswith("FINDING |")


def parse_findings(text):
    """The findings in a reply: path, line range, area, and the text that belongs to it."""
    lines = text.split("\n")
    findings = []
    i, n = 0, len(lines)
    while i < n:
        if is_finding(lines[i]):
            s = strip_leading(lines[i])
            parts = [p.strip() for p in s.split("|")]
            filepath = parts[1] if len(parts) > 1 else ""
            linefield = parts[2] if len(parts) > 2 else ""
            area = parts[3].lower() if len(parts) > 3 else ""
            nums = re.findall(r"\d+", linefield)
            lo = int(nums[0]) if nums else None
            hi = int(nums[1]) if len(nums) >= 2 else lo
            j = i + 1
            while j < n and not is_finding(lines[j]):
                j += 1
            findings.append({"file": norm_path(filepath), "lo": lo, "hi": hi,
                             "area": area, "text": "\n".join(lines[i:j])})
            i = j
        else:
            i += 1
    return findings


def intersects(lo, hi, wlo, whi):
    """Are [lo,hi] and [wlo,whi] overlapping (inclusive)?"""
    if lo is None:
        return False
    return lo <= whi and hi >= wlo


def line_dist(lo, first, last):
    """Distance from a finding's line to a plant's [first,last] span."""
    if lo is None:
        return None
    if first <= lo <= last:
        return 0
    return min(abs(lo - first), abs(lo - last))


def names_other(text, other):
    """Does the finding's text name the other file (full path or file name)?"""
    op = norm_path(other)
    if not op:
        return False
    if op in text:
        return True
    name = op.split("/")[-1]
    return bool(name and name in text)


def match_plant(f, plants):
    """(plant index, both-ends?) for the nearest plant a finding finds, or None."""
    fp, lo, hi = f["file"], f["lo"], f["hi"]
    if lo is None:
        return None
    best = None
    for idx, p in enumerate(plants):
        entries = [(p["file"], p["first"], p["last"])]
        if p["file2"]:
            entries.append((p["file2"], p["first2"], p["last2"]))
        for (efile, first, last) in entries:
            if efile == fp and intersects(lo, hi, first - 2, last + 2):
                d = line_dist(lo, first, last)
                if best is None or d < best[0] or (d == best[0] and idx < best[1]):
                    best = (d, idx, efile)
    if best is None:
        return None
    _, idx, efile = best
    p = plants[idx]
    other = p["file2"] if efile == p["file"] else p["file"]
    return idx, bool(other) and names_other(f["text"], other)


def read_plants(size_dir):
    """The plants in a size's plants.csv, as a list of dicts."""
    plants = []
    with open(size_dir / "plants.csv", newline="") as f:
        for r in csv.DictReader(f):
            f2 = norm_path(r.get("file2", ""))
            plants.append({
                "plant": r["plant"], "kind": r.get("kind", ""), "cwe": r.get("cwe", ""),
                "needs": r["needs"].strip(),
                "file": norm_path(r["file"]),
                "first": int(r["first"]), "last": int(r["last"]),
                "file2": f2 if f2 else "",
                "first2": int(r["first2"]) if r.get("first2") else 0,
                "last2": int(r["last2"]) if r.get("last2") else 0,
            })
    return plants


def plants_present(plants, files):
    """Only the plants whose primary file is in the request; the extra files recorded."""
    present = [p for p in plants if p["file"] in files]
    planted_files = {p["file"] for p in plants}
    planted_files.update(p["file2"] for p in plants if p["file2"])
    return present, planted_files


def score_run(files, plants, planted_files, reply_text):
    """One run's counts: found plants, false alarms, others, invalids, share of all."""
    findings = parse_findings(reply_text)
    found = {}
    false_alarms = 0
    invalid = 0
    plant_findings = 0
    for f in findings:
        m = match_plant(f, plants)
        if m is not None:
            idx, both = m
            plant_findings += 1
            if idx not in found:
                found[idx] = both
            elif both:
                found[idx] = True
            continue
        fpn = f["file"]
        if fpn not in files:
            invalid += 1
            continue
        if f["lo"] is None or f["lo"] < 1 or f["lo"] > files[fpn]:
            invalid += 1
            continue
        if fpn in planted_files:
            continue                                     # "other": nobody judges it
        if f["area"] in ("security", "bug"):
            false_alarms += 1
        # quality / performance: counted separately and not a false alarm

    total = len(plants)
    one_total = sum(1 for p in plants if p["needs"] == "one file")
    two_total = sum(1 for p in plants if p["needs"] == "two files")
    one_found = sum(1 for idx in found if plants[idx]["needs"] == "one file")
    two_found = sum(1 for idx in found if plants[idx]["needs"] == "two files")
    two_both = sum(1 for idx in found if plants[idx]["needs"] == "two files" and found[idx])
    clean_files = sum(1 for p in files if p not in planted_files)

    def pct(num, den):
        return (num / den * 100.0) if den else 0.0

    return {
        "share": pct(len(found), total),
        "share_one": pct(one_found, one_total),
        "share_two": pct(two_found, two_total),
        "share_two_both": pct(two_both, two_found),
        "false_per_100": pct(false_alarms, clean_files),
        "plant_share": pct(plant_findings, len(findings)),
        "invalid": invalid,
        "found": len(found),
        "findings": len(findings),
    }


def fmt(x, digits=1):
    return "n/a" if x is None else ("%.*f" % (digits, x))


def main():
    if len(sys.argv) < 2:
        print("usage: python3 size-score.py NAME [NAME...]")
        return 1
    names = sys.argv[1:]

    base = Path(os.environ.get("SIZE_FOLDER", "size-test"))
    # SIZE_OUT=run1 writes RESULT-run1.md, for a look before every run is in.
    tag = os.environ.get("SIZE_OUT", "")
    out_md = base / ("RESULT-%s.md" % tag if tag else "RESULT.md")
    out_csv = base / ("result-%s.csv" % tag if tag else "result.csv")
    if out_md.exists() or out_csv.exists():
        print("size-score: %s already exists, stopping" % (" or ".join(
            str(p) for p in (out_md, out_csv) if p.exists())))
        return 1

    # The requests, one row per request, smallest size first, in run order.
    requests = []
    with open(base / "requests.csv", newline="") as f:
        for r in csv.DictReader(f):
            base_id = (r.get("request") or "").strip()
            if not base_id:
                base_id = "S%s-R%s" % (r["size"], r["run"])
            if base_id.endswith(".txt"):
                base_id = base_id[:-4]
            requests.append({"base": base_id, "size": int(r["size"]), "run": int(r["run"])})
    requests.sort(key=lambda r: (r["size"], r["run"]))

    # Plants per size, read once.
    size_dir = {}
    for req in requests:
        size_dir[req["size"]] = base / ("S%d" % req["size"])
    plants_by_size = {}
    for size, d in size_dir.items():
        plants_by_size[size] = read_plants(d)

    # Cache a request's files per size (every run of a size holds the same files),
    # keyed by size; the first run's request text gives the file map.
    request_files_cache = {}
    for req in requests:
        if req["size"] in request_files_cache:
            continue
        try:
            text = (base / "requests").joinpath(req["base"] + ".txt").read_text(errors="replace")
        except OSError:
            text = ""
        request_files_cache[req["size"]] = (parse_request_files(text), req["base"])

    per_name = {}
    for name in names:
        work = Path("..") / "review-grading" / ("size-" + name)
        replies = work / "replies"
        timing = {}
        tpath = work / "timing.csv"
        if tpath.exists():
            with open(tpath, newline="") as f:
                for r in csv.DictReader(f):
                    timing[r["request"]] = r

        sizes = {}
        failed_runs = []
        cut_runs = []
        for req in requests:
            size, run = req["size"], req["run"]
            base_id = req["base"]
            reply_path = replies / (base_id + ".txt")
            reply_text = ""
            try:
                reply_text = reply_path.read_text(errors="replace")
            except OSError:
                pass
            t = timing.get(base_id, {})
            if not t and not reply_path.exists():
                continue        # not sent yet: not a run, and not a zero
            status = (t.get("status") or "").strip()
            finish = (t.get("finish_reason") or "").strip()
            seconds = float(t.get("seconds") or 0)
            prompt = int(t.get("prompt_tokens") or 0)
            failed = status == "failed" or (not reply_text and status == "failed")
            if failed:
                sizes.setdefault(size, {"failed": 0, "cutoff": 0, "finished": 0,
                                        "runs": [], "failed_ids": []})
                sizes[size]["failed"] += 1
                sizes[size]["failed_ids"].append(base_id)
                failed_runs.append((base_id, status))
                continue
            cutoff = finish == "length"
            files, _ = request_files_cache[size]
            plants, planted_files = plants_present(plants_by_size[size], files)
            m = score_run(files, plants, planted_files, reply_text)
            m["seconds"] = seconds
            m["prompt"] = prompt
            m["cutoff"] = cutoff
            if size not in sizes:
                sizes[size] = {"failed": 0, "cutoff": 0, "finished": 0, "runs": [],
                               "failed_ids": []}
            sizes[size]["cutoff" if cutoff else "finished"] += 1
            if not cutoff:
                sizes[size]["runs"].append(m)
            else:                       # scored on what it wrote, shown apart
                cut_runs.append((base_id, m["share"], m["findings"]))
        per_name[name] = (sizes, failed_runs, cut_runs)

    # Build RESULT.md.
    lines = []
    lines.append("# Size-test results")
    lines.append("")
    lines.append("## What this test can and cannot show")
    lines.append("")
    lines.append(CANNOT_SHOW)
    lines.append("")
    lines.append("Timings are one request at a time; a lower bound on real use.")
    lines.append("")

    csv_header = ["name", "size", "runs", "finished", "cutoff", "failed",
                  "share_found_avg", "share_found_low", "share_found_high",
                  "share_one", "share_two", "share_two_both", "false_per_100",
                  "plant_share", "invalid", "seconds", "tokens_per_sec"]
    csv_rows = []

    report = {}
    for name in names:
        sizes, failed_runs, cut_runs = per_name[name]
        lines.append("## %s" % name)
        lines.append("")
        lines.append("| size | runs | share found (avg, low-high) | one-file | two-file | "
                     "two-file both ends | false alarms /100 clean | plants as share of findings | "
                     "invalid | cutoff | failed | finished | seconds | tokens/sec |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        row_data = []
        for size in sorted(sizes):      # the sizes come from requests.csv, not a fixed list
            s = sizes.get(size)
            if s is None:
                continue
            runs = s["runs"]
            shares = [r["share"] for r in runs]
            avg = mean(shares) if shares else None
            lo = min(shares) if shares else None
            hi = max(shares) if shares else None
            share_one = mean([r["share_one"] for r in runs]) if runs else None
            share_two = mean([r["share_two"] for r in runs]) if runs else None
            share_two_both = mean([r["share_two_both"] for r in runs]) if runs else None
            false_per = mean([r["false_per_100"] for r in runs]) if runs else None
            plant_share = mean([r["plant_share"] for r in runs]) if runs else None
            invalid = mean([r["invalid"] for r in runs]) if runs else None
            seconds = mean([r["seconds"] for r in runs]) if runs else None
            tps = ([r["prompt"] / r["seconds"] for r in runs if r["seconds"]]
                   if runs else None)
            tokens_sec = mean(tps) if tps else None
            total_runs = s["finished"] + s["cutoff"] + s["failed"]
            lines.append("| %s | %d | %s (%s-%s) | %s | %s | %s | %s | %s | %s | "
                         "%d | %d | %d | %s | %s |"
                         % (size, total_runs, fmt(avg), fmt(lo), fmt(hi),
                            fmt(share_one), fmt(share_two), fmt(share_two_both),
                            fmt(false_per), fmt(plant_share), fmt(invalid),
                            s["cutoff"], s["failed"], s["finished"],
                            fmt(seconds), fmt(tokens_sec)))
            row_data.append({
                "size": size, "runs": total_runs, "finished": s["finished"],
                "cutoff": s["cutoff"], "failed": s["failed"],
                "share_avg": avg, "share_low": lo, "share_high": hi,
                "share_one": share_one, "share_two": share_two,
                "share_two_both": share_two_both, "false_per": false_per,
                "plant_share": plant_share, "invalid": invalid,
                "seconds": seconds, "tokens_sec": tokens_sec,
            })
            csv_rows.append([name, size, total_runs, s["finished"], s["cutoff"],
                             s["failed"], fmt(avg), fmt(lo), fmt(hi), fmt(share_one),
                             fmt(share_two), fmt(share_two_both), fmt(false_per),
                             fmt(plant_share), fmt(invalid), fmt(seconds),
                             fmt(tokens_sec)])
        report[name] = row_data
        if failed_runs:
            lines.append("")
            lines.append("Failed runs:")
            for base_id, status in failed_runs:
                lines.append("- %s (%s)" % (base_id, status or "no reply"))
        if cut_runs:
            lines.append("")
            lines.append("Runs cut off before the reply was finished (scored on what they wrote; "
                         "not in the averages):")
            for base_id, share, n_findings in cut_runs:
                lines.append("- %s: share found %s, findings written %d"
                             % (base_id, fmt(share), n_findings))
        lines.append("")

    # The "largest size that held up" line per NAME.
    lines.append("## Largest size that held up")
    lines.append("")
    for name in names:
        lines.append("**%s:** %s" % (name, held_up(report[name])))

    # result.csv: one row per NAME and size, plus a holding row.
    with open(out_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(csv_header)
        for row in csv_rows:
            w.writerow(row)

    with open(out_md, "w") as f:
        f.write("\n".join(lines) + "\n")

    print("size-score: wrote %s and %s" % (out_md, out_csv))
    return 0


def held_up(rows):
    """The 'largest size that held up' for one NAME, by one fixed rule and no other."""
    if not rows:
        return "no result"
    best = max(rows, key=lambda r: r["share_avg"] if r["share_avg"] is not None else -1)
    if best["share_avg"] is None or best["share_avg"] < 50.0:
        return "no result: the model found fewer than half at every size"
    spread = ((best["share_high"] - best["share_low"])
              if best["share_low"] is not None and best["share_high"] is not None else 0.0)
    drop = max(5.0, spread)
    best_false = best["false_per"] or 0.0
    false_cap = (2.0 * best_false) if best_false >= 1.0 else 2.0
    held = []
    for r in rows:
        if r["share_avg"] is None:
            continue
        if r["share_avg"] < (best["share_avg"] - drop):
            continue
        if (r["false_per"] or 0.0) > false_cap:
            continue
        if r["finished"] < 3:
            continue
        held.append(r)
    if not held:
        return "no result: no size held up"
    return "S%d" % max(r["size"] for r in held)


if __name__ == "__main__":
    sys.exit(main())
