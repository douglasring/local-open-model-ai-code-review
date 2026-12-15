#!/usr/bin/env python3
"""Count the graders' answers into the round's numbers.

Run from the trial folder:
    python3 tally.py

Read-only on every input: grading/master.csv, sample/key.csv, ds/joined.csv,
glm/joined.csv, each grader's answers and key file, grading/known-not-on-list.csv.
Writes only into tally/ (made if missing): REPORT.md (also printed), items.csv,
hand-check.csv. Same inputs give the same bytes; the only randomness is the
seeded hand-check draw. A verdict is never invented or changed: an item one of
its counted graders did not answer (or answered with no accepted verdict) gets
the outcome "not graded" and is counted separately everywhere.
"""
import csv, random, sys
from collections import Counter, defaultdict
from pathlib import Path

GRADERS = [  # (name, answers file, key file)
    ("ds",   "../review-grading/grade-ds/answers.csv",   "grading/ds/key.csv"),
    ("glm",  "../review-grading/grade-glm/answers.csv",  "grading/glm/key.csv"),
    ("mimo", "../review-grading/judge-mimo/answers.csv", "grading/mimo/key.csv"),
]
# Pile E (MiMo's findings in the files both reviewers called clean) is graded on its own
# pages by DeepSeek and GLM. Used only when the files exist.
E_GRADERS = [  # (name, answers file, key file)
    ("ds",  "../review-grading/grade-ds-e/answers.csv",  "grading/ds-e/key.csv"),
    ("glm", "../review-grading/grade-glm-e/answers.csv", "grading/glm-e/key.csv"),
]
DISPLAY = {"ds": "DeepSeek", "glm": "GLM", "mimo": "MiMo"}
FINDING_VERDICTS = ("real", "not real", "cannot tell")
KNOWN_VERDICTS = ("caught", "partly", "missed")
SAME_VALUES = ("same problem", "different problems")
HAND_SEED = 20261122
HAND_TOTAL = 40
HAND_UNSETTLED = 20
ITEM_COLS = ["item", "pile", "author", "finding", "file", "line", "severity",
             "confidence", "type", "grader_a", "verdict_a", "grader_b",
             "verdict_b", "outcome", "unsettled_why"]


def pct(num, den):
    """One percentage, one decimal; a percentage of nothing is n/a."""
    return "n/a" if not den else "%.1f%%" % (100.0 * num / den)


def read_csv(path, needed=None):
    path = Path(path)
    if not path.is_file():
        if needed:
            print("tally: %s is missing (%s); stop" % (needed, path))
            sys.exit(1)
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def raw_verdict(row, field):
    """What the grader wrote in that field, lowercased, or None if empty."""
    if row is None:
        return None
    v = (row.get(field) or "").strip().lower()
    return v or None


def verdict(row, field, accepted):
    """The grader's verdict, or None when there is no answer row or the
    verdict is not one of the accepted words (never guessed or repaired)."""
    v = raw_verdict(row, field)
    return v if v in accepted else None


def counted_pair(author):
    """The two graders whose verdicts count for a finding by `author`
    (never the author itself), in the order the rules name them."""
    if author == "ds":
        return ("glm", "mimo")
    if author == "glm":
        return ("ds", "mimo")
    if author == "mimo":
        return ("ds", "glm")
    return None


def finding_outcome(v1, v2):
    """(outcome, unsettled_why) for a finding from its two counted verdicts."""
    if v1 is None or v2 is None:
        return "not graded", ""
    if v1 == "real" and v2 == "real":
        return "real", ""
    if v1 == "not real" and v2 == "not real":
        return "not real", ""
    return "unsettled", ("cannot tell" if "cannot tell" in (v1, v2) else "disagree")


def known_outcome(v1, v2):
    if v1 is None or v2 is None:
        return "not graded", ""
    if v1 == "caught" and v2 == "caught":
        return "caught", ""
    if v1 == "missed" and v2 == "missed":
        return "missed", ""
    return "partly or unsettled", ""


def load_joined():
    """(author, file, line) -> first row's (severity, confidence, type)."""
    out = {}
    for author in ("ds", "glm"):
        for r in read_csv(author + "/joined.csv"):
            key = (author, (r.get("file") or "").strip(), str(r.get("line") or "").strip())
            if key not in out:
                out[key] = ((r.get("severity") or "").strip(),
                            (r.get("confidence") or "").strip(),
                            (r.get("type") or "").strip())
    return out


def stated(joined, author, file, line):
    """The finding's stated severity, confidence, type; not stated if absent."""
    return joined.get((author, (file or "").strip(), str(line or "").strip()),
                      ("not stated", "not stated", "not stated"))


