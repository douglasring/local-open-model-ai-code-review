#!/usr/bin/env python3
"""Prepare the grading pages: one small blind page per question, so a grader never sees who wrote it.

Run from the trial folder:
    python3 make-grading.py            builds grading/ (first mode)
    python3 make-grading.py e FOLDER   adds pile E from FOLDER/joined.csv (second mode)

Read-only on every input. Reuses norm_path (join.py) and finding_page (sample.py). A missing or
unreadable answer is never invented; the graders answer, and run-grade.py records misses.

First mode reads: sample/items/*.md, sample/key.csv, known.csv, and each reviewer
NAME/WORKLIST.md and NAME/FINDINGS-joined.md (NAME = ds, glm) and writes grading/.
Second mode reads FOLDER/joined.csv and adds grading/ds-e/ and grading/glm-e/ plus master rows.
"""
import csv, random, re, sys
from pathlib import Path

from join import norm_path          # reuse, never write a second one
from sample import finding_page     # reuse, never write a second one

GRADERS = ("ds", "glm", "mimo")
SEED = "20261121-"
REPEATS = 20


def strip_page(text):
    """'# ID' first line and the last 'Allowed verdicts:' line removed, leading/trailing blanks trimmed."""
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    while lines and lines[-1].strip().startswith("Allowed verdicts:"):
        lines.pop()
    return "\n".join(lines).strip("\n")


def worklist(path):
    """{normalized path: mark char} from a WORKLIST.md."""
    marks = {}
    for raw in Path(path).read_text(errors="replace").splitlines():
        m = re.match(r"^\[(.)\]\s*(.*)$", raw)
        if m:
            marks[norm_path(m.group(2))] = m.group(1)
    return marks


def findings_sections(path):
    """{normalized path: (text under the '## ' heading, is_no_findings)} from FINDINGS-joined.md."""
    out, key, buf, no_fin = {}, None, [], False
    for raw in Path(path).read_text(errors="replace").splitlines():
        if raw.startswith("## "):
            if key is not None:
                out[key] = ("\n".join(buf).strip(), no_fin)
            h = raw[3:].strip()
            no_fin = h.endswith(": no findings")
            key = norm_path(h.split(": no findings")[0].strip().strip("`"))
            buf = []
        elif key is not None:
            buf.append(raw)
    if key is not None:
        out[key] = ("\n".join(buf).strip(), no_fin)
    return out


def answer_line(q, kind):
    if kind == "finding":
        return "Answer line: %s | real OR not real OR cannot tell | one sentence saying why" % q
    if kind == "pair":
        return ("Answer line: %s | verdict for Finding 1 | verdict for Finding 2 | "
                "same problem OR different problems | one sentence saying why" % q)
    if kind == "known":
        return "Answer line: %s | caught OR partly OR missed | one sentence saying why" % q
    raise ValueError(kind)


def page_text(q, item):
    return "# %s\n\n%s\n\n%s\n" % (q, item["body"], answer_line(q, item["kind"]))


