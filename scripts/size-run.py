#!/usr/bin/env python3
"""Send the made-up requests to a model, one at a time, and save the answers.

Run from the trial folder:
    caffeinate -i python3 size-run.py NAME MODEL

NAME is a short label for the run (glm, ds). MODEL is the model name the gateway
expects. Requests come from size-test/requests.csv (written by size-plant.py) and
are sent in the order run 1 at every size (smallest first), then run 2, and so on,
so a stopped run still has every size.

The gateway address comes from JUDGE_URL, the key from the file named in
JUDGE_KEY_FILE (as in judge.py). The key is never printed, logged or written, and
never appears in an error message. One user message per request, temperature 0,
max_tokens 100000 (SIZE_MAX_TOKENS overrides), no tools, timeout 60 minutes
(JUDGE_TIMEOUT overrides, seconds). SIZE_ONLY=N sends at most N requests, for a probe.
The ceiling in use is written to run.log at every start.

Work folder ../review-grading/size-NAME/ (made on first run):
    replies/S<size>-R<run>.txt   the reply text (written once; a request whose
                                 reply already exists is skipped, so a stopped run
                                 can be started again)
    raw/S<size>-R<run>.json      the whole server answer, exactly as received; for
                                 a failed request a small JSON object with "error"
    timing.csv                   request,size,run,seconds,prompt_tokens,completion_tokens,
                                 finish_reason,status
    model.txt                    the model name
    run.log                      the progress lines

A different MODEL on an existing folder is refused. A failed request is tried once
more, then recorded as failed with the server's message and the run goes on.
"""
import csv, json, os, socket, sys, time
import urllib.error, urllib.request
from pathlib import Path

MAX_TRIES = 2           # a failed request is tried once more
DEFAULT_URL = "http://<model server>/v1/chat/completions"
DEFAULT_KEY_FILE = "<key file>"
DEFAULT_TIMEOUT = 3600  # seconds per request; JUDGE_TIMEOUT overrides
MAX_TOKENS = int(os.environ.get("SIZE_MAX_TOKENS", 100000))  # the answer ceiling
FOLDER = os.environ.get("SIZE_FOLDER", "size-test")  # a second set of sizes has its own folder
# SIZE_THINKING=off asks the model not to think first. The two models here use
# different names for the same switch, so both are sent; each ignores the other.
THINKING_OFF = os.environ.get("SIZE_THINKING", "").lower() == "off"
TEMP = float(os.environ.get("SIZE_TEMP", 0))  # 0 is the test's setting; others are for finding what stops repeating
PICK = os.environ.get("SIZE_PICK", "")  # e.g. 44800: send only that size (every run of it)
ONLY = int(os.environ.get("SIZE_ONLY", 0))  # send at most this many requests (0: all)


def log_and_print(work, line):
    print(line, flush=True)
    with open(work / "run.log", "a") as f:
        f.write(line + "\n")


def read_key():
    path = Path(os.environ.get("JUDGE_KEY_FILE", DEFAULT_KEY_FILE)).expanduser()
    try:
        key = path.read_text().strip()
    except OSError:
        print("size-run: cannot read key file %s" % path)
        return None
    if not key:
        print("size-run: key file %s is empty" % path)
        return None
    return key


def load_requests():
    """[(base, size, run)] from size-test/requests.csv, in send order.

    Order is run 1 at every size (smallest first), then run 2, and so on. base is
    the request's identifier, which also names its reply/raw files.
    """
    rows = []
    with open(Path(FOLDER) / "requests.csv", newline="") as f:
        for r in csv.DictReader(f):
            base = (r.get("request") or "").strip()
            if not base:
                base = "S%s-R%s" % (r["size"], r["run"])
            if base.endswith(".txt"):
                base = base[:-4]
            size = int(r["size"])
            run = int(r["run"])
            rows.append((base, size, run))
    rows.sort(key=lambda t: (t[2], t[1]))
    return rows


def ask_gateway(url, key, model, text, timeout):
    """One request. Returns (True, reply bytes) or (False, short error text).

    Error texts are fixed and short; the key must never appear in one.
    """
    payload = {"model": model, "temperature": TEMP, "max_tokens": MAX_TOKENS,
               "stream": False, "messages": [{"role": "user", "content": text}]}
    if THINKING_OFF:
        payload["chat_template_kwargs"] = {"enable_thinking": False, "thinking": False}
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return True, resp.read()
    except urllib.error.HTTPError as e:
        # Keep the server's own words (for example "input too long"), cut short and on one line,
        # so a size that does not fit is told apart from a server that is down.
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


