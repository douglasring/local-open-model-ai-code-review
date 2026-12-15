# Grading a code review: the rules for one round

Another reviewer read a large PHP program and wrote findings. You are the judge.
This folder holds a few question pages, named like `Q0123.md`. Answer every one, then stop.

## Hard rules
- Write exactly one file, in this folder: `answers.md`. Write nothing else, anywhere.
- Never change, run or install anything. No network.
- Judge from what is on the page. You may open the code file the page names (under `code/`) if you need
  more lines, and at most 2 other files under `code/`. Still unsure: answer `cannot tell`. Do not guess.
- Be strict and fair. You are not on the reviewer's side or against it.
- Do not look for other folders, earlier answers or lists. They are not your concern.

## What to do
1. List the `Q*.md` files in this folder.
2. Read each page. Its last line shows the exact answer format for that page.
3. Write `answers.md` with one line per page, in that format, starting with the page's Q number.
4. Stop.

## Verdicts for a finding
- `real`: the code shown does what the reviewer says: the input reaches the dangerous place without
  protection, or the stated fault is plainly there.
- `not real`: the code shown contradicts the reviewer: the value is escaped, bound, checked or not from
  input; or the quoted code is not in the file.
- `cannot tell`: it depends on code that is not shown, and 2 other files did not settle it.

A page with two findings asks for a verdict on each, and then:
- `same problem`: both findings describe the same fault in the same code.
- `different problems`: they describe different faults, even if the lines are close.

## Verdicts for a known problem
The page gives a problem human auditors confirmed, and everything the reviewer wrote about that file.
- `caught`: the reviewer reported the same kind of problem in that file, by the same route (the same
  parameter, setting or missing check the auditors describe).
- `partly`: the reviewer reported a related problem in that file, but not the one the auditors describe.
- `missed`: nothing the reviewer wrote matches.

## The reason
End every line with one plain sentence saying why. Keep it on the same line. Do not use the `|` character
inside the reason.
