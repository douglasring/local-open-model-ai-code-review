#!/usr/bin/env python3
"""A third read of the files both reviewers called clean: one file per request, no tools.

Run from the trial folder:
    caffeinate -i python3 read-clean.py NAME MODEL [streams, default 4]

The files to read are the pile D rows of sample/key.csv (columns
item,pile,reviewer,file,line1,line2), in the order of the file: one file per request.
The system message is the text of READ.md; the user message is `File: PATH`, a blank
line, then every line of the file with its line number right-aligned in 6 columns and
two spaces. Files under code/ are opened read-only as text; nothing from them is run.

NAME names both the work folder ../review-grading/read-NAME/ and the output folder
NAME/ in the trial folder. The gateway address comes from JUDGE_URL, the key from the
file named in JUDGE_KEY_FILE; no model name, address or key is written into this file.
The key is never printed, logged or written anywhere, and never appears in an error
message.

Work folder (made on first run):
    state.csv    file,status,tries   (rewritten atomically under a lock after every file)
    raw/NNN-tryN.json   the reply body exactly as received, for every try, kept for good;
                        for a failed request a small JSON object with a short "error"
    run.log      the progress lines
    model.txt    the model name; one read folder is one model

When no file is todo any more, and only then, NAME/FINDINGS.md and NAME/WORKLIST.md
are written in the trial folder, in the form join.py and summarize.py read.
"""
import csv, json, os, re, socket, sys, threading
import urllib.error, urllib.request
from pathlib import Path

MAX_TRIES = 2           # 2 replies without a valid answer, then the file is failed
GATEWAY_FAILS = 8       # connect/timeout/non-200 failures in a row, then stop everything
PROGRESS_EVERY = 20     # files between progress lines
DEFAULT_STREAMS = 4
DEFAULT_TIMEOUT = 600   # seconds per request; JUDGE_TIMEOUT overrides
DEFAULT_URL = "http://<model server>/v1/chat/completions"
DEFAULT_KEY_FILE = "<key file>"
MAX_CHARS = 400000      # a file longer than this is not sent; its status is "too large"
MAX_FINDINGS = 5        # at most the first 5 kept findings per file
FINDING_RE = re.compile(r"^-\s*lines?\s*(\d+)\s*\|")
LEVELS = ("high", "medium", "low")

lock = threading.Lock()
cond = threading.Condition(lock)   # same lock as lock; used to wait for work
stop = threading.Event()
gateway_down = False
gateway_fails = 0                  # consecutive transport failures
in_flight = set()                  # files a worker is on right now
deferred = set()                   # files released without an answer, tried again later
terminal = 0                       # files that reached done, failed or too large this run


def log_and_print(work, line):
    print(line, flush=True)
    with open(work / "run.log", "a") as f:
        f.write(line + "\n")


def progress_line(name, model, rows):
    done = sum(1 for r in rows.values() if r[1] == "done")
    left = sum(1 for r in rows.values() if r[1] == "todo")
    failed = sum(1 for r in rows.values() if r[1] == "failed")
    return "read %s (%s): done %d, left %d, failed %d" % (name, model, done, left, failed)


def rewrite_state(state_path, rows):
    """rows: file -> [file, status, tries]; write temp file, then rename."""
    tmp = state_path.with_suffix(".tmp")
    with open(tmp, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "status", "tries"])
        for f in sorted(rows):
            w.writerow([f, rows[f][1], rows[f][2]])
    os.replace(tmp, state_path)


def read_key():
    path = Path(os.environ.get("JUDGE_KEY_FILE", DEFAULT_KEY_FILE)).expanduser()
    try:
        key = path.read_text().strip()
    except OSError:
        print("read-clean: cannot read key file %s" % path)
        return None
    if not key:
        print("read-clean: key file %s is empty" % path)
        return None
    return key


def next_raw(raw_dir, i, tries):
    """First unused raw/ name for this file's place in the list, from 001, starting at
    the file's next try number."""
    n = tries + 1
    while (raw_dir / ("%03d-try%d.json" % (i, n))).exists():
        n += 1
    return raw_dir / ("%03d-try%d.json" % (i, n))


