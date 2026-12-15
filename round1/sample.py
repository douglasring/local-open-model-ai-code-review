#!/usr/bin/env python3
"""Draw the blind grading sample from the two reviewers' joined findings.

Run from the trial folder (the folder that holds code/, ds/ and glm/):

    python3 sample.py

Read-only on every input. Reads the joined results produced by part 1 (join.py):
  ds/joined.csv, ds/FINDINGS-joined.md, ds/WORKLIST.md
  glm/joined.csv, glm/FINDINGS-joined.md, glm/WORKLIST.md
and the code files they name. Writes only into sample/:
  items/<ITEM>.md    the blind item pages (a page never names a reviewer)
  key.csv            item, pile, reviewer, file, line1, line2  (the unblinding key)
  WORKLIST.md        one "[ ] ITEM" per item, A01..D30
  repeat-files.txt   one path per file to be re-reviewed (up to 50)
  SAMPLE-REPORT.md   what was asked for and what each pile got

Pile A pages show the DeepSeek finding and the nearest GLM finding in the same
file within 5 lines, labeled Finding 1 / Finding 2 (order chosen by the seeded
rng, so the code excerpt is centered on Finding 1); their verdicts are
"real / not real / cannot tell" and "same problem / different problems".

Fixed seed 20261120, so running it again on the same inputs gives the same sample, byte for byte.
"""
import csv, random, re, shutil
from collections import defaultdict
from pathlib import Path
from summarize import read_findings, kind_of   # reuse the parser; never write a second one

SEED = 20261120
REVIEWERS = ("ds", "glm")          # ds = DeepSeek, glm = GLM
SIZES = {"A": 30, "B": 30, "C": 30, "D": 30}
REPEAT_TARGET = 50
FOLDER_LIMIT = 5                   # max files from any one second-level folder in a pile
NEAR = 5                           # "within 5 lines" for the both-flagged pile
MIN_D_LINES = 40                   # a clean file must be at least this long to be worth grading


def norm_path(p):
    """Strip backticks and a leading ./ ; a path not under code/ gets code/ in front."""
    p = p.strip().strip("`")
    if p.startswith("./"):
        p = p[2:]
    if not p.startswith("code/"):
        p = "code/" + p
    return p


def folder_key(path):
    """The first two folders below code/, used for the per-folder cap.

    A path like code/interface/forms/x.py counts under "interface/forms"; a file
    directly inside a top folder, code/interface/x.py, counts under "interface" alone.
    """
    rest = path[len("code/"):] if path.startswith("code/") else path
    parts = rest.split("/")
    dirs = parts[:-1] if len(parts) > 1 else parts
    return "/".join(dirs[:2])


def read_lines(path):
    try:
        return Path(path).read_text(errors="replace").splitlines()
    except OSError:
        return None


def excerpt(lines, line, around=30):
    """The 30 lines each side of a finding, like make-grading.py does."""
    n = max(1, min(int(line or 1), len(lines)))
    lo, hi = max(1, n - around), min(len(lines), n + around)
    return "\n".join("%5d  %s" % (i, lines[i - 1][:300]) for i in range(lo, hi + 1))


def numbered(lines):
    """The whole file with line numbers, as a D page shows it."""
    return "\n".join("%5d  %s" % (i, lines[i - 1][:300]) for i in range(1, len(lines) + 1))


def load_reviewer(name):
    """(findings by file, set of clean files, set of ticked files, set of stuck files) for one reviewer."""
    root = Path(name)
    md = root / "FINDINGS-joined.md"

    # The files the reviewer said had nothing wrong: a "## path: no findings" heading.
    clean = set()
    for raw in md.read_text(errors="replace").splitlines():
        if raw.startswith("## "):
            h = raw[3:].strip()
            if h.endswith(": no findings"):
                clean.add(h[: -len(": no findings")].strip().strip("`"))

    # The findings, from the joined csv (one row per finding; file, line, text, severity, code, why).
    findings = defaultdict(list)
    with open(root / "joined.csv", newline="") as f:
        for r in csv.DictReader(f):
            line = (r.get("line") or "").strip()
            findings[r["file"]].append({
                "line": int(line) if line.isdigit() else 0,
                "type_as_written": r.get("type_as_written", ""),
                "type": r.get("type", ""),
                "severity": r.get("severity", ""),
                "confidence": r.get("confidence", ""),
                "code": r.get("code", ""),
                "why": r.get("why", ""),
            })

    # Cross-check that the reused parser agrees about which files have findings.
    from_csv = set(findings)
    from_md = {r["file"] for r in read_findings(md)}
    if from_csv != from_md:
        raise SystemExit("mismatch between %s/joined.csv and %s/FINDINGS-joined.md" % (name, name))

    # Worklist marks.
    ticked, stuck = set(), set()
    for raw in (root / "WORKLIST.md").read_text(errors="replace").splitlines():
        m = re.match(r"^\[(.)\]\s*(.*)$", raw)
        if m:
            f = norm_path(m.group(2))
            if m.group(1) == "x":
                ticked.add(f)
            elif m.group(1) == "!":
                stuck.add(f)
    return findings, clean, ticked, stuck


