#!/usr/bin/env python3
"""Send the checks to the third model, one problem per request, and save the answers.

    caffeinate -i python3 check-run.py NAME MODEL [PART/OF] [streams]
    e.g.  python3 check-run.py mimo-a MiMo-V2.6-Flash-MOPD 1/2 4

Run from the trial folder. NAME labels the run; MODEL is the name the gateway expects.
PART/OF (default 1/1) splits the list between copies of the model: a check belongs to
part (CRC-32 of its file path, modulo OF) + 1, so all checks of one file go to the same
copy. Add a number after the name to send only the first so many of its checks
(CHECK_LIMIT in the environment), for timing.

One request is one user message: CHECK-OPENING.md, a blank line, the file the report
names as "=== FILE: path ===" and its lines (line number, a tab, the line), a blank
line, "=== REPORT ===", "File: path", "Line: n", a blank line, the report's words, a
blank line, CHECK-ANSWER.md. The file is shown whole and alone. Nothing says which
model wrote the report or how often the problem was reported.

Settings: the model's own temperature and thinking unless RUN_TEMP / RUN_THINKING=off
are given; max_tokens 4000 (an answer is a few lines); timeout 15 minutes; a request
over RUN_SKIP_OVER tokens (characters / 3, default 200000) is set aside, not sent. All
of it is pinned in fingerprint.txt and a run is never continued with other words,
list, script or settings. A failed check is tried once more. Nothing is overwritten.
The key comes from JUDGE_KEY_FILE and is never printed, logged or written.

Work folder ../review-grading/check-NAME/: requests/ replies/ raw/ toobig/ jobs.csv
(check, file, chars, seconds, prompt_tokens, completion_tokens, finish_reason, status)
fingerprint.txt run.log. Python 3, standard library only. Nothing here names any program.
"""
import csv, hashlib, json, os, socket, sys, threading, time, zlib
import urllib.error, urllib.request
from pathlib import Path

URL = os.environ.get("JUDGE_URL", "http://<model server>/v1/chat/completions")
KEY_FILE = os.environ.get("JUDGE_KEY_FILE", "<key file>")
TIMEOUT = int(os.environ.get("JUDGE_TIMEOUT", 900))
CODE = Path(os.environ.get("RUN_CODE", "code"))
CHECKS = Path(os.environ.get("CHECK_LIST", "groups/checks.csv"))
TEMP = os.environ.get("RUN_TEMP", "")
THINKING_OFF = os.environ.get("RUN_THINKING", "").lower() == "off"
SKIP_OVER = int(os.environ.get("RUN_SKIP_OVER", 200000))
LIMIT = int(os.environ.get("CHECK_LIMIT", 0))
MAX_TOKENS = 4000
MAX_TRIES = 2
PROGRESS_EVERY = 100
lock = threading.Lock()
stop = threading.Event()
finished = 0


