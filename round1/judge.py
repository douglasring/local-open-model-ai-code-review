#!/usr/bin/env python3
"""Judge the grading pages without tools: one page per request, one answer line back.

Run from the trial folder:
    caffeinate -i python3 judge.py G MODEL [streams, default 4]

G is a folder under grading/ (its key.csv and pages/). The gateway address comes from
JUDGE_URL, the key from the file named in JUDGE_KEY_FILE; no model name, address or key
is written into this file. The key is never printed, logged or written anywhere, and
never appears in an error message. Nothing under code/ is ever opened.

Work folder ../review-grading/judge-G/ (made on first run):
    state.csv    q,status,tries   (rewritten atomically under a lock after every page)
    answers.csv  q,item,kind,verdict1,verdict2,same,reason,model,seconds,finished (append only)
    raw/Qnnnn-tryN.json   the reply body exactly as received, for every try, kept for good;
                          for a failed request a small JSON object with a short "error"
    run.log      the progress lines
"""
import csv, importlib.util, json, os, socket, sys, threading, time
import urllib.error, urllib.request
from pathlib import Path

MAX_TRIES = 2           # 200 replies without a valid answer, then the page is failed
GATEWAY_FAILS = 8       # connect/timeout/non-200 failures in a row, then stop everything
PROGRESS_EVERY = 20     # pages between progress lines
DEFAULT_STREAMS = 4
DEFAULT_TIMEOUT = 300   # seconds per request; JUDGE_TIMEOUT overrides
DEFAULT_URL = "http://<model server>/v1/chat/completions"
DEFAULT_KEY_FILE = "<key file>"

lock = threading.Lock()
cond = threading.Condition(lock)   # same lock as lock; used to wait for work
stop = threading.Event()
gateway_down = False
gateway_fails = 0                  # consecutive transport failures
in_flight = set()                  # pages a worker is on right now
deferred = set()                   # pages released without an answer, tried again later
terminal = 0                       # pages that reached done or failed this run


def log_and_print(work, line):
    print(line, flush=True)
    with open(work / "run.log", "a") as f:
        f.write(line + "\n")


def progress_line(G, model, rows):
    done = sum(1 for r in rows.values() if r[1] == "done")
    left = sum(1 for r in rows.values() if r[1] == "todo")
    failed = sum(1 for r in rows.values() if r[1] == "failed")
    return "judge %s (%s): done %d, left %d, failed %d" % (G, model, done, left, failed)


def rewrite_state(state_path, rows):
    """rows: q -> [q, status, tries]; write temp file, then rename."""
    tmp = state_path.with_suffix(".tmp")
    with open(tmp, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["q", "status", "tries"])
        for q in sorted(rows):
            w.writerow([q, rows[q][1], rows[q][2]])
    os.replace(tmp, state_path)


def load_parser():
    """parse_answers from run-grade.py in the trial folder; no second parser."""
    spec = importlib.util.spec_from_file_location("run_grade", Path("run-grade.py").resolve())
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.parse_answers


def read_key():
    path = Path(os.environ.get("JUDGE_KEY_FILE", DEFAULT_KEY_FILE)).expanduser()
    try:
        key = path.read_text().strip()
    except OSError:
        print("judge: cannot read key file %s" % path)
        return None
    if not key:
        print("judge: key file %s is empty" % path)
        return None
    return key


def next_raw(raw_dir, q, tries):
    """First unused raw/ name for this page, starting at the page's next try number."""
    n = tries + 1
    while (raw_dir / ("%s-try%d.json" % (q, n))).exists():
        n += 1
    return raw_dir / ("%s-try%d.json" % (q, n))


def ask_gateway(url, key, model, system_text, page_text, timeout):
    """One request. Returns (True, reply bytes) or (False, short error text).

    Error texts are fixed and short: the key must never appear in one.
    """
    payload = {"model": model, "temperature": 0, "max_tokens": 8000, "stream": False,
               "messages": [{"role": "system", "content": system_text},
                            {"role": "user", "content": page_text}]}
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


def process_page(q, ctx):
    """One attempt on one page: request, raw file, then state and answers under the lock.

    A transport failure (cannot connect, timed out, status other than 200) counts toward
    the 8-in-a-row gateway stop but leaves the page's tries alone.
    """
    global gateway_fails, gateway_down, terminal
    with lock:
        tries = ctx["rows"][q][2]
    raw_path = next_raw(ctx["raw_dir"], q, tries)
    page_text = (ctx["pages_dir"] / (q + ".md")).read_text()
    started = time.time()
    ok, body = ask_gateway(ctx["url"], ctx["key"], ctx["model"], ctx["system_text"], page_text,
                           ctx["timeout"])
    seconds = time.time() - started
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
    got = ctx["parse"](content_of(body), {q}, {q: ctx["kind_of"][q]})
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with lock:
        row = ctx["rows"][q]
        if q in got:
            v1, v2, same, reason = got[q]
            with open(ctx["answers_path"], "a", newline="") as f:
                csv.writer(f).writerow([q, ctx["item_of"][q], ctx["kind_of"][q], v1, v2, same,
                                        reason, ctx["model"], round(seconds, 1), stamp])
            row[1] = "done"
            terminal += 1
        else:
            row[2] += 1
            if row[2] >= MAX_TRIES:
                row[1] = "failed"
                terminal += 1
            else:
                deferred.add(q)             # tried again later in the run
        rewrite_state(ctx["state_path"], ctx["rows"])
        if row[1] != "todo" and terminal % PROGRESS_EVERY == 0:   # only when a page just finished
            log_and_print(ctx["work"], progress_line(ctx["G"], ctx["model"], ctx["rows"]))