def mk(file, line, finding, reviewer):
    return {"file": file, "line": line, "finding": finding, "reviewer": reviewer}


def select(candidates, n, rng, folder_limit):
    """Shuffle with the seeded rng, then take n, never more than folder_limit from one folder.

    A stable base order (sorted) is used so the shuffle is identical on every run.
    """
    order = sorted(candidates, key=lambda c: (c["file"], c["line"], c["reviewer"]))
    rng.shuffle(order)
    chosen, counts = [], {}
    cap = None if folder_limit is None else folder_limit
    for c in order:
        k = folder_key(c["file"])
        if cap is not None and counts.get(k, 0) >= cap:
            continue
        counts[k] = counts.get(k, 0) + 1
        chosen.append(c)
        if len(chosen) >= n:
            break
    return chosen


def finding_page(item):
    """One A/B/C page: the finding as written and the code around the line. Blind, no reviewer."""
    r = item["finding"]
    head = "# %s\n\nFile: %s\nLine: %s\nType (as the reviewer wrote it): %s\n" % (
        item["id"], item["file"], item["line"], r["type_as_written"])
    head += "Severity: %s\nConfidence: %s\n" % (r["severity"], r["confidence"])
    if r["code"]:
        head += "Code the reviewer quoted: `%s`\n" % r["code"]
    if r["why"]:
        head += "The reviewer's reason: %s\n" % r["why"]
    lines = read_lines(item["file"])
    context = excerpt(lines, item["line"]) if lines is not None else "(file could not be read)"
    head += "\n## The file around that line (line numbers on the left)\n\n```\n%s\n```\n\n" % context
    head += "Allowed verdicts: real / not real / cannot tell.\n"
    return head


def clean_page(item):
    """One D page: the file path and its full text with line numbers. Blind."""
    lines = read_lines(item["file"])
    text = numbered(lines) if lines is not None else "(file could not be read)"
    return ("# %s\n\nFile: %s\n\n## The file (line numbers on the left)\n\n```\n%s\n```\n\n"
            "Allowed verdicts: clean / has a problem (line, what).\n") % (item["id"], item["file"], text)


def finding_pair_page(item):
    """One A page: the two nearby findings, labeled Finding 1 / Finding 2. Blind.

    The order was chosen by the seeded rng, so the code excerpt is centered on
    Finding 1 (whichever finding that is). Never names a reviewer.
    """
    head = "# %s\n\nFile: %s\n" % (item["id"], item["file"])
    for label, r, ln in (("Finding 1", item["finding1"], item["line1"]),
                         ("Finding 2", item["finding2"], item["line2"])):
        head += "%s (line %s)\n" % (label, ln)
        head += "Type (as the reviewer wrote it): %s\n" % r["type_as_written"]
        head += "Severity: %s\nConfidence: %s\n" % (r["severity"], r["confidence"])
        if r["code"]:
            head += "Code the reviewer quoted: `%s`\n" % r["code"]
        if r["why"]:
            head += "The reviewer's reason: %s\n" % r["why"]
    lines = read_lines(item["file"])
    context = excerpt(lines, item["line1"]) if lines is not None else "(file could not be read)"
    head += ("\n## The file around line %s (line numbers on the left)\n\n```\n%s\n```\n\n"
             % (item["line1"], context))
    head += ("Allowed verdicts: real / not real / cannot tell, and "
             "same problem / different problems.\n")
    return head


