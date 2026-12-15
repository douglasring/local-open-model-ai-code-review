#!/usr/bin/env python3
"""Grade the trial: run a local model on the grading pages, a few questions per round.

Run from the trial folder:
    caffeinate -i python3 run-grade.py G MODEL [rounds, default 400] [minutes per round, default 10]
    caffeinate -i python3 run-grade.py mimo <model>

G is a folder under grading/. The script owns every list and every combined file; the model only ever
writes one small file (answers.md) in the round folder. For tests, set GRADE_CMD to a shell command that
pretends to be the grader, and GRADE_LIMIT_SECONDS to a short timeout.

Work folder grade-G/ lives outside the trial folder (made on first run),
one level up at ../review-grading/grade-G/ relative to the trial folder:
    state.csv      q,status,tries   (rewritten atomically each round)
    answers.csv    q,item,kind,verdict1,verdict2,same,reason,round,finished  (append only)
    rounds/NNNN/   one folder per round, kept
The code symlink inside each round folder stays an absolute path to the trial
folder's code/, so a round folder holds no keys or other answers nearby.
"""
import csv, os, re, signal, subprocess, sys, time
from pathlib import Path

DEFAULT_ROUNDS = 400
DEFAULT_MINUTES = 10
ROUND_Q = 5              # questions per round
QUICK_SECONDS = 20       # a round this short with no answer means the model is not answering
MAX_TRIES = 2


def norm_verdict(v):
    v = v.lower().strip()
    for pre in ("finding 1:", "finding 2:"):
        if v.startswith(pre):
            v = v[len(pre):].strip()
    return v.strip(" \"'`*.")


def parse_answers(text, round_qs, kind_of):
    """{q: (verdict1, verdict2, same, reason)} from the grader's answers.md.

    Only lines with a '|' are considered; the Q number is found with a regex search for
    Q followed by four digits anywhere in the first field, so a line that begins with the
    words "Answer line" still matches. The first valid line for a Q counts; later lines
    for it are ignored.
    """
    ans, seen = {}, set()
    for raw in text.splitlines():
        if "|" not in raw:
            continue
        parts = [p.strip().strip("`*") for p in raw.lstrip("-* ").split("|")]
        if not parts:
            continue
        m = re.search(r"Q\d{4}", parts[0])
        if not m:
            continue
        q = m.group(0)
        if q not in round_qs or q in seen:
            continue
        kind = kind_of.get(q)
        if kind == "finding":
            if len(parts) >= 3 and norm_verdict(parts[1]) in ("real", "not real", "cannot tell"):
                ans[q] = (norm_verdict(parts[1]), "", "", " | ".join(parts[2:]).strip())
                seen.add(q)
        elif kind == "pair":
            if (len(parts) >= 5 and norm_verdict(parts[1]) in ("real", "not real", "cannot tell")
                    and norm_verdict(parts[2]) in ("real", "not real", "cannot tell")
                    and norm_verdict(parts[3]) in ("same problem", "different problems")):
                ans[q] = (norm_verdict(parts[1]), norm_verdict(parts[2]), norm_verdict(parts[3]),
                          " | ".join(parts[4:]).strip())
                seen.add(q)
        elif kind == "known":
            if len(parts) >= 3 and norm_verdict(parts[1]) in ("caught", "partly", "missed"):
                ans[q] = (norm_verdict(parts[1]), "", "", " | ".join(parts[2:]).strip())
                seen.add(q)
    return ans


def run_grader(round_dir, model, logpath, limit):
    """Run the grader with round_dir as its working folder; return elapsed seconds.

    round_dir is passed as an absolute path, and the child gets that same absolute path
    as both its cwd and its PWD. opencode takes its working folder from the PWD
    environment variable rather than the subprocess cwd, so both must match.
    """
    cmd, shell = None, False
    if os.environ.get("GRADE_CMD"):
        cmd, shell = os.environ["GRADE_CMD"], True
    else:
        cmd = ["opencode", "run", "--model", model,
               "Read GRADE.md and do exactly what it says. Then stop."]
    round_dir = os.path.abspath(str(round_dir))
    env = os.environ.copy()
    env["PWD"] = round_dir
    started = time.time()
    with open(logpath, "w") as logf:
        proc = subprocess.Popen(cmd, cwd=round_dir, env=env, stdout=logf, stderr=subprocess.STDOUT,
                                shell=shell, start_new_session=True)
        try:
            proc.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
    return time.time() - started


OUTSIDE_NAMES = ("key.csv", "master.csv", "answers.csv", "state.csv",
                 "run-grade.py", "make-grading.py")