def note_script_error(q, ctx, e):
    """A page the script itself could not handle counts as a try with no answer."""
    global terminal
    with lock:
        raw_path = next_raw(ctx["raw_dir"], q, ctx["rows"][q][2])
        raw_path.write_text(json.dumps({"error": "script error"}))
        row = ctx["rows"][q]
        row[2] += 1
        if row[2] >= MAX_TRIES:
            row[1] = "failed"
            terminal += 1
        rewrite_state(ctx["state_path"], ctx["rows"])
    log_and_print(ctx["work"], "judge %s (%s): %s script error: %s"
                  % (ctx["G"], ctx["model"], q, e.__class__.__name__))


def pick(ctx):
    """First todo page in Q order that no worker is on; falls back to deferred pages."""
    with lock:
        rows = ctx["rows"]
        for q in ctx["order"]:
            if rows[q][1] == "todo" and q not in in_flight and q not in deferred:
                in_flight.add(q)
                return q
        for q in ctx["order"]:
            if rows[q][1] == "todo" and q not in in_flight:
                deferred.discard(q)
                in_flight.add(q)
                return q
        return None


def worker(ctx):
    while not stop.is_set():
        q = pick(ctx)
        if q is not None:
            try:
                process_page(q, ctx)
            except Exception as e:
                note_script_error(q, ctx, e)
            finally:
                with cond:
                    in_flight.discard(q)
                    cond.notify_all()
            continue
        with cond:
            if not any(r[1] == "todo" for r in ctx["rows"].values()):
                return
            cond.wait(0.2)


def main():
    if len(sys.argv) < 3:
        print("usage: python3 judge.py G MODEL [streams]")
        return 1
    G, model = sys.argv[1], sys.argv[2]
    streams = max(1, int(sys.argv[3])) if len(sys.argv) > 3 else DEFAULT_STREAMS
    url = os.environ.get("JUDGE_URL", DEFAULT_URL)
    timeout = float(os.environ.get("JUDGE_TIMEOUT", DEFAULT_TIMEOUT))

    key = read_key()
    if key is None:
        return 1
    try:
        parse = load_parser()
    except Exception as e:
        print("judge: cannot load run-grade.py (%s)" % e.__class__.__name__)
        return 1

    grading = Path("grading") / G
    if not (grading / "key.csv").is_file():
        print("judge: no %s" % (grading / "key.csv"))
        return 1
    with open(grading / "key.csv", newline="") as f:
        spec_rows = list(csv.DictReader(f))
    kind_of = {r["q"]: r["kind"] for r in spec_rows}
    item_of = {r["q"]: r["item"] for r in spec_rows}
    order = [r["q"] for r in spec_rows]
    system_text = Path("JUDGE.md").read_text()

    work = Path("..") / "review-grading" / ("judge-" + G)
    raw_dir = work / "raw"
    work.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(exist_ok=True)
    state_path = work / "state.csv"
    answers_path = work / "answers.csv"

    # One judge folder is one model.
    if answers_path.exists():
        with open(answers_path, newline="") as f:
            for r in csv.DictReader(f):
                if r.get("model") and r["model"] != model:
                    print("judge: %s already holds answers for %s, not %s; "
                          "one judge folder is one model" % (work, r["model"], model))
                    return 1

    rows = {}
    if state_path.exists():
        with open(state_path, newline="") as f:
            for r in csv.DictReader(f):
                rows[r["q"]] = [r["q"], r["status"], int(r["tries"])]
    for q in order:
        if q not in rows:
            rows[q] = [q, "todo", 0]
    rewrite_state(state_path, rows)

    if not answers_path.exists():
        with open(answers_path, "w", newline="") as f:
            csv.writer(f).writerow(["q", "item", "kind", "verdict1", "verdict2", "same",
                                    "reason", "model", "seconds", "finished"])

    ctx = {"G": G, "model": model, "url": url, "key": key, "timeout": timeout,
           "system_text": system_text, "parse": parse, "kind_of": kind_of,
           "item_of": item_of, "order": order, "rows": rows, "work": work,
           "state_path": state_path, "answers_path": answers_path,
           "raw_dir": raw_dir, "pages_dir": grading / "pages"}

    print("judge %s (%s): %d pages, done %d, left %d, failed %d"
          % (G, model, len(order),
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
        print("judge %s (%s): stopped" % (G, model), flush=True)
        return 130
    if gateway_down:
        msg = "judge %s (%s): gateway not answering, stopping" % (G, model)
        print(msg, flush=True)
        with open(work / "run.log", "a") as f:
            f.write(msg + "\n")
        return 2
    log_and_print(work, progress_line(G, model, rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