def say(work, line):
    print(line, flush=True)
    with open(work / "run.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def numbered(path):
    text = (CODE / path).read_text(encoding="utf-8", errors="replace")
    rows = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if rows and rows[-1] == "":
        rows.pop()
    return ["%d\t%s" % (n, line) for n, line in enumerate(rows, 1)]


def request_text(opening, answer, check):
    lines = [opening.rstrip("\n"), "", "=== FILE: %s ===" % check["file"]] + numbered(check["file"])
    lines += ["", "=== REPORT ===", "File: %s" % check["file"], "Line: %s" % check["line"], "",
              check["report"].strip(), ""]
    return "\n".join(lines) + "\n" + answer


def ask(key, model, text):
    payload = {"model": model, "max_tokens": MAX_TOKENS, "stream": False,
               "messages": [{"role": "user", "content": text}]}
    if TEMP != "":
        payload["temperature"] = float(TEMP)
    if THINKING_OFF:
        payload["chat_template_kwargs"] = {"enable_thinking": False, "thinking": False}
    req = urllib.request.Request(URL, data=json.dumps(payload).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return True, resp.read()
    except urllib.error.HTTPError as e:
        try:
            said = " ".join(e.read(600).decode("utf-8", "replace").split())[:300]
        except Exception:
            said = ""
        return False, ("HTTP %d: %s" % (e.code, said)) if said else "HTTP %d" % e.code
    except (TimeoutError, socket.timeout):
        return False, "timed out"
    except urllib.error.URLError as e:
        return False, "timed out" if isinstance(e.reason, (TimeoutError, socket.timeout)) else "cannot connect"
    except Exception:
        return False, "request failed"


def parts_of(body):
    try:
        j = json.loads(body.decode("utf-8", "replace"))
        msg = j["choices"][0]["message"]
        use = j.get("usage") or {}
        content = msg.get("content")
        return (content if isinstance(content, str) else "", int(use.get("prompt_tokens") or 0),
                int(use.get("completion_tokens") or 0), str(j["choices"][0].get("finish_reason") or ""))
    except Exception:
        return None


def record(ctx, row):
    global finished
    with lock:
        with open(ctx["work"] / "jobs.csv", "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(row)
        finished += 1
        if finished % PROGRESS_EVERY == 0:
            say(ctx["work"], progress(ctx))


def progress(ctx):
    done = sum(1 for c in ctx["checks"] if (ctx["work"] / "replies" / (c["check"] + ".txt")).exists())
    big = sum(1 for c in ctx["checks"] if (ctx["work"] / "toobig" / (c["check"] + ".txt")).exists())
    return "check-run %s (%s): done %d, too big to send %d, left or failed %d" % (
        ctx["name"], ctx["model"], done, big, len(ctx["checks"]) - done - big)


def one(ctx, c):
    w, cid = ctx["work"], c["check"]
    try:
        text = request_text(ctx["opening"], ctx["answer"], c)
    except OSError:
        say(w, "check-run %s: %s failed (cannot read code file)" % (ctx["name"], cid))
        record(ctx, [cid, c["file"], 0, 0, 0, 0, "", "failed"])
        return
    if len(text) / 3 > SKIP_OVER:
        (w / "toobig" / (cid + ".txt")).write_text("%d characters\n" % len(text), encoding="utf-8")
        record(ctx, [cid, c["file"], len(text), 0, 0, 0, "", "too big"])
        return
    rp = w / "requests" / (cid + ".txt")
    if rp.exists():
        if rp.read_text(encoding="utf-8") != text:
            say(w, "check-run %s: %s already has a request file with other words; stopping" % (ctx["name"], cid))
            stop.set()
            return
    else:
        rp.write_text(text, encoding="utf-8")
    started = time.time()
    for attempt in range(1, MAX_TRIES + 1):
        if stop.is_set():
            return
        ok, body = ask(ctx["key"], ctx["model"], text)
        got = parts_of(body) if ok else None
        if got and got[0].strip() and got[3] != "length":
            content, pt, ct, fin = got
            (w / "raw" / (cid + ".json")).write_bytes(body)
            (w / "replies" / (cid + ".txt")).write_text(content, encoding="utf-8")
            record(ctx, [cid, c["file"], len(text), round(time.time() - started, 1), pt, ct, fin, "ok"])
            return
        why = body if not ok else ("cut off at the ceiling" if got and got[3] == "length" else "empty answer")
        if ok:
            (w / "raw" / ("%s.try-%d.json" % (cid, attempt))).write_bytes(body)
        say(w, "check-run %s: %s try %d failed (%s)" % (ctx["name"], cid, attempt, why))
    (w / "raw" / (cid + ".failed.json")).write_text(json.dumps({"error": str(why)}), encoding="utf-8")
    record(ctx, [cid, c["file"], len(text), round(time.time() - started, 1), 0, 0, "", "failed"])


def worker(ctx):
    while not stop.is_set():
        with lock:
            c = None
            while ctx["next"] < len(ctx["checks"]):
                cand = ctx["checks"][ctx["next"]]
                ctx["next"] += 1
                if not ((ctx["work"] / "replies" / (cand["check"] + ".txt")).exists()
                        or (ctx["work"] / "toobig" / (cand["check"] + ".txt")).exists()):
                    c = cand
                    break
        if c is None:
            return
        one(ctx, c)


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        print("usage: python3 check-run.py NAME MODEL [PART/OF] [streams]")
        return 2
    name, model = a[0], a[1]
    part, of = (int(x) for x in (a[2] if len(a) > 2 else "1/1").split("/"))
    streams = int(a[3]) if len(a) > 3 else 4
    if not (1 <= part <= of):
        print("check-run: PART/OF must be like 1/2")
        return 2
    try:
        key = Path(KEY_FILE).expanduser().read_text(encoding="utf-8").strip()
    except OSError:
        key = ""
    if not key:
        print("check-run: cannot read the key file")
        return 2
    with open(CHECKS, newline="", encoding="utf-8") as f:
        checks = [r for r in csv.DictReader(f) if zlib.crc32(r["file"].encode("utf-8")) % of == part - 1]
    if LIMIT:
        checks = checks[:LIMIT]
    work = Path("..") / "review-grading" / ("check-" + name)
    for d in ("requests", "replies", "raw", "toobig"):
        (work / d).mkdir(parents=True, exist_ok=True)
    sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    pinned = ["model %s" % model, "opening %s" % sha("CHECK-OPENING.md"), "answer %s" % sha("CHECK-ANSWER.md"),
              "checks %s" % sha(CHECKS), "script %s" % sha(Path(__file__).resolve()),
              "settings part=%d/%d limit=%d temperature=%s thinking=%s skip_over=%d max_tokens=%d timeout=%d" % (
                  part, of, LIMIT, TEMP or "model", "off" if THINKING_OFF else "model", SKIP_OVER, MAX_TOKENS, TIMEOUT)]
    fp = work / "fingerprint.txt"
    if fp.exists():
        old = [l for l in fp.read_text(encoding="utf-8").split("\n") if l and not l.startswith("started ")]
        if old != pinned:
            print("check-run: this folder was started with other words, list, script, model or settings; "
                  "it is not continued. Use another NAME.")
            return 2
    else:
        fp.write_text("\n".join(pinned + ["started %s" % time.strftime("%Y-%m-%d %H:%M:%S")]) + "\n", encoding="utf-8")
    if not (work / "jobs.csv").exists():
        (work / "jobs.csv").write_text("check,file,chars,seconds,prompt_tokens,completion_tokens,finish_reason,status\n",
                                       encoding="utf-8")
    ctx = {"name": name, "model": model, "work": work, "checks": checks, "next": 0, "key": key,
           "opening": Path("CHECK-OPENING.md").read_text(encoding="utf-8"),
           "answer": Path("CHECK-ANSWER.md").read_text(encoding="utf-8")}
    say(work, "check-run %s (%s): %d checks in part %d of %d, %d at once" % (name, model, len(checks), part, of, streams))
    say(work, progress(ctx))
    threads = [threading.Thread(target=worker, args=(ctx,), daemon=True) for _ in range(streams)]
    for t in threads:
        t.start()
    try:
        while any(t.is_alive() for t in threads):
            time.sleep(0.5)
    except KeyboardInterrupt:
        stop.set()
        say(work, "check-run %s: stopped" % name)
        return 1
    say(work, progress(ctx))
    return 1 if stop.is_set() else 0


if __name__ == "__main__":
    sys.exit(main())