def _finish(body):
    """finish_reason sits on the choice, not inside its message (fixed: it was read from
    the message and always came back empty, so a cut-off reply could not have been told apart)."""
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
        msg = j["choices"][0]["message"]
        return (int(use.get("prompt_tokens", 0) or 0),
                int(use.get("completion_tokens", 0) or 0),
                str(_finish(j)))
    except Exception:
        return 0, 0, ""


def main():
    if len(sys.argv) < 3:
        print("usage: python3 size-run.py NAME MODEL")
        return 1
    name, model = sys.argv[1], sys.argv[2]
    url = os.environ.get("JUDGE_URL", DEFAULT_URL)
    timeout = float(os.environ.get("JUDGE_TIMEOUT", DEFAULT_TIMEOUT))

    key = read_key()
    if key is None:
        return 1

    work = Path("..") / "review-grading" / ("size-" + name)
    replies = work / "replies"
    raw = work / "raw"
    work.mkdir(parents=True, exist_ok=True)
    replies.mkdir(exist_ok=True)
    raw.mkdir(exist_ok=True)

    # One size folder is one model.
    model_path = work / "model.txt"
    if model_path.exists():
        existing = model_path.read_text().strip()
        if existing and existing != model:
            print("size-run: %s already holds runs for %s, not %s; one folder is one model"
                  % (work, existing, model))
            return 1
    else:
        model_path.write_text(model + "\n")

    timing_path = work / "timing.csv"
    if not timing_path.exists():
        with open(timing_path, "w", newline="") as f:
            csv.writer(f).writerow(["request", "size", "run", "seconds", "prompt_tokens",
                                    "completion_tokens", "finish_reason", "status"])

    requests = load_requests()
    log_and_print(work, "size-run %s: answer ceiling %d tokens, timeout %d s%s"
                  % (name, MAX_TOKENS, timeout, ", at most %d requests" % ONLY if ONLY else "")
                  + (", thinking off" if THINKING_OFF else ", thinking as the model chooses")
                  + ", temperature %g" % TEMP)
    done = failed = sent = 0
    for base, size, run in requests:
        if ONLY and sent >= ONLY:
            break
        if PICK and str(size) != PICK:
            continue
        reply_path = replies / (base + ".txt")
        if reply_path.exists():
            log_and_print(work, "size-run %s: %s already done, skipping" % (name, base))
            continue

        try:
            text = (Path(FOLDER) / "requests").joinpath(base + ".txt").read_text()
        except OSError as e:
            log_and_print(work, "size-run %s: %s cannot read request (%s)" % (name, base,
                                                                               e.__class__.__name__))
            continue

        sent += 1
        raw_path = raw / (base + ".json")
        status = "ok"
        error = ""
        prompt = comp = 0
        finish = ""
        seconds = 0.0
        body = None
        started = time.time()
        for attempt in range(MAX_TRIES):
            ok, body = ask_gateway(url, key, model, text, timeout)
            seconds = time.time() - started
            if ok:
                break
            error = body
            log_and_print(work, "size-run %s: %s try %d failed (%s)"
                          % (name, base, attempt + 1, error))

        if ok and body is not None:
            raw_path.write_bytes(body)          # the reply body exactly as received
            content = content_of(body)
            reply_path.write_text(content)      # the reply text, written once
            prompt, comp, finish = tokens_of(body)
            done += 1
            log_and_print(work, "size-run %s: %s ok (%.1fs, %d prompt, %d completion, %s)"
                          % (name, base, seconds, prompt, comp, finish))
        else:
            raw_path.write_text(json.dumps({"error": error}))
            status = "failed"
            failed += 1
            log_and_print(work, "size-run %s: %s failed (%s); recorded and continuing"
                          % (name, base, error))

        with open(timing_path, "a", newline="") as f:
            csv.writer(f).writerow([base, size, run, round(seconds, 1), prompt, comp,
                                    finish, status])

    log_and_print(work, "size-run %s: done %d, failed %d" % (name, done, failed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
