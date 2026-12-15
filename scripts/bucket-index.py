#!/usr/bin/env python3
"""Read every saved answer of one or more runs into one table, and check the quotes.

    python3 bucket-index.py NAME [NAME...]
    python3 bucket-index.py NAME [NAME...] ASKNAME=groups/asks-pass1.csv [...]

A name written NAME=LIST is a run that was sent from another bucket list (the
follow-up buckets): its answers are read against that list, because its bucket
numbers mean something else there. Its rows carry its own run name, so nothing
that reads the index by run name mixes it with the main runs.

Run from the trial folder. Standard library only. It reads; it sends nothing and
changes nothing in a run folder. It has no judgment in it and nothing in it names
any program.

Reads, for each NAME: ../review-grading/run-NAME/replies/*.txt and jobs.csv; and
groups/buckets.csv, and the code folder (RUN_CODE, default "code") for the quote
check. Writes ../review-grading/index.sqlite, rebuilt from the answer files every
time (the answer files are the record; the index is only a view of them).

One row per reported problem. An answer's problems each begin with a line
    FINDING | file path | line number | area | severity | confidence
What is recorded for each:
- the header fields as written, and whether the header had the six parts and
  the allowed words;
- the file it names, matched to a file of that answer's bucket (the same path, or
  the only bucket file whose path ends with "/" and the text); and that file's
  role in the bucket;
- the first and last number in the line field;
- the quote check: the code the answer quotes is the lines inside the first
  ``` block of the finding if it has one, otherwise the first line after the
  header. Each quoted line of at least 8 characters (spaces squeezed, a leading
  line number dropped) is looked for inside a line of the named file.
  quote = all / some / none of the quoted lines found, or "no code", "no file".
  near = yes when a found line is within 5 lines of the stated line numbers.
"""
import csv
import os
import re
import sqlite3
import sys

CODE = os.environ.get("RUN_CODE", "code")
GRADING = os.path.join("..", "review-grading")
AREAS = {"security", "bug", "quality", "performance"}
LEVELS = {"high", "medium", "low"}
JOB_RE = re.compile(r"^B(\d+)-P(\d+)-R(\d+)\.txt$")
NUM_PREFIX = re.compile(r"^\s*\d+(\s*[\t:|]\s*|\s+)")


def squeeze(s):
    return " ".join(s.split())


def file_lines(path, cache={}):
    if path not in cache:
        try:
            with open(os.path.join(CODE, path), encoding="utf-8", errors="replace") as f:
                text = f.read().replace("\r\n", "\n").replace("\r", "\n")
            rows = text.split("\n")
            if rows and rows[-1] == "":
                rows.pop()
            cache[path] = [squeeze(r) for r in rows]
        except OSError:
            cache[path] = None
    return cache[path]


def resolve(text, files):
    hits = [f for f in files if f == text or f.endswith("/" + text)]
    return hits[0] if len(hits) == 1 else ""


def quoted_lines(body):
    """The code the finding quotes: the first ``` block, else the first line."""
    inside, out, seen_fence = False, [], False
    for line in body:
        if line.strip().startswith("```"):
            if inside:
                break
            inside, seen_fence = True, True
            continue
        if inside:
            out.append(line)
    if not seen_fence:
        out = [l for l in body if l.strip()][:1]
    return out


def check_quote(path, body, lo, hi):
    if not path:
        return "no file", None
    lines = file_lines(path)
    if lines is None:
        return "no file", None
    cands = []
    for raw in quoted_lines(body):
        q = squeeze(raw)
        if len(q.replace(" ", "")) >= 8:
            cands.append((q, squeeze(NUM_PREFIX.sub("", raw))))
    if not cands:
        return "no code", None
    found, near = 0, False
    for q, alt in cands:
        where = [i for i, l in enumerate(lines, 1) if q in l or (alt and len(alt) >= 8 and alt in l)]
        if where:
            found += 1
            if lo is not None and any(lo - 5 <= i <= hi + 5 for i in where):
                near = True
    quote = "all" if found == len(cands) else ("some" if found else "none")
    return quote, (None if lo is None else ("yes" if near else "no"))