def load_graders():
    """name -> {"first": item -> answer row, "repeat": [(q, item, kind, row)],
    "pages": pages answered, "total_pages": pages in the key}."""
    out = {}
    for name, answers_path, key_path in GRADERS:
        key_rows = read_csv(key_path, "the key for grader %s" % name)
        answers = read_csv(answers_path, "the answers of grader %s" % name)
        by_q = {}
        for r in answers:                       # last row for a q wins
            by_q[(r.get("q") or "").strip()] = r
        first, repeat, pages = {}, [], 0
        for k in key_rows:
            q = (k.get("q") or "").strip()
            row = by_q.get(q)
            if row is None:
                continue
            pages += 1
            item = (k.get("item") or "").strip()
            kind = (k.get("kind") or "").strip()
            if (k.get("repeat_of") or "").strip():
                repeat.append((q, item, kind, row))
            else:
                first[item] = row
        out[name] = {"first": first, "repeat": repeat, "pages": pages,
                     "total_pages": len(key_rows), "e_pages": 0, "e_total": 0}
    for name, answers_path, key_path in E_GRADERS:      # pile E pages, when present
        key_rows = read_csv(key_path)
        by_q = {(r.get("q") or "").strip(): r for r in read_csv(answers_path)}
        out[name]["e_total"] = len(key_rows)
        for k in key_rows:
            row = by_q.get((k.get("q") or "").strip())
            item = (k.get("item") or "").strip()
            if row is None or item in out[name]["first"]:
                continue
            out[name]["first"][item] = row
            out[name]["e_pages"] += 1
    return out


def build_rows(master, sample, joined, graders):
    """One row per finding or known problem, sorted by item then finding."""
    rows = []
    for m in master:
        item = (m.get("item") or "").strip()
        kind = (m.get("kind") or "").strip()
        pile = (m.get("pile") or "").strip()
        author = (m.get("author") or "").strip()
        file = (m.get("file") or "").strip()
        rev, line1, line2 = sample.get(item, ("", "", ""))
        if pile == "A":                     # one page, two findings
            if not rev:
                print("tally: pile A item %s has no sample key row; stop" % item)
                sys.exit(1)
            other = "ds" if rev == "glm" else "glm"
            subs = [("1", line1, rev), ("2", line2, other)]
        elif kind == "known":
            subs = [("", "", author)]
        else:
            subs = [("", line1, author)]
        for finding, line, who in subs:
            pair = counted_pair(who)
            if pair is None:
                print("tally: item %s has unknown author %r; stop" % (item, who))
                sys.exit(1)
            ga, gb = pair
            field = "verdict2" if finding == "2" else "verdict1"
            accepted = KNOWN_VERDICTS if kind == "known" else FINDING_VERDICTS
            a_row = graders[ga]["first"].get(item)
            b_row = graders[gb]["first"].get(item)
            v1 = verdict(a_row, field, accepted)
            v2 = verdict(b_row, field, accepted)
            outcome, why = (known_outcome if kind == "known" else finding_outcome)(v1, v2)
            if kind == "known" or pile == "E":
                sev, conf, typ = "", "", ""
            else:
                sev, conf, typ = stated(joined, who, file, line)
            rows.append({"item": item, "pile": pile, "author": who, "finding": finding,
                         "file": file, "line": str(line).strip(),
                         "severity": sev, "confidence": conf, "type": typ,
                         "grader_a": ga, "verdict_a": raw_verdict(a_row, field) or "",
                         "grader_b": gb, "verdict_b": raw_verdict(b_row, field) or "",
                         "outcome": outcome, "unsettled_why": why})
    rows.sort(key=lambda r: (r["item"], r["finding"]))
    return rows