def ask_gateway(url, key, model, system_text, file_text, timeout):
    """One request. Returns (True, reply bytes) or (False, short error text).

    Error texts are fixed and short: the key must never appear in one.
    """
    payload = {"model": model, "temperature": 0, "max_tokens": 8000, "stream": False,
               "messages": [{"role": "system", "content": system_text},
                            {"role": "user", "content": file_text}]}
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return True, resp.read()
    except urllib.error.HTTPError as e:
        return False, "HTTP %d" % e.code
    except (TimeoutError, socket.timeout):
        return False, "timed out"
    except urllib.error.URLError as e:
        if isinstance(e.reason, (TimeoutError, socket.timeout)):
            return False, "timed out"
        return False, "cannot connect"
    except Exception:
        return False, "request failed"


def content_of(body):
    """choices[0].message.content as a string, or "" if it is not there."""
    try:
        content = json.loads(body.decode("utf-8", "replace"))["choices"][0]["message"]["content"]
    except Exception:
        return ""
    return content if isinstance(content, str) else ""


def conf_level(field):
    """high, medium or low if the field holds one of those words, else ""."""
    for lvl in LEVELS:
        if re.search(r"\b%s\b" % lvl, field.lower()):
            return lvl
    return ""


def parse_reply(content, n_lines):
    """(kind, findings) for one reply: kind is "none" (no findings), "findings" (a
    non-empty list of kept findings) or "noanswer" (nothing usable).

    Code fence lines (starting with three backticks) are dropped first. If what is
    left, stripped and lower-cased with a trailing period removed, is "no findings",
    the file has none. Otherwise a line matching ^-\\s*lines?\\s*(\\d+)\\s*\\| starts a
    finding; its fields are split on | (line, type, severity, confidence), and the
    next lines starting with code: and why: (after leading spaces) belong to it. A
    finding is kept only if the line number is inside the file, the type is not empty,
    severity is a level, the confidence field holds a level, and code and why are both
    not empty. At most the first 5 are kept.
    """
    lines = [ln for ln in content.splitlines() if not ln.startswith("```")]
    rest = "\n".join(lines).strip().lower()
    if rest.endswith("."):
        rest = rest[:-1]
    if rest == "no findings":
        return "none", []
    found, cur = [], None
    for raw in lines:
        line = raw.strip()
        m = FINDING_RE.match(line)
        if m:
            parts = [p.strip() for p in line.split("|")]
            cur = {"line": int(m.group(1)),
                   "type": parts[1] if len(parts) > 1 else "",
                   "severity": parts[2].lower() if len(parts) > 2 else "",
                   "confidence": conf_level(parts[3]) if len(parts) > 3 else "",
                   "code": "", "why": ""}
            found.append(cur)
        elif cur is not None:
            low = line.lower()
            if low.startswith("code:"):
                text = line[5:].strip().replace("`", "").strip()
                if text and not cur["code"]:
                    cur["code"] = text
            elif low.startswith("why:"):
                text = line[4:].strip()
                if text and not cur["why"]:
                    cur["why"] = text
    kept = []
    for f in found:
        if not 1 <= f["line"] <= n_lines:
            continue
        if not f["type"] or f["severity"] not in LEVELS or not f["confidence"]:
            continue
        if not f["code"] or not f["why"]:
            continue
        kept.append(f)
        if len(kept) >= MAX_FINDINGS:
            break
    return ("findings" if kept else "noanswer"), kept


def count_lines(f):
    """The file's line count, 0 if it cannot be read."""
    try:
        return len(Path(f).read_text(errors="replace").splitlines())
    except OSError:
        return 0


def findings_for(i, f, raw_dir):
    """The kept findings for a done file, re-read from its latest saved reply.

    state.csv holds no findings, so the reply on disk is the only record; after an
    acceptance no further attempt happens, so the highest try number is the accepted one.
    """
    best, best_try = None, 0
    for p in raw_dir.glob("%03d-try*.json" % i):
        try:
            n = int(p.stem.rsplit("-try", 1)[1])
        except (IndexError, ValueError):
            continue
        if n > best_try:
            best, best_try = p, n
    if best is None:
        return []
    kind, kept = parse_reply(content_of(best.read_bytes()), count_lines(f))
    return kept if kind == "findings" else []