def write_key(dirpath, rows):
    with open(dirpath / "key.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["q", "item", "kind", "repeat_of"])
        w.writerows(rows)


def make_pages(items, grader, rng, allow_repeats):
    """Sort by id, seeded shuffle, optional repeats; return [(q, item, repeat_of), ...]."""
    order = sorted(items, key=lambda it: it["id"])
    rng.shuffle(order)
    if allow_repeats:
        half = len(order) // 2
        first = order[:half]
        second = list(order[half:])
        cands = [it for it in first if it["kind"] in ("pair", "finding")]
        sampled = rng.sample(cands, min(REPEATS, len(cands)))
        for it in sampled:
            second.insert(rng.randrange(0, len(second) + 1), it)
        order = first + second
    seen, pages = {}, []
    for pos, it in enumerate(order, 1):
        q = "Q%04d" % pos
        rep = seen.get(it["id"], "")
        if not rep:
            seen[it["id"]] = q
        pages.append((q, it, rep))
    return pages


def build_grading():
    if Path("grading").exists():
        print("grading/ already exists; delete it to rebuild")
        return 1

    # ---- Collect the unique items (one row each in master.csv).
    items = {}
    for row in csv.DictReader(open("sample/key.csv")):
        iid = row["item"]
        if row["pile"] == "D":
            continue
        if row["pile"] == "A":
            kind, author = "pair", "both"
        elif row["pile"] == "B":
            kind, author = "finding", "ds"
        elif row["pile"] == "C":
            kind, author = "finding", "glm"
        else:
            continue
        body = strip_page((Path("sample/items") / (iid + ".md")).read_text(errors="replace"))
        items[iid] = {"id": iid, "kind": kind, "pile": row["pile"], "author": author,
                      "file": row["file"], "body": body}

    not_on_list = []            # (reviewer, section, file, mark)
    for name in ("ds", "glm"):
        marks = worklist(name + "/WORKLIST.md")
        sections = findings_sections(name + "/FINDINGS-joined.md")
        for row in csv.DictReader(open("known.csv")):
            sec_key = row["section"].replace(".", "_")
            for i, fname in enumerate(row["files"].split(";"), 1):
                fname = fname.strip()
                cand = "code/" + fname
                if cand in marks:
                    path = cand
                else:
                    hits = [p for p in marks if p.endswith("/" + fname)]
                    path = hits[0] if len(hits) == 1 else None
                if path is None or marks[path] != "x":
                    mark = "not on list" if path is None else marks[path]
                    not_on_list.append((name, row["section"], fname, mark))
                    continue
                iid = "K-%s-%s-%02d" % (name, sec_key, i)
                text, no_fin = sections.get(path, (None, False))
                if text is None:
                    not_on_list.append((name, row["section"], fname, "no entry"))
                    continue
                content = "(the reviewer reported no findings for this file)" if no_fin else text
                body = "\n".join([
                    "Kind: %s" % row["kind"],
                    "File named by the auditors: %s" % fname,
                    "What they found: %s" % row["detail"],
                    "",
                    "## What the reviewer wrote about this file",
                    content,
                ])
                items[iid] = {"id": iid, "kind": "known", "pile": "K", "author": name,
                              "file": path, "body": body}

    # ---- master.csv, sorted by item.
    master = [[it["id"], it["kind"], it["pile"], it["author"], it["file"]] for it in items.values()]
    master.sort(key=lambda r: r[0])

    out = Path("grading")
    for grader in GRADERS:
        gitems = [it for it in items.values() if it["author"] == "both" or it["author"] != grader]
        rng = random.Random(SEED + grader)
        pages = make_pages(gitems, grader, rng, allow_repeats=True)
        gdir = out / grader
        (gdir / "pages").mkdir(parents=True)
        keyrows = []
        for q, it, rep in pages:
            (gdir / "pages" / (q + ".md")).write_text(page_text(q, it))
            keyrows.append([q, it["id"], it["kind"], rep])
        write_key(gdir, keyrows)

    with open(out / "master.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item", "kind", "pile", "author", "file"])
        w.writerows(master)

    with open(out / "known-not-on-list.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["reviewer", "section", "file", "mark"])
        w.writerows(not_on_list)

    # ---- Report.
    pile_counts = {}
    for it in items.values():
        pile_counts[it["pile"]] = pile_counts.get(it["pile"], 0) + 1
    report = ["# Grading report", ""]
    for p in ("A", "B", "C", "K"):
        report.append("- Pile %s: %d item%s" % (p, pile_counts.get(p, 0), "" if pile_counts.get(p, 0) == 1 else "s"))
    report.append("")
    for grader in GRADERS:
        rows = list(csv.DictReader(open(out / grader / "key.csv")))
        reps = sum(1 for r in rows if r["repeat_of"])
        report += ["## %s" % grader, "- pages: %d" % len(rows), "- repeats: %d" % reps, ""]
    report += ["## Known problems not on a list", "- %d" % len(not_on_list)]
    for r in not_on_list:
        report.append("- %s, %s, %s, %s" % r)
    (out / "REPORT.md").write_text("\n".join(report) + "\n")
    print("\n".join(report))
    return 0


def build_e(folder):
    if not Path("grading").exists() or Path("grading/ds-e").exists():
        print("grading/ must exist and grading/ds-e must not; refusing to run mode e")
        return 1
    joined = Path(folder) / "joined.csv"
    eitems = []
    for i, r in enumerate(csv.DictReader(open(joined)), 1):
        iid = "E%03d" % i
        finding = {"type_as_written": r.get("type_as_written", ""), "severity": r.get("severity", ""),
                   "confidence": r.get("confidence", ""), "code": r.get("code", ""),
                   "why": r.get("why", "")}
        base = {"id": iid, "file": norm_path(r["file"]), "line": r.get("line", ""), "finding": finding}
        eitems.append({"id": iid, "kind": "finding", "pile": "E", "author": "mimo",
                       "file": base["file"], "body": strip_page(finding_page(base))})

    for grader in ("ds", "glm"):
        rng = random.Random(SEED + grader + "-e")
        order = sorted(eitems, key=lambda it: it["id"])
        rng.shuffle(order)
        gdir = Path("grading") / (grader + "-e")
        (gdir / "pages").mkdir(parents=True)
        keyrows = []
        for pos, it in enumerate(order, 1):
            q = "Q%04d" % pos
            (gdir / "pages" / (q + ".md")).write_text(page_text(q, it))
            keyrows.append([q, it["id"], it["kind"], ""])
        write_key(gdir, keyrows)

    # Add E rows to master.csv, kept sorted.
    with open("grading/master.csv", newline="") as f:
        reader = list(csv.reader(f))
    header, rows = reader[0], reader[1:]
    for it in eitems:
        rows.append([it["id"], it["kind"], it["pile"], it["author"], it["file"]])
    rows.sort(key=lambda r: r[0])
    with open("grading/master.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print("Mode e: added %d pile E items for ds and glm" % len(eitems))
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "e":
        if len(sys.argv) < 3:
            print("usage: python3 make-grading.py e FOLDER")
            return 1
        return build_e(sys.argv[2])
    return build_grading()


if __name__ == "__main__":
    sys.exit(main())
