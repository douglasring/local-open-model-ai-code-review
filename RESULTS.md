# Every count, and how it was made

All counts come from the scripts in `scripts/`, run on the author's machines between November 19 and
December 1, 2026. Commands are given as they were run, from the trial folder. Round 2 is the run that
counts; round 1 is the attempt that was set aside (see `round1/`).

## The program

| | Count |
|---|---|
| Code files in OpenEMR `v5_0_1_3` | 9,083 |
| The program's own (not borrowed libraries) | 2,667 (2,589 `.php`, 48 `.phtml`, 30 `.inc`) |
| Read in round 1 | 2,085 |

## How the code was handed to the models (round 2)

Each of the program's own files was sent with the files it works with, chosen by script
(`bucket-file.py`): what it includes, what it calls, where its data
goes. A group is a "bucket".

| | Count |
|---|---|
| Buckets made | 2,663 |
| Too big to send, set aside by name | 3 (the same 3 in each pass) |
| Size limit per bucket | 40,000 tokens, chosen from a size test on a made-up program (`size-program.py`, `size-plant.py`, `size-run.py`, `size-score.py`) |
| Buckets holding only the file itself | 1,161 |
| Passes | 3 per model, same words, different file order |
| Requests per model | 7,989 (2,663 x 3, including the 9 set aside) |
| Follow-up buckets (pairs of files a model asked to see together after pass 1) | 2,362, sent once to each model |

Models, all open-weight, on four NVIDIA DGX Spark machines (GB10, 128 GB unified memory each, in two
pairs joined by a direct cable), with thinking switched off: **DeepSeek V4 Flash** (305B) and
**GLM-5.3 Flash** (about 320B) read; **MiMo-V2.6 Flash** judged. Round 2 kept both pairs busy for
about 8 days, roughly 145 kWh.

## Against the 2018 audit

Scored by `audit-compare.py`, frozen on November 25 at 2:00 PM (Central) before the three-pass results
existed. Three tests, from loose to strict:

- **FOUND:** a finding in the right file, quoting code that is really in the file, of the right kind.
- **SAME INPUT:** names the input the report names (33 checks give one).
- **SAME PLACE:** within 5 lines of the report's place, or quoting its line (17 checks give one).

| | Round 1, either model | Round 2 pass 1, either | Round 2, DeepSeek | Round 2, GLM | Round 2, either |
|---|---|---|---|---|---|
| FOUND, of 83 | 53 (64%) | 66 (80%) | 59 | 75 | **78 (94%)** |
| SAME INPUT, of 33 | 15 | 30 | 29 | 32 | 33 |
| SAME PLACE, of 17 | 13 | 16 | 16 | 17 | 17 |

Command: `python3 audit-compare.py all r1:ds r1:glm deepseek-t1 glm` (and `1`, `2`, `3` for one pass).

- **With the follow-up buckets: 81 of 83.** GLM's follow-ups found three of the five misses; DeepSeek's
  found none of them.
- **The five missed by the main run** were all forged-request (CSRF) checks. **The two still missed** are
  both of that kind, numbers 36 and 54 of the report's
  section 7.0. Every other kind was found in full by at least one model.

| Kind (2018 report) | Checks | DeepSeek | GLM |
|---|---|---|---|
| Forged request (CSRF) | 45 | 25 | 38 |
| Sign-in bypass, patient portal | 15 | 12 | 14 |
| SQL injection | 9 | found in full by at least one model | |
| Remote command execution | 4 | found in full by at least one model | |
| Other kinds (10 checks) | 10 | found in full by at least one model | |

Each model's findings for each of the 83 checks, word for word: `findings/the-83-compared.md`.

## Everything else the models reported (suspicions, not confirmed problems)

| | Count |
|---|---|
| Findings read from all answers (main run) | 374,219 |
| Set aside: the quoted code is not in the file | 49,091 (about one in eight) |
| Merged (same file, within 3 lines; `bucket-merge.py`) | 325,127 into **38,762** distinct suspicions (1 more had no line number) |
| Reported by all 6 readings (2 models x 3 passes) | 3,896 |
| Reported by 1 reading only | 13,507 |
| Reported by both models | 17,840 |
| New distinct suspicions from the follow-up buckets | 6,239 |

None of these has been confirmed by a person.

## The third model as judge

MiMo-V2.6 Flash, which wrote none of the findings, was shown one file and one reported problem at a time
and asked: real (YES), not real (NO), or cannot tell. Words: `prompts/CHECK-OPENING.md`,
`prompts/CHECK-ANSWER.md`. Scripts: `check-make.py`, `check-run.py`, `check-read.py`.

MiMo judged two lists. The first: every suspicion reported in 3 or more of the 6 readings, plus 698 new
ones that both follow-up runs found. The second: the rest of the main run's suspicions, reported in 1 or 2
readings.

| List | Checks | YES | NO | CANNOT TELL |
|---|---|---|---|---|
| First (3 or more readings) | 18,388 | 52% | 15% | 30% |
| Second (1 or 2 readings) | 20,916 | 47% | 22% | 28% |
| Both | 39,304 | 19,518 | 7,347 | 11,538 |

Within the second list, YES was 48% for 2 readings and 47% for 1 reading.

About 2% of answers could not be read (901). When MiMo quoted code, the code was real 99% of the time
and it made none up.

**Tested on problems known to be real** (`check-known.py`, using the frozen scorer unchanged):

| The report MiMo was shown | Reports | YES | NO | CANNOT TELL |
|---|---|---|---|---|
| is at the 2018 audit's SAME PLACE | 26 | 73% | 8% | 15% |
| of those, SQL injection (SAME PLACE or SAME INPUT) | 23 | 78% | 0% | 22% |
| sign-in bypass (SAME PLACE or SAME INPUT) | 15 | 20% | 13% | 67% |
| everything else in the first list | 17,692 | 52% | 15% | 30% |

No check of the 2018 audit was left with only a NO.

**Tested against later versions** (`later-fixes.py`, `git diff` between tags only, nothing run).
"Near a change" means the line is within 3 lines of something the later version changed; "expected" is
the same for a randomly picked line of the same file.

| Later version | MiMo YES near a change | MiMo NO near a change | Expected | 2018 audit's places (26) |
|---|---|---|---|---|
| v5_0_1_4 | 0% | 0% | 0% | 69% (expected 23%) |
| v5_0_1_7 | 2% | 2% | 1% | 73% (expected 27%) |
| v5_0_2 | 38% | 37% | 33% | 92% (expected 54%) |
| v6_0_0 | 66% | 66% | 59 to 60% | 100% (expected 82%) |

Command: `python3 later-fixes.py v5_0_1_3 v5_0_1_4 v5_0_1_7 v5_0_2 v6_0_0`.

What these say: the places the humans proved were rewritten in the very next patch far more often than
chance. The lines MiMo called real were rewritten no more often than the lines it rejected.

## Round 1, for comparison

One file at a time, at most 5 findings a file, inside an AI coding assistant (opencode) with the models'
own thinking on. By the same frozen rule: 53 of 83 (64%); DeepSeek 40, GLM 51. Round 2 changed the
method, and also switched thinking off and changed other settings, so the comparison is not a clean test
of the method alone.

## Which findings are published

`publish-sort.py` (rule in [HELD-BACK.md](HELD-BACK.md)), run against `v7_0_4` and `v8_5_0`, reading
13,814 text files. Every finding it marked GONE is in `findings/code-gone.csv` with MiMo's verdict.