def process_file(i, f, ctx):
    """One attempt on one file: request, raw file, then state under the lock.

    A transport failure (cannot connect, timed out, status other than 200) counts toward
    the 8-in-a-row gateway stop but leaves the file's tries alone. A file of more than
    MAX_CHARS characters is never sent: its status becomes "too large" with no request.
    """
    global gateway_fails, gateway_down, terminal
    with lock:
        tries = ctx["rows"][f][2]
    raw_path = next_raw(ctx["raw_dir"], i, tries)
    text = Path(f).read_text(errors="replace")
    if len(text) > MAX_CHARS:
        with lock:
            row = ctx["rows"][f]
            row[1] = "too large"
            terminal += 1
            rewrite_state(ctx["state_path"], ctx["rows"])
            if terminal % PROGRESS_EVERY == 0:
                log_and_print(ctx["work"], progress_line(ctx["name"], ctx["model"], ctx["rows"]))
        return
    lines = text.splitlines()
    numbered = "\n".join("%6d  %s" % (n, line) for n, line in enumerate(lines, 1))
    user_text = "File: %s\n\n%s" % (f, numbered)
    ok, body = ask_gateway(ctx["url"], ctx["key"], ctx["model"], ctx["system_text"], user_text,
                           ctx["timeout"])
    if ok:
        raw_path.write_bytes(body)          # the reply body exactly as received
    else:
        raw_path.write_text(json.dumps({"error": body}))
    if not ok:
        with lock:
            gateway_fails += 1
            if gateway_fails >= GATEWAY_FAILS:
                gateway_down = True
                stop.set()
        return
    with lock:
        gateway_fails = 0
    kind, _ = parse_reply(content_of(body), len(lines))
    with lock:
        row = ctx["rows"][f]
        if kind != "noanswer":
            row[1] = "done"
            terminal += 1
        else:
            row[2] += 1
            if row[2] >= MAX_TRIES:
                row[1] = "failed"
                terminal += 1
            else:
                deferred.add(f)             # tried again later in the run
        rewrite_state(ctx["state_path"], ctx["rows"])
        if row[1] != "todo" and terminal % PROGRESS_EVERY == 0:   # only when a file just finished
            log_and_print(ctx["work"], progress_line(ctx["name"], ctx["model"], ctx["rows"]))


def note_script_error(i, f, ctx, e):
    """A file the script itself could not handle counts as a try with no answer."""
    global terminal
    with lock:
        raw_path = next_raw(ctx["raw_dir"], i, ctx["rows"][f][2])
        raw_path.write_text(json.dumps({"error": "script error"}))
        row = ctx["rows"][f]
        row[2] += 1
        if row[2] >= MAX_TRIES:
            row[1] = "failed"
            terminal += 1
        rewrite_state(ctx["state_path"], ctx["rows"])
    log_and_print(ctx["work"], "read %s (%s): %s script error: %s"
                  % (ctx["name"], ctx["model"], f, e.__class__.__name__))


def pick(ctx):
    """First todo file in list order that no worker is on; falls back to deferred files."""
    with lock:
        rows = ctx["rows"]
        for i, f in ctx["items"]:
            if rows[f][1] == "todo" and f not in in_flight and f not in deferred:
                in_flight.add(f)
                return i, f
        for i, f in ctx["items"]:
            if rows[f][1] == "todo" and f not in in_flight:
                deferred.discard(f)
                in_flight.add(f)
                return i, f
        return None, None


def worker(ctx):
    while not stop.is_set():
        picked = pick(ctx)
        if picked[0] is not None:
            i, f = picked
            try:
                process_file(i, f, ctx)
            except Exception as e:
                note_script_error(i, f, ctx, e)
            finally:
                with cond:
                    in_flight.discard(f)
                    cond.notify_all()
            continue
        with cond:
            if not any(r[1] == "todo" for r in ctx["rows"].values()):
                return
            cond.wait(0.2)