def write_items(rows, out_dir):
    with open(out_dir / "items.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(ITEM_COLS)
        for r in rows:
            w.writerow([r[c] for c in ITEM_COLS])


def write_hand_check(rows, out_dir):
    """The draw for a hand check: unsettled first, then enough settled to
    make 40, the two groups interleaved by the same seeded generator so the
    order does not reveal the group. No verdict or outcome in the file."""
    rng = random.Random(HAND_SEED)
    cands = [r for r in rows if r["pile"] in ("A", "B", "C")]
    unsettled = [r for r in cands if r["outcome"] == "unsettled"]
    settled = [r for r in cands if r["outcome"] in ("real", "not real")]
    rng.shuffle(unsettled)
    take_u = unsettled[:HAND_UNSETTLED]
    rng.shuffle(settled)
    take_s = settled[:HAND_TOTAL - len(take_u)]
    draw = take_u + take_s
    rng.shuffle(draw)       # one mixed order, so no stretch of the list reveals its group
    with open(out_dir / "hand-check.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["hand", "item", "finding"])
        for i, r in enumerate(draw, 1):
            w.writerow(["H%02d" % i, r["item"], r["finding"]])
    return len(draw)


def count_line(label, rows, split=True):
    """One row of counts: findings, real, not real, unsettled, real range.
    Rows not graded are counted separately, never moved into either side."""
    graded = [r for r in rows if r["outcome"] != "not graded"]
    real = sum(1 for r in graded if r["outcome"] == "real")
    not_real = sum(1 for r in graded if r["outcome"] == "not real")
    unsettled = len(graded) - real - not_real
    bits = ["findings %d" % len(rows), "real %d (%s)" % (real, pct(real, len(graded))),
            "not real %d" % not_real, "unsettled %d" % unsettled]
    if split:
        why = Counter(r["unsettled_why"] for r in graded if r["outcome"] == "unsettled")
        bits.append("disagree %d / cannot tell %d"
                    % (why.get("disagree", 0), why.get("cannot tell", 0)))
    bits.append("real range %s up to %s" % (pct(real, len(graded)),
                                            pct(real + unsettled, len(graded))))
    if len(graded) < len(rows):
        bits.append("not graded %d" % (len(rows) - len(graded)))
    return "- %s: %s" % (label, ", ".join(bits))


def props(rows):
    """Graded n, real, real + unsettled, caught: the inputs for section 6."""
    graded = [r for r in rows if r["outcome"] != "not graded"]
    real = sum(1 for r in graded if r["outcome"] == "real")
    return {"n": len(graded), "real": real,
            "ru": real + sum(1 for r in graded if r["outcome"] == "unsettled"),
            "caught": sum(1 for r in graded if r["outcome"] == "caught")}


def compare(label, x, y):
    """One section-6 line: both proportions, difference, 95% margin, and
    exactly one of the two allowed sentences."""
    (nx, cx), (ny, cy) = x, y
    if not nx or not ny:
        return ("- %s: %s against %s; margin n/a; No difference shown."
                % (label, pct(cx, nx), pct(cy, ny)))
    px, py = cx / nx, cy / ny
    diff = 100.0 * (px - py)
    margin = 196.0 * (px * (1.0 - px) / nx + py * (1.0 - py) / ny) ** 0.5
    return ("- %s: %s against %s, difference %.1f points, margin %.1f points. %s"
            % (label, pct(cx, nx), pct(cy, ny), diff, margin,
               "The difference is larger than the margin." if abs(diff) > margin
               else "No difference shown."))


def same_votes(graders, pages):
    """How the three graders voted on same/different over the pair pages."""
    votes, unvoted = {}, 0
    for item in pages:
        got = []
        for name in ("ds", "glm", "mimo"):
            v = raw_verdict(graders[name]["first"].get(item), "same")
            if v in SAME_VALUES:
                got.append(v)
        if len(got) < 3:
            unvoted += 1
            continue
        s = got.count("same problem")
        key = {3: "s3", 2: "s2", 1: "d2", 0: "d3"}[s]
        votes[key] = votes.get(key, 0) + 1
    return votes, unvoted


def grader_lines(name, g, kind_of):
    out = ["### %s" % DISPLAY[name],
           "- pages answered: %d of %d" % (g["pages"], g["total_pages"])]
    fv, fn, kv, kn = Counter(), 0, Counter(), 0
    for item, row in g["first"].items():
        if kind_of.get(item) == "known":
            v = raw_verdict(row, "verdict1")
            if v:
                kn += 1
                kv[v] += 1
        else:
            for f in ("verdict1", "verdict2"):
                v = raw_verdict(row, f)
                if v:
                    fn += 1
                    fv[v] += 1
    out.append("- finding verdicts: " + ", ".join("%s %s" % (v, pct(fv.get(v, 0), fn))
                                                   for v in FINDING_VERDICTS))
    out.append("- known verdicts: " + ", ".join("%s %s" % (v, pct(kv.get(v, 0), kn))
                                                for v in KNOWN_VERDICTS))
    total = same = 0
    for q, item, kind, row in g["repeat"]:
        total += 1
        first = g["first"].get(item)
        fields = ("verdict1", "verdict2", "same") if kind == "pair" else ("verdict1",)
        if first is not None and all((raw_verdict(first, f) or "")
                                     == (raw_verdict(row, f) or "") for f in fields):
            same += 1
    out.append("- repeat pages: %d answered twice, %d got the same verdicts both times"
               % (total, same))
    return out


def agreement_lines(rows):
    """Per pile (pile A per finding), how often the two counted graders gave
    the same verdict, out of the items both of them graded."""
    groups = defaultdict(list)
    for r in rows:
        groups[(r["pile"], r["finding"], r["grader_a"], r["grader_b"])].append(r)
    out = []
    for (pile, finding, ga, gb), rs in sorted(groups.items()):
        graded = [r for r in rs if r["outcome"] != "not graded"]
        same = sum(1 for r in graded if r["verdict_a"] == r["verdict_b"])
        out.append("  - Pile %s%s, %s vs %s: same verdict %d of %d (%s)"
                   % (pile, " finding %s" % finding if finding else "",
                      DISPLAY.get(ga, ga), DISPLAY.get(gb, gb),
                      same, len(graded), pct(same, len(graded))))
    return out


def report(master, graders, rows, not_on_list, d_files, kind_of):
    L = ["# Grading tally", ""]

    # 1. What was counted.
    piles = Counter((m.get("pile") or "").strip() for m in master)
    L += ["## 1. What was counted", "",
          "- Items per pile: " + ", ".join("pile %s: %d" % (p, piles[p]) for p in sorted(piles)),
          "- Answers found: " + ", ".join("%s %d of %d pages" % (DISPLAY[n], g["pages"],
                                           g["total_pages"]) for n, g in graders.items()),
          "- Items not graded (counted separately everywhere): %d"
          % sum(1 for r in rows if r["outcome"] == "not graded"), ""]

    # 2. Findings only one model made.
    L += ["## 2. Findings only one model made", ""]
    L.append(count_line("DeepSeek, pile B", [r for r in rows if r["pile"] == "B"]))
    L.append(count_line("GLM, pile C", [r for r in rows if r["pile"] == "C"]))
    L.append("")

    # 3. Spots both models flagged.
    L += ["## 3. Spots both models flagged", ""]
    L.append(count_line("DeepSeek's findings in pile A",
                        [r for r in rows if r["pile"] == "A" and r["author"] == "ds"]))
    L.append(count_line("GLM's findings in pile A",
                        [r for r in rows if r["pile"] == "A" and r["author"] == "glm"]))
    by_item = defaultdict(dict)
    for r in rows:
        if r["pile"] == "A":
            by_item[r["item"]][r["finding"]] = r["outcome"]
    pages = sorted(by_item)
    both = sum(1 for it in pages
               if by_item[it].get("1") == "real" and by_item[it].get("2") == "real")
    votes, unvoted = same_votes(graders, pages)
    L += ["- Pair pages where both findings are real: %d of %d" % (both, len(pages)),
          "- Same problem, 3-0: %d" % votes.get("s3", 0),
          "- Same problem, 2-1: %d" % votes.get("s2", 0),
          "- Different problems, 2-1: %d" % votes.get("d2", 0),
          "- Different problems, 3-0: %d" % votes.get("d3", 0),
          "- Pair pages where not all three graders voted: %d" % unvoted, ""]

    # 4. Known problems.
    L += ["## 4. Known problems", ""]
    for name in ("ds", "glm"):
        rs = [r for r in rows if r["pile"] == "K" and r["author"] == name]
        graded = [r for r in rs if r["outcome"] != "not graded"]
        c = Counter(r["outcome"] for r in graded)
        nol = sum(1 for r in not_on_list if (r.get("reviewer") or "").strip() == name)
        L.append("- %s: file checks graded %d, caught %d, missed %d, "
                 "partly or unsettled %d; known files not on its list: %d"
                 % (DISPLAY[name], len(graded), c.get("caught", 0), c.get("missed", 0),
                    c.get("partly or unsettled", 0), nol))
    e_rows = [r for r in rows if r["pile"] == "E"]
    real_files = {r["file"] for r in e_rows if r["outcome"] == "real"}
    if not e_rows:
        L += ["- Files both models called clean (pile D): no pile E items in master.csv; "
              "not counted here.", ""]
    else:
        L.append(count_line("MiMo's findings in the %d pile D files (pile E), graded by "
                            "DeepSeek and GLM" % len(d_files), e_rows))
        L += ["- Pile E answers found: " + ", ".join(
                  "%s %d of %d pages" % (DISPLAY[n], graders[n]["e_pages"], graders[n]["e_total"])
                  for n in ("ds", "glm")),
              "- Pile D files with at least one MiMo finding: %d of %d"
              % (len({r["file"] for r in e_rows}), len(d_files)),
              "- Pile D files with at least one MiMo finding both graders called real "
              "(a floor on missed problems): %d of %d" % (len(real_files), len(d_files)), ""]

    # 5. A model grading its own finding, blind (pile A only).
    L += ["## 5. A model grading its own finding, blind (pile A only)", ""]
    for name in ("ds", "glm"):
        own = [r for r in rows if r["pile"] == "A" and r["author"] == name]
        called, matched, self_graded = Counter(), 0, 0
        for r in own:
            v = raw_verdict(graders[name]["first"].get(r["item"]),
                            "verdict1" if r["finding"] == "1" else "verdict2")
            if v is None:
                continue
            self_graded += 1
            called[v] += 1
            if v == r["outcome"]:
                matched += 1
        L.append("- %s: own findings %d, graded by itself %d: real %d, not real %d, "
                 "cannot tell %d; matched the counted graders' outcome %d times (%s)"
                 % (DISPLAY[name], len(own), self_graded, called.get("real", 0),
                    called.get("not real", 0), called.get("cannot tell", 0),
                    matched, pct(matched, self_graded)))
    L.append("")

    # 6. Is there a difference between the two models?
    L += ["## 6. Is there a difference between the two models?", ""]
    p = {(name, pile): props([r for r in rows if r["pile"] == pile and r["author"] == name])
         for name in ("ds", "glm") for pile in ("A", "B", "C", "K")}
    L.append(compare("Real in pile B against real in pile C",
                     (p[("ds", "B")]["n"], p[("ds", "B")]["real"]),
                     (p[("glm", "C")]["n"], p[("glm", "C")]["real"])))
    L.append(compare("Real + unsettled in pile B against pile C",
                     (p[("ds", "B")]["n"], p[("ds", "B")]["ru"]),
                     (p[("glm", "C")]["n"], p[("glm", "C")]["ru"])))
    L.append(compare("Real in pile A, DeepSeek's findings against GLM's",
                     (p[("ds", "A")]["n"], p[("ds", "A")]["real"]),
                     (p[("glm", "A")]["n"], p[("glm", "A")]["real"])))
    L.append(compare("Real + unsettled in pile A, DeepSeek's findings against GLM's",
                     (p[("ds", "A")]["n"], p[("ds", "A")]["ru"]),
                     (p[("glm", "A")]["n"], p[("glm", "A")]["ru"])))
    L.append(compare("Caught in pile K, DeepSeek against GLM",
                     (p[("ds", "K")]["n"], p[("ds", "K")]["caught"]),
                     (p[("glm", "K")]["n"], p[("glm", "K")]["caught"])))
    L.append("")

    # 7. Breakdowns.
    L += ["## 7. Breakdowns", ""]
    for name in ("ds", "glm"):
        rs = [r for r in rows if r["author"] == name and r["pile"] in ("A", "B", "C")]
        L.append("- %s's findings in piles A, B and C (%d), by its own stated fields:"
                 % (DISPLAY[name], len(rs)))
        for field, label in (("severity", "stated severity"),
                             ("confidence", "stated confidence"),
                             ("type", "kind of problem")):
            groups = defaultdict(list)
            for r in rs:
                groups[r[field] or "not stated"].append(r)
            L.append("  - by %s:" % label)
            for key in sorted(groups):
                L.append("    " + count_line(key, groups[key], split=False))
    L.append("")

    # 8. The graders.
    L += ["## 8. The graders", ""]
    for name in ("ds", "glm", "mimo"):
        L += grader_lines(name, graders[name], kind_of)
    L.append("- Same verdict from the two counted graders, per pile:")
    L += agreement_lines(rows)
    return L


def main():
    master = read_csv("grading/master.csv", "grading/master.csv")
    sample, d_files = {}, set()
    for r in read_csv("sample/key.csv", "sample/key.csv"):
        item = (r.get("item") or "").strip()
        sample[item] = ((r.get("reviewer") or "").strip(),
                        str(r.get("line1") or "").strip(),
                        str(r.get("line2") or "").strip())
        if (r.get("pile") or "").strip() == "D":
            d_files.add((r.get("file") or "").strip())
    graders = load_graders()
    rows = build_rows(master, sample, load_joined(), graders)
    kind_of = {(m.get("item") or "").strip(): (m.get("kind") or "").strip() for m in master}
    not_on_list = read_csv("grading/known-not-on-list.csv")

    out_dir = Path("tally")
    out_dir.mkdir(exist_ok=True)
    write_items(rows, out_dir)
    write_hand_check(rows, out_dir)
    text = "\n".join(report(master, graders, rows, not_on_list, d_files, kind_of)) + "\n"
    (out_dir / "REPORT.md").write_text(text)
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
