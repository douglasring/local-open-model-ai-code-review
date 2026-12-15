#!/usr/bin/env python3
"""Turn a reviewer's FINDINGS.md into numbers: SUMMARY.md (to read) and findings.csv (for a spreadsheet).

Run from the trial folder:  python3 summarize.py ds
Read-only on FINDINGS.md and WORKLIST.md; safe to run while the review is still going.
"""
import csv, re, sys
from collections import Counter
from pathlib import Path

KINDS = [  # first match wins; the reviewer words the same problem many ways
    ("SQL injection", r"sql|into query|order by"),
    ("Cross-site scripting (XSS)", r"xss|cross.site.script|unescaped|escap"),
    ("Forged request (CSRF)", r"csrf|forg|state change on get"),
    ("Missing sign-in or permission check", r"auth|acl|permission|access control|privilege|login|session|idor|direct object"),
    ("File path, include, upload or download", r"path|travers|includ|upload|download|file"),
    ("Secret in the code or exposed", r"secret|password|credential|hard.?coded|api key|token expos"),
    ("Command or code execution", r"command|exec|eval|shell|system\("),
    ("Unsafe unserialize", r"serializ"),
    ("Other injection (headers, variables)", r"injection|register.globals|mass assign|open redirect|redirect"),
    ("Correctness or logic bug, not security", r"logic|correctness|undefined|incorrect|truthiness|typo|dead code|resource leak"),
    ("Information exposure", r"disclos|exposure|leak|verbose error|tls|certificate"),
    ("Input used without checking", r"without validation|unvalidated|validation|filter"),
]
LEVELS = ("high", "medium", "low")

def kind_of(text):
    low = text.lower()
    for name, pat in KINDS:
        if re.search(pat, low):
            return name
    return "Other"

def level_in(text):
    low = text.lower()
    return next((l for l in LEVELS if re.search(r"\b%s\b" % l, low)), "not stated")

def read_findings(path):
    rows, file_now, row = [], "", None
    for raw in path.read_text(errors="replace").splitlines():
        line = raw.strip()
        if line.startswith("## "):
            file_now = line[3:].split(": no findings")[0].strip().strip("`")
            row = None
        elif re.match(r"^-\s*lines?\s*\d", line, re.I):
            parts = [p.strip() for p in line.lstrip("- ").split("|")]
            num = re.search(r"\d+", parts[0])
            conf = next((p for p in parts if "confidence" in p.lower()), "")
            sev = next((p for p in parts[2:] if "confidence" not in p.lower()), "") if len(parts) > 2 else ""
            what = parts[1] if len(parts) > 1 else ""
            row = {"file": file_now, "line": num.group() if num else "", "type_as_written": what,
                   "type": kind_of(what), "severity": level_in(sev), "confidence": level_in(conf),
                   "code": "", "why": ""}
            rows.append(row)
        elif row is not None and line.lower().startswith("code:"):
            row["code"] = line[5:].strip().strip("`")
        elif row is not None and line.lower().startswith("why:"):
            row["why"] = line[4:].strip()
    return rows

def table(title, counter, order=None):
    out = ["", "## " + title, ""]
    keys = order or [k for k, _ in counter.most_common()]
    out += ["- %s: %d" % (k, counter[k]) for k in keys if counter.get(k)]
    return out

def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    rows = read_findings(folder / "FINDINGS.md")
    marks = Counter(l[:3] for l in (folder / "WORKLIST.md").read_text().splitlines() if l.startswith("["))
    with_findings = len({r["file"] for r in rows})
    out = ["# Review summary (%s)" % folder.name, "",
           "- Files on the list: %d" % sum(marks.values()),
           "- Reviewed: %d, skipped as stuck: %d, not reached yet: %d" % (marks["[x]"], marks["[!]"], marks["[ ]"] + marks["[~]"]),
           "- Findings: %d, in %d files" % (len(rows), with_findings)]
    out += table("By seriousness", Counter(r["severity"] for r in rows), list(LEVELS) + ["not stated"])
    out += table("By how sure the reviewer was", Counter(r["confidence"] for r in rows), list(LEVELS) + ["not stated"])
    out += table("By kind of problem", Counter(r["type"] for r in rows))
    top = [r for r in rows if r["severity"] == "high" and r["confidence"] == "high"]
    out += ["", "## Serious and sure (high, confidence high): %d" % len(top), ""]
    out += table("Kinds among those", Counter(r["type"] for r in top))[3:]
    out += ["", "## The 25 files with the most serious-and-sure findings", ""]
    out += ["- %s: %d" % kv for kv in Counter(r["file"] for r in top).most_common(25)]
    (folder / "SUMMARY.md").write_text("\n".join(out) + "\n")
    with open(folder / "findings.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["file"])
        w.writeheader(); w.writerows(rows)
    print("\n".join(out[:40]))
    print("\nWrote %s and %s" % (folder / "SUMMARY.md", folder / "findings.csv"))

if __name__ == "__main__":
    main()
