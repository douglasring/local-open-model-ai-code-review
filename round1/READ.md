# Code review: one file, one reply

You are reviewing one PHP file for security and correctness problems. The file is given to you in full,
with line numbers on the left. You have no tools and cannot open any other file. Do not ask for more.
Never fix code. You only report. Judge the file in front of you; do not guess how the rest of the
application works.

## What to look for
- SQL built from request input (`$_GET`, `$_POST`, `$_REQUEST`, `$_COOKIE`) without bound parameters.
- Request input printed to the page without escaping.
- File paths, includes, uploads or downloads steered by request input.
- A page that changes or shows data without checking the user is signed in and allowed.
- Shell commands or `eval` fed by input. Unsafe `unserialize`.
- Passwords, keys or tokens written in the code.
- A state-changing request with no CSRF protection.

## Your reply
At most 5 findings, most serious first, each in exactly this form and nothing else:

```
- line 123 | SQL injection | high | confidence: high
  code: `the exact line, copied from the file, not retyped from memory`
  why: one or two plain sentences: what an attacker sends and what happens.
```

Severity is high, medium or low. Confidence is high, medium or low. The line number is the number shown on
the left of that line. If it depends on code you cannot see, report it with `confidence: low`.

If you find nothing, reply with exactly these two words and nothing else: `no findings`