def read_buckets(path=os.path.join("groups", "buckets.csv")):
    files, roles, under = {}, {}, {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            b = int(r["bucket"])
            files.setdefault(b, []).append(r["file"])
            roles[(b, r["file"])] = r["role"]
            under[b] = r["name"]
    return files, roles, under


def main():
    names = sys.argv[1:]
    if not names:
        print("usage: python3 bucket-index.py NAME [NAME...]")
        return 2
    main_lists = read_buckets()
    lists = {}
    for i, name in enumerate(names):
        if "=" in name:
            name, path = name.split("=", 1)
            names[i] = name
            lists[name] = read_buckets(path)
    bfiles, broles, bunder = main_lists
    out = os.path.join(GRADING, "index.sqlite")
    tmp = out + ".building"
    if os.path.exists(tmp):
        os.remove(tmp)
    db = sqlite3.connect(tmp)
    db.executescript("""
    create table jobs(run, job, bucket int, pass int, status, seconds real, prompt_tokens int,
                      completion_tokens int, finish_reason, findings int, no_findings int);
    create table job_files(bucket int, file, role);
    create table findings(run, job, bucket int, pass int, n int, file_raw, file, role, line_raw,
                          line_start int, line_end int, area, severity, confidence,
                          header_ok int, quote, near, body);
    """)
    for (b, f), role in sorted(broles.items()):
        db.execute("insert into job_files values(?,?,?)", (b, f, role))
    for name in names:
        bfiles, broles, bunder = lists.get(name, main_lists)
        run = os.path.join(GRADING, "run-" + name)
        last = {}
        jobs_csv = os.path.join(run, "jobs.csv")
        if os.path.exists(jobs_csv):
            with open(jobs_csv, newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    last[r["job"]] = r
        replies = os.path.join(run, "replies")
        for fn in sorted(os.listdir(replies)):
            m = JOB_RE.match(fn)
            if not m:
                continue
            bucket, pas = int(m.group(1)), int(m.group(3))
            job = fn[:-4]
            with open(os.path.join(replies, fn), encoding="utf-8", errors="replace") as f:
                lines = f.read().replace("\r\n", "\n").split("\n")
            blocks, cur = [], None
            for line in lines:
                if line.startswith("FINDING |") or line.startswith("FINDING|"):
                    cur = [line, []]
                    blocks.append(cur)
                elif cur is not None:
                    cur[1].append(line)
            for n, (head, body) in enumerate(blocks, 1):
                parts = [p.strip() for p in head.split("|")]
                parts += [""] * (6 - len(parts))
                file_raw, line_raw = parts[1], parts[2]
                area, sev, conf = parts[3].lower(), parts[4].lower(), parts[5].lower()
                ok = int(len([p for p in head.split("|")]) == 6 and area in AREAS
                         and sev in LEVELS and conf in LEVELS)
                path = resolve(file_raw.strip("`"), bfiles.get(bucket, []))
                nums = [int(x) for x in re.findall(r"\d+", line_raw)]
                lo, hi = (min(nums), max(nums)) if nums else (None, None)
                quote, near = check_quote(path, body, lo, hi)
                db.execute("insert into findings values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (name, job, bucket, pas, n, file_raw, path,
                            broles.get((bucket, path), ""), line_raw, lo, hi, area, sev, conf,
                            ok, quote, near, "\n".join(body).strip()))
            j = last.get(job, {})
            text = "\n".join(lines).strip()
            db.execute("insert into jobs values(?,?,?,?,?,?,?,?,?,?,?)",
                       (name, job, bucket, pas, j.get("status", ""), j.get("seconds") or None,
                        j.get("prompt_tokens") or None, j.get("completion_tokens") or None,
                        j.get("finish_reason", ""), len(blocks),
                        int(not blocks and "NO FINDINGS" in text.upper())))
    db.commit()

    def one(q, *a):
        return db.execute(q, a).fetchone()[0]

    def pct(a, b):
        return "%.0f%%" % (100.0 * a / b) if b else "n/a"

    for name in names:
        for pas in [r[0] for r in db.execute("select distinct pass from jobs where run=? order by 1", (name,))]:
            A = one("select count(*) from jobs where run=? and pass=?", name, pas)
            F = one("select count(*) from findings where run=? and pass=?", name, pas)
            w = "run=? and pass=?"
            print("== %s, pass %d: %d answers, %d findings (%.1f per answer)" % (name, pas, A, F, F / A if A else 0))
            print("   answers saying NO FINDINGS: %d;  answers with neither findings nor that: %d;  cut off: %d"
                  % (one("select count(*) from jobs where %s and no_findings=1" % w, name, pas),
                     one("select count(*) from jobs where %s and findings=0 and no_findings=0" % w, name, pas),
                     one("select count(*) from jobs where %s and status='cut off'" % w, name, pas)))
            if not F:
                continue
            print("   header in the asked form: %s;  names a file of its bucket: %s"
                  % (pct(one("select count(*) from findings where %s and header_ok=1" % w, name, pas), F),
                     pct(one("select count(*) from findings where %s and file<>''" % w, name, pas), F)))
            q = dict(db.execute("select quote,count(*) from findings where %s group by 1" % w, (name, pas)))
            print("   quote check: all lines found %s, some %s, none %s, no code quoted %s, no file %s"
                  % tuple(pct(q.get(k, 0), F) for k in ("all", "some", "none", "no code", "no file")))
            hasq = q.get("all", 0) + q.get("some", 0)
            print("   of those with a quote found, near the stated line: %s"
                  % pct(one("select count(*) from findings where %s and near='yes'" % w, name, pas), hasq))
            print("   by area: " + ", ".join("%s %d" % r for r in db.execute(
                "select area,count(*) from findings where %s and header_ok=1 group by 1 order by 2 desc" % w, (name, pas))))
            print("   by severity: " + ", ".join("%s %d" % r for r in db.execute(
                "select severity,count(*) from findings where %s and header_ok=1 group by 1 order by 2 desc" % w, (name, pas))))
            print("   on the file under review: %s;  on a context file: %s"
                  % (pct(one("select count(*) from findings where %s and role='under review'" % w, name, pas), F),
                     pct(one("select count(*) from findings where %s and role not in ('','under review')" % w, name, pas), F)))
    db.close()
    os.replace(tmp, out)
    print("wrote %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
