#!/usr/bin/env python3
"""Send the bucket requests to a model, pass by pass, and save the answers.

Run from the trial folder:
    caffeinate -i python3 bucket-run.py NAME MODEL [buckets file] [passes] [streams]

NAME is a short label for the run. MODEL is the model name the gateway expects.
The buckets file defaults to groups/buckets.csv, passes to 3, streams (requests
in flight at once) to 2. The code is read from the folder named in the
environment variable RUN_CODE (default code). The gateway address comes from
JUDGE_URL, the key from the file named in JUDGE_KEY_FILE (as in judge.py); the
key is never printed, logged or written, and never appears in an error message.

One job is one piece of one bucket in one pass. Jobs are done pass by pass: all
of pass 1, then pass 2, then pass 3, each in buckets.csv order. The request is
one user message: the text of OPENING.md, a blank line, each file of the piece
as a line "=== FILE: path ===" followed by its lines, each as its line number,
a tab, the line, then a blank line and the text of ANSWER.md. A file listed
twice in a piece is sent once. The files' order is shuffled with seed
pass * 10000000 + (the piece's place in buckets.csv, counted from 1); the
place is the piece's position among the pieces of buckets.csv in file order.
Temperature 0, max_tokens 100000, no tools, timeout 60 minutes (JUDGE_TIMEOUT
overrides, seconds).

Work folder ../review-grading/run-NAME/ (made on first run):
    requests/<job>.txt  exactly what was sent (written once; if one already
                        exists with other words, the run stops)
    replies/<job>.txt   the reply text (written once; a job whose reply file
                        exists is skipped, so a stopped run can be started again)
    raw/<job>.json      the whole server answer, exactly as received; for a
                        failed job a small JSON object with "error"
    jobs.csv   job,bucket,piece,pass,files,chars,seconds,prompt_tokens,
               completion_tokens,finish_reason,status; one row added per
               finished job; files are the paths sent, ";"-separated, in the
               order sent
    model.txt  the model name
    fingerprint.txt  the SHA-256 of OPENING.md, ANSWER.md, the buckets file
               and this script, the model name, the settings and the start time
    run.log    the progress lines

<job> is B<bucket>-P<piece>-R<pass>. A different MODEL, or a fingerprint that
differs from the folder's (other than the start time), is refused: a run is
never continued with changed words, buckets or script. A failed job is tried
once more, then recorded as failed with the server's message (in run.log and
raw/), and the run goes on. Python 3, standard library only. Same inputs, same
requests. Nothing here names any program. Nothing is ever overwritten.
"""
import csv, hashlib, json, os, random, socket, sys, threading, time
import urllib.error, urllib.request
from pathlib import Path

MAX_TRIES = 2            # a failed job is tried once more
DEFAULT_PASSES = 3
DEFAULT_STREAMS = 2
DEFAULT_BUCKETS = "groups/buckets.csv"
DEFAULT_CODE = "code"    # the RUN_CODE environment variable overrides
DEFAULT_URL = "http://<model server>/v1/chat/completions"
DEFAULT_KEY_FILE = "<key file>"
DEFAULT_TIMEOUT = 3600   # seconds per request; JUDGE_TIMEOUT overrides
MAX_TOKENS = 100000
PROGRESS_EVERY = 50      # finished jobs between progress lines
SEED_PER_PASS = 10000000
# Settings fixed on made-up code on Nov 23. All are written into fingerprint.txt,
# so a run cannot be continued with different ones.
TEMP = float(os.environ.get("RUN_TEMP", 0))                       # temperature
THINKING_OFF = os.environ.get("RUN_THINKING", "").lower() == "off"  # ask the model not to think first
SKIP_OVER = int(os.environ.get("RUN_SKIP_OVER", 0))               # tokens (characters / 3); 0: send everything

lock = threading.Lock()
stop = threading.Event()
finished = 0             # jobs finished this run, only under the lock


