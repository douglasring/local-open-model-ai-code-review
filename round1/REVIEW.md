# Code review: the rules for one round

You are reviewing PHP code for security and correctness problems. The code is in the folder `code/`.
You work in rounds. Each round is small on purpose. Do ONE round, then stop. Another round starts later
with no memory of this one, so everything you learn must be written to the files below.

## Hard rules
- `code/` is read-only. Never change, run, install or execute anything from it. No network.
- Never fix code. You only report.
- Write only these files, in this folder: `WORKLIST.md` (marks only), `FINDINGS.md`, `DONE`.
- Add to `FINDINGS.md` by appending. Never rewrite it. Write at most 40 lines in one write.
- Never re-read a file that `WORKLIST.md` marks as finished.
- Never open `run.log` or `timing.csv`. Never check, tidy, repair or complete `FINDINGS.md`: earlier rounds are
  not your concern. Your only contact with `FINDINGS.md` is adding lines at its end.
- If a file has no findings, still append its one line (`## path: no findings`) before you tick it off.

## Scope
`WORKLIST.md` is the scope. It already exists (the start script made it), most important files first. Do not
add to it, reorder it or rebuild it. Paths in it start with `code/`.

## One round
1. Open `WORKLIST.md`. Use a search for the marks rather than reading the whole list; it is long.
2. If any line starts with `[~]`, an earlier round got stuck on it. Change it to `[!]` and add
   ` (stuck, skipped)`. Do not open that file.
3. Take the first 3 lines that start with `[ ]`. For each one, in order:
   a. Change its mark to `[~]`.
   b. Read the file. Over 800 lines: read it 400 lines at a time and note problems as you go.
   c. Append your findings for it to `FINDINGS.md` (format below). At most 5 per file, most serious first.
      Nothing found: append one line, `## path/to/file.php: no findings`.
   d. Change its mark to `[x]`.
4. If no line starts with `[ ]` any more: create an empty file named `DONE` and stop. Do not write a summary;
   a script counts the findings (`summarize.py`).

## What to look for
- SQL built from request input (`$_GET`, `$_POST`, `$_REQUEST`, `$_COOKIE`) without bound parameters.
- Request input printed to the page without escaping.
- File paths, includes, uploads or downloads steered by request input.
- A page that changes or shows data without checking the user is signed in and allowed.
- Shell commands or `eval` fed by input. Unsafe `unserialize`.
- Passwords, keys or tokens written in the code.
- A state-changing request with no CSRF protection.

## Format of one finding
```
## path/to/file.php
- line 123 | SQL injection | high | confidence: high
  code: `the exact line, copied from the file, not retyped from memory`
  why: one or two plain sentences: what an attacker sends and what happens.
```
Severity is high, medium or low. Confidence is high, medium or low.

## So you never get stuck
- To judge one finding you may look into at most 2 other files. Still unsure: report it with
  `confidence: low` and move on.
- Do not chase how the whole application works. Judge the file in front of you.
- If a tool call fails twice, write what failed as a `confidence: low` note and go to the next file.
- When the 3 files are done, stop. Do not start a fourth.