def outside_lines(logtext, trial_dir):
    """Return the opencode.log lines that show the grader looked outside its round folder.

    A line triggers when it names the absolute trial folder path and that path is not
    followed by /code (the round folder's only legal door into the trial folder), or when
    it names any file the grader must never touch (OUTSIDE_NAMES).
    """
    bad = []
    for line in logtext.splitlines():
        hit = False
        i = line.find(trial_dir)
        if i != -1 and not line[i + len(trial_dir):].startswith("/code"):
            hit = True
        if not hit:
            for name in OUTSIDE_NAMES:
                if name in line:
                    hit = True
                    break
        if hit:
            bad.append(line)
    return bad


def rewrite_state(path, rows):
    """rows: list of (q, status, tries); write temp file, then rename."""
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["q", "status", "tries"])
        w.writerows(rows)
    os.replace(tmp, path)


def main():
    if len(sys.argv) < 3:
        print("usage: python3 run-grade.py G MODEL [rounds] [minutes per round]")
        return 1
    G = sys.argv[1]
    model = sys.argv[2]
    max_rounds = int(sys.argv[3]) if len(sys.argv) > 3 else DEFAULT_ROUNDS
    minutes = int(sys.argv[4]) if len(sys.argv) > 4 else DEFAULT_MINUTES
    limit = float(os.environ["GRADE_LIMIT_SECONDS"]) if os.environ.get("GRADE_LIMIT_SECONDS") else minutes * 60
    quick_wait = int(os.environ.get("QUICK_WAIT", 300))

    top = Path(".")
    trial_dir = os.path.abspath(str(top))
    key = list(csv.DictReader(open(top / "grading" / G / "key.csv")))
    kind_of = {r["q"]: r["kind"] for r in key}
    item_of = {r["q"]: r["item"] for r in key}

    work = Path("..") / "review-grading" / ("grade-" + G)
    rounds_dir = work / "rounds"
    work.mkdir(parents=True, exist_ok=True)
    rounds_dir.mkdir(parents=True, exist_ok=True)

    state_path = work / "state.csv"
    if state_path.exists():
        rows = [[r["q"], r["status"], int(r["tries"])]
                for r in csv.DictReader(open(state_path))]
    else:
        rows = [[r["q"], "todo", 0] for r in key]
        rewrite_state(state_path, rows)

    answers_path = work / "answers.csv"
    if not answers_path.exists():
        with open(answers_path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["q", "item", "kind", "verdict1", "verdict2", "same", "reason", "round", "finished"])

    # Round number: next after the largest existing.
    existing = [int(p.name) for p in rounds_dir.iterdir() if p.is_dir() and p.name.isdigit()]
    next_round = (max(existing) + 1) if existing else 1

    done = sum(1 for r in rows if r[1] == "done")
    for n in range(next_round, max_rounds + 1):
        todos = sorted([r for r in rows if r[1] == "todo"], key=lambda r: r[0])
        if not todos:
            print("grader %s: finished, nothing left to do" % G)
            break
        qs = [r[0] for r in todos[:ROUND_Q]]
        rdir = rounds_dir / ("%04d" % n)
        rdir.mkdir()
        for q in qs:
            (rdir / (q + ".md")).write_text((top / "grading" / G / "pages" / (q + ".md")).read_text())
        (rdir / "GRADE.md").write_text((top / "GRADE.md").read_text())
        code_link = os.path.abspath("code")
        os.symlink(code_link, rdir / "code")

        elapsed = run_grader(rdir, model, rdir / "opencode.log", limit)

        logpath = rdir / "opencode.log"
        outside = outside_lines(logpath.read_text(errors="replace"), trial_dir) if logpath.exists() else []

        ansfile = rdir / "answers.md"
        answered = {}
        if not outside and ansfile.exists():
            answered = parse_answers(ansfile.read_text(errors="replace"), set(qs), kind_of)

        if outside:
            (rdir / "OUTSIDE.txt").write_text("\n".join(outside) + "\n")

        now = time.strftime("%H:%M")
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        for q in qs:
            row = next(r for r in rows if r[0] == q)
            if q in answered:
                v1, v2, same, reason = answered[q]
                with open(answers_path, "a", newline="") as f:
                    w = csv.writer(f)
                    w.writerow([q, item_of[q], kind_of[q], v1, v2, same, reason, "%04d" % n, stamp])
                row[1], row[2] = "done", row[2]
            else:
                row[2] += 1
                if row[2] >= MAX_TRIES:
                    row[1] = "failed"
        rewrite_state(state_path, rows)

        done = sum(1 for r in rows if r[1] == "done")
        left = sum(1 for r in rows if r[1] == "todo")
        failed = sum(1 for r in rows if r[1] == "failed")
        x, y = len(answered), len(qs)
        note = ", looked outside its folder" if outside else ""
        line = "grader %s round %d, %s: answered %d of %d; done %d, left %d, failed %d%s" % (
            G, n, now, x, y, done, left, failed, note)
        print(line)
        with open(work / "run.log", "a") as f:
            f.write(line + "\n")

        if elapsed < QUICK_SECONDS and x == 0:
            print("model not answering?")
            time.sleep(quick_wait)
        if n >= max_rounds:
            break
    else:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