def write_outputs(name, items, rows, raw_dir):
    """NAME/FINDINGS.md and NAME/WORKLIST.md in the trial folder; called only when no
    file is todo. Failed and too large files get no entry and a [!] worklist line."""
    root = Path(name)
    root.mkdir(parents=True, exist_ok=True)
    entries, worklist = [], []
    n_read = n_with = n_find = 0
    for i, f in items:
        if rows[f][1] != "done":
            worklist.append("[!] %s (stuck, skipped)" % f)
            continue
        n_read += 1
        worklist.append("[x] %s" % f)
        kept = findings_for(i, f, raw_dir)
        if kept:
            n_with += 1
            lines = ["## %s" % f]
            for r in kept:
                lines.append("- line %d | %s | %s | confidence: %s"
                             % (r["line"], r["type"], r["severity"], r["confidence"]))
                lines.append("  code: `%s`" % r["code"])
                lines.append("  why: %s" % r["why"])
            entries.append("\n".join(lines))
            n_find += len(kept)
        else:
            entries.append("## %s: no findings" % f)
    (root / "FINDINGS.md").write_text(("\n\n".join(entries) + "\n") if entries else "")
    (root / "WORKLIST.md").write_text("".join(l + "\n" for l in worklist))
    return n_read, n_with, n_find


def main():
    if len(sys.argv) < 3:
        print("usage: python3 read-clean.py NAME MODEL [streams]")
        return 1
    name, model = sys.argv[1], sys.argv[2]
    streams = max(1, int(sys.argv[3])) if len(sys.argv) > 3 else DEFAULT_STREAMS
    url = os.environ.get("JUDGE_URL", DEFAULT_URL)
    timeout = float(os.environ.get("JUDGE_TIMEOUT", DEFAULT_TIMEOUT))

    key = read_key()
    if key is None:
        return 1

    key_csv = Path("sample") / "key.csv"
    if not key_csv.is_file():
        print("read-clean: no %s" % key_csv)
        return 1
    with open(key_csv, newline="") as f:
        spec_rows = list(csv.DictReader(f))
    d_rows = [r["file"] for r in spec_rows if r.get("pile") == "D"]
    if not d_rows:
        print("read-clean: no pile D rows in %s" % key_csv)
        return 1
    items = list(enumerate(d_rows, 1))          # (place in the list from 001, file)
    system_text = Path("READ.md").read_text()

    work = Path("..") / "review-grading" / ("read-" + name)
    raw_dir = work / "raw"
    work.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(exist_ok=True)
    state_path = work / "state.csv"

    # One read folder is one model.
    model_path = work / "model.txt"
    if model_path.is_file():
        held = model_path.read_text(errors="replace").strip()
        if held and held != model:
            print("read-clean: %s already holds results for %s, not %s; "
                  "one read folder is one model" % (work, held, model))
            return 1
    model_path.write_text(model + "\n")

    rows = {}
    if state_path.exists():
        with open(state_path, newline="") as f:
            for r in csv.DictReader(f):
                rows[r["file"]] = [r["file"], r["status"], int(r["tries"])]
    for _, f in items:
        if f not in rows:
            rows[f] = [f, "todo", 0]
    rewrite_state(state_path, rows)

    ctx = {"name": name, "model": model, "url": url, "key": key, "timeout": timeout,
           "system_text": system_text, "items": items, "rows": rows, "work": work,
           "state_path": state_path, "raw_dir": raw_dir}

    print("read %s (%s): %d files, done %d, left %d, failed %d"
          % (name, model, len(items),
             sum(1 for r in rows.values() if r[1] == "done"),
             sum(1 for r in rows.values() if r[1] == "todo"),
             sum(1 for r in rows.values() if r[1] == "failed")), flush=True)

    threads = [threading.Thread(target=worker, args=(ctx,), daemon=True)
               for _ in range(streams)]
    for t in threads:
        t.start()
    try:
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        stop.set()
        print("read %s (%s): stopped" % (name, model), flush=True)
        return 130
    if gateway_down:
        msg = "read %s (%s): gateway not answering, stopping" % (name, model)
        print(msg, flush=True)
        with open(work / "run.log", "a") as f:
            f.write(msg + "\n")
        return 2
    log_and_print(work, progress_line(name, model, rows))
    if any(r[1] == "todo" for r in rows.values()):
        print("read %s (%s): files still todo; the two output files are written "
              "when no file is todo any more" % (name, model), flush=True)
        return 1
    n_read, n_with, n_find = write_outputs(name, items, rows, raw_dir)
    n_failed = sum(1 for r in rows.values() if r[1] == "failed")
    n_large = sum(1 for r in rows.values() if r[1] == "too large")
    log_and_print(work, "read %s (%s): %d files read, %d with findings, %d findings, "
                        "%d failed%s"
                  % (name, model, n_read, n_with, n_find, n_failed,
                     (", %d too large" % n_large) if n_large else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