def log_and_print(work, line):
    print(line, flush=True)
    with open(work / "run.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def read_key():
    """The key from JUDGE_KEY_FILE; never printed, logged or written anywhere."""
    path = Path(os.environ.get("JUDGE_KEY_FILE", DEFAULT_KEY_FILE)).expanduser()
    try:
        key = path.read_text(encoding="utf-8").strip()
    except OSError:
        print("bucket-run: cannot read key file %s" % path)
        return None
    if not key:
        print("bucket-run: key file %s is empty" % path)
        return None
    return key


def sha256_of(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint_lines(model, buckets_path, passes):
    """The pinned lines of fingerprint.txt, without the start time."""
    return [
        "model %s" % model,
        "opening %s" % sha256_of(Path("OPENING.md")),
        "answer %s" % sha256_of(Path("ANSWER.md")),
        "buckets %s" % sha256_of(buckets_path),
        "script %s" % sha256_of(Path(__file__).resolve()),
        "settings buckets=%s passes=%d temperature=%g thinking=%s skip_over=%d max_tokens=%d" % (
            buckets_path, passes, TEMP, "off" if THINKING_OFF else "model", SKIP_OVER, MAX_TOKENS),
    ]


def load_pieces(buckets_path):
    """Pieces in buckets.csv order: [(bucket, piece, place, [file, ...])].

    buckets.csv has one row per file per piece (bucket,sort,name,piece,pieces,
    file,role,why). A piece's files are those of its rows, each kept once in
    first-appearance order. place is the piece's position among the pieces of
    buckets.csv in file order, counted from 1.
    """
    pieces = []
    index_of = {}
    with open(buckets_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row["bucket"], row["piece"])
            if key in index_of:
                files = pieces[index_of[key]][3]
                if row["file"] not in files:
                    files.append(row["file"])
            else:
                pieces.append((row["bucket"], row["piece"], len(pieces) + 1, [row["file"]]))
                index_of[key] = len(pieces) - 1
    return pieces


def build_jobs(pieces, passes):
    """[(name, bucket, piece, place, pass, files)], pass by pass, buckets.csv order."""
    jobs = []
    for p in range(1, passes + 1):
        for bucket, piece, place, files in pieces:
            jobs.append(("B%s-P%s-R%d" % (bucket, piece, p),
                         bucket, piece, place, p, list(files)))
    return jobs


def request_text(opening, answer, code_dir, files, seed):
    """(exactly what is sent, the paths in the order sent).

    The text of OPENING.md, a blank line, each file as a line
    "=== FILE: path ===" followed by its lines, each as its line number, a tab,
    the line, then a blank line and the text of ANSWER.md. The files' order is
    shuffled with the seed (same seed, same order, on any machine).
    """
    order = list(files)
    random.Random(seed).shuffle(order)
    lines = [opening.rstrip("\n"), ""]
    for path in order:
        lines.append("=== FILE: %s ===" % path)
        text = (code_dir / path).read_text(encoding="utf-8", errors="replace")
        # Lines end at a newline only (as an editor counts them), so the numbers
        # shown match the file; splitlines() would also break on form feeds.
        rows = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        if rows and rows[-1] == "":
            rows.pop()
        for n, line in enumerate(rows, 1):
            lines.append("%d\t%s" % (n, line))
    return "\n".join(lines) + "\n\n" + answer, order


def ask_gateway(url, key, model, text, timeout):
    """One request. Returns (True, reply bytes) or (False, short error text).

    Error texts are fixed and short; the key must never appear in one.
    """
    payload = {"model": model, "temperature": TEMP, "max_tokens": MAX_TOKENS,
               "stream": False, "messages": [{"role": "user", "content": text}]}
    if THINKING_OFF:  # the two models name the switch differently; each ignores the other's
        payload["chat_template_kwargs"] = {"enable_thinking": False, "thinking": False}
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return True, resp.read()
    except urllib.error.HTTPError as e:
        # The server's own words, cut short and on one line.
        try:
            said = e.read(600).decode("utf-8", "replace")
        except Exception:
            said = ""
        said = " ".join(said.split())[:300]
        return False, ("HTTP %d: %s" % (e.code, said)) if said else "HTTP %d" % e.code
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


def has_choice(body):
    """True when the server's answer holds a reply (choices[0].message)."""
    try:
        return isinstance(json.loads(body.decode("utf-8", "replace"))["choices"][0]["message"], dict)
    except Exception:
        return False


def _finish(body):
    """finish_reason sits on the choice, not inside its message (as in size-run.py)."""
    try:
        return body["choices"][0].get("finish_reason") or ""
    except (KeyError, IndexError, TypeError, AttributeError):
        return ""


def tokens_of(body):
    """(prompt_tokens, completion_tokens, finish_reason) from the server's usage,
    or (0, 0, "") if they are not there."""
    try:
        j = json.loads(body.decode("utf-8", "replace"))
        use = j.get("usage", {}) or {}
        return (int(use.get("prompt_tokens", 0) or 0),
                int(use.get("completion_tokens", 0) or 0),
                str(_finish(j)))
    except Exception:
        return 0, 0, ""


def counts(ctx):
    """(done, failed, left) over every job of the run.

    done: the job's reply file exists. failed: its newest row in jobs.csv says
    failed and no reply file exists. left: the rest.
    """
    failed_jobs = set()
    if ctx["jobs_path"].exists():
        with open(ctx["jobs_path"], newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("status") == "failed":
                    failed_jobs.add(r["job"])
    done = failed = big = 0
    for job in ctx["jobs"]:
        if (ctx["replies"] / (job[0] + ".txt")).exists():
            done += 1
        elif (ctx["toobig"] / (job[0] + ".txt")).exists():
            big += 1
        elif job[0] in failed_jobs:
            failed += 1
    ctx["big"] = big
    return done, failed, len(ctx["jobs"]) - done - failed - big


def progress_line(ctx):
    done, failed, left = counts(ctx)
    return "bucket-run %s (%s): done %d, failed %d, too big to send %d, left %d" % (
        ctx["name"], ctx["model"], done, failed, ctx.get("big", 0), left)


def record(ctx, name, bucket, piece, p, files, chars, seconds, prompt, comp, finish, status):
    """One row added per finished job; every 50th, a line with done, failed, left."""
    global finished
    with lock:
        with open(ctx["jobs_path"], "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([name, bucket, piece, p, files, chars, round(seconds, 1),
                                    prompt, comp, finish, status])
        finished += 1
        if finished % PROGRESS_EVERY == 0:
            log_and_print(ctx["work"], progress_line(ctx))


def pick(ctx):
    """The next job whose reply file does not exist, in order; None when none is left."""
    with lock:
        while ctx["next"] < len(ctx["jobs"]):
            job = ctx["jobs"][ctx["next"]]
            ctx["next"] += 1
            if not ((ctx["replies"] / (job[0] + ".txt")).exists()
                    or (ctx["toobig"] / (job[0] + ".txt")).exists()):
                return job
        return None


def process_job(job, ctx):
    """One job: request file, request, raw and reply files, then the row.

    A failed job is tried once more. A job whose request file already exists
    with other words stops the run: nothing is ever overwritten.
    """
    name, bucket, piece, place, p, files = job
    reply_path = ctx["replies"] / (name + ".txt")
    raw_path = ctx["raw"] / (name + ".json")
    request_path = ctx["requests"] / (name + ".txt")
    started = time.time()
    try:
        text, sent = request_text(ctx["opening"], ctx["answer"], ctx["code"], files,
                                  p * SEED_PER_PASS + place)
    except OSError as e:
        error = "cannot read code file (%s)" % e.__class__.__name__
        log_and_print(ctx["work"], "bucket-run %s: %s failed (%s)" % (ctx["name"], name, error))
        raw_path.write_text(json.dumps({"error": error}), encoding="utf-8")
        record(ctx, name, bucket, piece, p, "", 0, 0.0, 0, 0, "", "failed")
        return
    if SKIP_OVER and len(text) / 3 > SKIP_OVER:
        # Larger than any read a model finished in the size test: set aside by name, not sent.
        marker = ctx["toobig"] / (name + ".txt")
        if not marker.exists():
            marker.write_text("%d characters; files: %s\n" % (len(text), ";".join(sent)),
                              encoding="utf-8")
        log_and_print(ctx["work"], "bucket-run %s: %s too big to send (%d characters); set aside"
                      % (ctx["name"], name, len(text)))
        record(ctx, name, bucket, piece, p, ";".join(sent), len(text), 0.0, 0, 0, "", "too big")
        return
    if request_path.exists():
        if request_path.read_text(encoding="utf-8") != text:
            log_and_print(ctx["work"],
                          "bucket-run %s: %s already has a request file with other words; "
                          "stopping (nothing is ever overwritten)" % (ctx["name"], name))
            stop.set()
            return
    else:
        request_path.write_text(text, encoding="utf-8")
    ok, body, error = False, None, ""
    first_cut = None
    for sending in (1, 2):      # an answer cut off at the ceiling is sent once more
        ok, body = False, None
        for attempt in range(MAX_TRIES):
            ok, body = ask_gateway(ctx["url"], ctx["key"], ctx["model"], text, ctx["timeout"])
            if ok and has_choice(body):
                break
            if ok:   # the server answered, but with no reply in it
                said = " ".join(body[:600].decode("utf-8", "replace").split())[:300]
                ok, body = False, "no reply in the answer: %s" % said
            error = body
            log_and_print(ctx["work"], "bucket-run %s: %s try %d failed (%s)"
                          % (ctx["name"], name, attempt + 1, error))
        if not ok or sending == 2 or tokens_of(body)[2] != "length":
            break
        first_cut = body
        cut_path = ctx["raw"] / (name + ".cut-1.json")
        if not cut_path.exists():
            cut_path.write_bytes(body)      # the cut-off answer is kept, never replaced
        log_and_print(ctx["work"], "bucket-run %s: %s cut off at the ceiling; sending once more"
                      % (ctx["name"], name))
    if not ok and first_cut is not None:    # the second sending failed: keep the cut-off answer
        ok, body = True, first_cut
    seconds = time.time() - started
    if ok:
        raw_path.write_bytes(body)          # the whole server answer, as received
        prompt, comp, finish = tokens_of(body)
        if not reply_path.exists():
            reply_path.write_text(content_of(body), encoding="utf-8")  # written once
        status = "cut off" if finish == "length" else "ok"
        log_and_print(ctx["work"], "bucket-run %s: %s %s (%.1fs, %d prompt, %d completion, %s)"
                      % (ctx["name"], name, status, seconds, prompt, comp, finish))
    else:
        raw_path.write_text(json.dumps({"error": error}), encoding="utf-8")
        prompt = comp = 0
        finish = ""
        status = "failed"
        log_and_print(ctx["work"], "bucket-run %s: %s failed (%s); recorded and continuing"
                      % (ctx["name"], name, error))
    record(ctx, name, bucket, piece, p, ";".join(sent), len(text), seconds, prompt, comp,
           finish, status)


def note_script_error(job, ctx, e):
    """A job the script itself could not handle is recorded as failed."""
    name, bucket, piece, place, p, files = job
    try:
        (ctx["raw"] / (name + ".json")).write_text(json.dumps({"error": "script error"}),
                                                   encoding="utf-8")
    except OSError:
        pass
    log_and_print(ctx["work"], "bucket-run %s: %s script error: %s"
                  % (ctx["name"], name, e.__class__.__name__))
    record(ctx, name, bucket, piece, p, "", 0, 0.0, 0, 0, "", "failed")


def worker(ctx):
    while not stop.is_set():
        job = pick(ctx)
        if job is None:
            return
        try:
            process_job(job, ctx)
        except Exception as e:
            note_script_error(job, ctx, e)


def main():
    if len(sys.argv) < 3 or len(sys.argv) > 6:
        print("usage: python3 bucket-run.py NAME MODEL [buckets file] [passes] [streams]")
        return 1
    name, model = sys.argv[1], sys.argv[2]
    buckets_path = Path(sys.argv[3] if len(sys.argv) > 3 else DEFAULT_BUCKETS)
    try:
        passes = int(sys.argv[4]) if len(sys.argv) > 4 else DEFAULT_PASSES
        streams = int(sys.argv[5]) if len(sys.argv) > 5 else DEFAULT_STREAMS
    except ValueError:
        print("bucket-run: passes and streams must be whole numbers")
        return 1
    if passes < 1 or streams < 1:
        print("bucket-run: passes and streams must be at least 1")
        return 1
    url = os.environ.get("JUDGE_URL", DEFAULT_URL)
    timeout = float(os.environ.get("JUDGE_TIMEOUT", DEFAULT_TIMEOUT))

    key = read_key()
    if key is None:
        return 1

    for needed in (buckets_path, Path("OPENING.md"), Path("ANSWER.md")):
        if not needed.is_file():
            print("bucket-run: no %s" % needed)
            return 1
    code = Path(os.environ.get("RUN_CODE", DEFAULT_CODE))
    pieces = load_pieces(buckets_path)
    if not pieces:
        print("bucket-run: %s holds no pieces" % buckets_path)
        return 1
    jobs = build_jobs(pieces, passes)

    work = Path("..") / "review-grading" / ("run-" + name)
    requests_dir = work / "requests"
    replies = work / "replies"
    raw = work / "raw"
    work.mkdir(parents=True, exist_ok=True)
    requests_dir.mkdir(exist_ok=True)
    replies.mkdir(exist_ok=True)
    raw.mkdir(exist_ok=True)
    toobig = work / "toobig"
    toobig.mkdir(exist_ok=True)

    # One run folder is one model.
    model_path = work / "model.txt"
    if model_path.exists():
        existing = model_path.read_text(encoding="utf-8").strip()
        if existing and existing != model:
            print("bucket-run: %s already holds answers for %s, not %s; one folder is one model"
                  % (work, existing, model))
            return 1
    else:
        model_path.write_text(model + "\n", encoding="utf-8")

    # The fingerprint pins the model, the words, the buckets, the script and the
    # settings; on a restart only the start time may differ.
    fingerprint_path = work / "fingerprint.txt"
    pinned = fingerprint_lines(model, buckets_path, passes)
    if fingerprint_path.exists():
        old = [l for l in fingerprint_path.read_text(encoding="utf-8").splitlines()
               if not l.startswith("start ")]
        if old != pinned:
            field = "fingerprint"
            for old_line, new_line in zip(old, pinned):
                if old_line != new_line:
                    field = old_line.split(" ", 1)[0]
                    break
            print("bucket-run: %s was started with a different %s; a run is never continued"
                  " with changed words, buckets or script" % (work, field))
            return 1
    else:
        with open(fingerprint_path, "w", encoding="utf-8") as f:
            f.write("\n".join(pinned) + "\n")
            f.write("start %s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))

    jobs_path = work / "jobs.csv"
    if not jobs_path.exists():
        with open(jobs_path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(["job", "bucket", "piece", "pass", "files", "chars",
                                    "seconds", "prompt_tokens", "completion_tokens",
                                    "finish_reason", "status"])

    ctx = {"name": name, "model": model, "url": url, "key": key, "timeout": timeout,
           "code": code, "opening": Path("OPENING.md").read_text(encoding="utf-8"),
           "answer": Path("ANSWER.md").read_text(encoding="utf-8"),
           "jobs": jobs, "next": 0, "work": work, "requests": requests_dir,
           "replies": replies, "raw": raw, "toobig": toobig, "jobs_path": jobs_path}

    done, failed, left = counts(ctx)
    log_and_print(work, "bucket-run %s (%s): %d jobs, done %d, failed %d, too big to send %d, left %d"
                  % (name, model, len(jobs), done, failed, ctx.get("big", 0), left))
    log_and_print(work, "bucket-run %s: temperature %g, thinking %s, set aside over %d tokens, "
                  "answer ceiling %d, %d at once"
                  % (name, TEMP, "off" if THINKING_OFF else "as the model chooses", SKIP_OVER,
                     MAX_TOKENS, streams))

    threads = [threading.Thread(target=worker, args=(ctx,), daemon=True)
               for _ in range(streams)]
    for t in threads:
        t.start()
    try:
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        stop.set()
        print("bucket-run %s (%s): stopped" % (name, model), flush=True)
        return 130
    log_and_print(work, progress_line(ctx))
    return 1 if stop.is_set() else 0


if __name__ == "__main__":
    sys.exit(main())