def main():
    # Always start from a clean slate: drop any previous sample/ so no old pages remain.
    shutil.rmtree("sample", ignore_errors=True)
    rng = random.Random(SEED)
    ds = load_reviewer("ds")
    glm = load_reviewer("glm")
    ds_find, ds_clean, ds_ticked, _ = ds
    glm_find, glm_clean, glm_ticked, _ = glm

    glines_by_file = {f: [r["line"] for r in rows] for f, rows in glm_find.items()}
    dlines_by_file = {f: [r["line"] for r in rows] for f, rows in ds_find.items()}

    def near(any_line, lines):
        return any(abs(any_line - ln) <= NEAR for ln in lines)

    def nearest(any_line, lines):
        """The nearest of lines to any_line, but only if it's within NEAR lines."""
        cands = [ln for ln in lines if abs(any_line - ln) <= NEAR]
        return min(cands, key=lambda ln: abs(any_line - ln)) if cands else None

    def pair_mk(file, line1, finding1, reviewer1, line2, finding2, reviewer2):
        # line/reviewer keep the .line/.reviewer fields that select() sorts on.
        return {"file": file, "line": line1, "reviewer": reviewer1,
                "line1": line1, "finding1": finding1, "reviewer1": reviewer1,
                "line2": line2, "finding2": finding2, "reviewer2": reviewer2}

    # A: both flagged, in the same file, lines no more than 5 apart.
    # Each page carries the DeepSeek finding and the nearest GLM finding in that
    # file within 5 lines; the Finding 1 / Finding 2 order is set below by the rng.
    a = []
    for f, rows in ds_find.items():
        for r in rows:
            gline = nearest(r["line"], glines_by_file.get(f, []))
            if gline is not None:
                g = next(g for g in glm_find[f] if g["line"] == gline)
                a.append(pair_mk(f, r["line"], r, "ds", gline, g, "glm"))
    # B: DeepSeek only - no GLM finding in that file within 5 lines.
    b = []
    for f, rows in ds_find.items():
        for r in rows:
            if not near(r["line"], glines_by_file.get(f, [])):
                b.append(mk(f, r["line"], r, "ds"))
    # C: GLM only - no DeepSeek finding in that file within 5 lines.
    c = []
    for f, rows in glm_find.items():
        for r in rows:
            if not near(r["line"], dlines_by_file.get(f, [])):
                c.append(mk(f, r["line"], r, "glm"))
    # D: both called clean, at least 40 lines, folder cap.
    d = []
    for f in sorted(ds_clean & glm_clean & ds_ticked & glm_ticked):
        if read_lines(f) is not None and len(read_lines(f)) >= MIN_D_LINES:
            d.append(mk(f, "", None, "both"))
    # Repeat: ticked by both, folder cap.
    rep = []
    for f in sorted(ds_ticked & glm_ticked):
        if read_lines(f) is not None:
            rep.append(mk(f, "", None, ""))

    piles = [
        ("A", select(a, SIZES["A"], rng, None), "both flagged"),
        ("B", select(b, SIZES["B"], rng, None), "DeepSeek only"),
        ("C", select(c, SIZES["C"], rng, None), "GLM only"),
        ("D", select(d, SIZES["D"], rng, FOLDER_LIMIT), "both called clean"),
    ]
    repeat = select(rep, REPEAT_TARGET, rng, FOLDER_LIMIT)

    # Assign ids A01.. and write item pages.
    items = []
    for pile, cands, _ in piles:
        for i, c in enumerate(cands, 1):
            # For pile A, let the seeded rng decide which finding is Finding 1;
            # the code excerpt is centered on that finding.
            if pile == "A" and rng.random() < 0.5:
                c = dict(c, finding1=c["finding2"], finding2=c["finding1"],
                         line1=c["line2"], line2=c["line1"],
                         reviewer1=c["reviewer2"], reviewer2=c["reviewer1"],
                         line=c["line2"], reviewer=c["reviewer2"])
            items.append(dict(c, id="%s%02d" % (pile, i), pile=pile))

    out = Path("sample")
    items_dir = out / "items"
    items_dir.mkdir(parents=True, exist_ok=True)
    for it in items:
        if it["pile"] == "A":
            body = finding_pair_page(it)
        elif it["pile"] in ("B", "C"):
            body = finding_page(it)
        else:
            body = clean_page(it)
        (items_dir / (it["id"] + ".md")).write_text(body)

    # key.csv: the unblinding key. For pile A, "reviewer" is the reviewer behind
    # Finding 1 and both line numbers are recorded (line1, line2).
    with open(out / "key.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item", "pile", "reviewer", "file", "line1", "line2"])
        for it in items:
            if it["pile"] == "A":
                w.writerow([it["id"], it["pile"], it["reviewer1"], it["file"],
                            it["line1"], it["line2"]])
            else:
                w.writerow([it["id"], it["pile"], it["reviewer"], it["file"],
                            it["line"], ""])

    # WORKLIST.md: one [ ] per item, A01..D30.
    (out / "WORKLIST.md").write_text("".join("[ ] %s\n" % it["id"] for it in items))

    # repeat-files.txt: one path per line.
    with open(out / "repeat-files.txt", "w") as f:
        f.write("".join(c["file"] + "\n" for c in repeat))

    # Report.
    report = ["# Sample report", "",
              "- Seed: %d" % SEED, ""]
    got = {}
    for pile, cands, label in piles:
        wanted, n = SIZES[pile], len(cands)
        got[pile] = n
        report.append("- Pile %s (%s): wanted %d, got %d" % (pile, label, wanted, n))
    report.append("- Repeat files: wanted %d, got %d" % (REPEAT_TARGET, len(repeat)))
    report.append("- Total item pages: %d" % len(items))
    report.append("")
    for pile, cands, label in piles:
        if len(cands) < SIZES[pile]:
            report.append("Pile %s had only %d candidate%s; took them all (wanted %d)."
                          % (pile, len(cands), "" if len(cands) == 1 else "s", SIZES[pile]))
    if len(repeat) < REPEAT_TARGET:
        report.append("Repeat had only %d file%s; took them all (wanted %d)."
                      % (len(repeat), "" if len(repeat) == 1 else "s", REPEAT_TARGET))
    (out / "SAMPLE-REPORT.md").write_text("\n".join(report) + "\n")
    print("\n".join(report))


if __name__ == "__main__":
    main()
