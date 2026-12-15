# What could have biased the result

This page lists everything I know of that could have tilted the numbers, including things that went
wrong. If you find something missing, please say so.

## Who did what

- **Me (Douglas Ring):** the question, the decisions, the idea of grouping files that work together, every
  approval, and the runs on my own machines. I do not write code.
- **Claude (Anthropic's AI assistant, used through chat):** wrote the plans and rules for each step,
  wrote or tested every script, built the answer key from the 2018 report, did the counting,
  and drafted this repository's text. Several scripts were built by the local models themselves from
  Claude's written specs, then tested by Claude.
- **The local models:** DeepSeek V4 Flash and GLM-5.3 Flash read the code; MiMo-V2.6 Flash judged the
  findings. None of them saw the answer key.
- **No person verified any finding.** That was a decision, made at the start: the test is what the models
  can do on their own.

## What the models knew beforehand

OpenEMR is widely used and its 2018 audit is public, so the models may have read about it in training.
Each was asked, before seeing any code, what it knew of security problems in this version. Their answers
are in `memory-check/`, as given.

- **GLM** named kinds of problem and several files from memory.
- **DeepSeek** said it had no reliable specific memory and named only broad kinds.
- **MiMo** was asked before it judged anything.

This check should have come first, before any code was read. For GLM and DeepSeek it came after the run
had started. That was a mistake in the process.

What it weakens: the plain claim that the models found what the humans found. For GLM especially,
"found" and "remembered" cannot be fully told apart.

What it does not touch: the same models, with the same memory, scored 64% in round 1 and 94% in round 2.
Memory cannot explain the difference between the rounds. But other settings changed between rounds too
(see below).

## Every look at the answers before the scoring was frozen

- Claude had read the 2018 report before writing the rules. The grouping rule came from me and from ten
  outside reviewers who were told neither the program nor anything about the audit.
- While choosing the settings, Claude had been told by me that the scored run would be on a different
  program it would never see. It wasn't. This matters because Claude had read the 2018 report: settings
  chosen for a program it believed it would never see could not have been aimed at that report. They
  were left exactly as made.
- Three counts were looked at before the run was frozen: how many buckets the rule made, their sizes, and
  why some files ended up alone. No rule was changed after any of them.
- After pass 1 was scored, three files in the answer key turned out to be listed by name without their
  folder, so no finding could ever match them. That was a fault in the key, fixed for both rounds. But it
  was fixed after a result had been seen, and it raised the score.
- The scorer (`audit-compare.py`) was frozen on November 25 at 2:00 PM, before the three-pass results
  existed. It has not changed since.

## Biases Claude admitted when asked

1. The answer-key fix above came after a result, and it helped.
2. The SAME INPUT test leans toward round 2. For the 15 patient-portal checks it gives credit for naming
   the root-cause file, and in round 2 that file was in the bucket beside the page.
3. Round 2 makes far more findings and reads each file several times. The score rewards a hit and does not
   count the noise.
4. Claude reported the result to me as good news.

The SAME PLACE test is the least open to these.

## What changed between the rounds besides the method

Round 1 ran inside an AI coding assistant (opencode), with the models' own thinking on, able to open other
files. Round 2 was plain scripts, thinking off, different settings, three passes instead of one. So "same
models, only the method changed" is not strictly true.

## What outside reviewers said about round 1

After round 1, I asked several AI reviewers to find fault with it. The kinds of criticism they raised:

- The score counted a few broad problems many times (two problems make up 60 of the 83 checks).
- The grading could not say "this is not real".
- The program and its audit are probably in the models' training.
- The files read left some code out.
- How code is chosen for the model matters more than how much is given.

Round 2 changed how code was chosen and which files were read, and added the stricter tests. The answer
key still counts the two broad problems many times; RESULTS.md shows the stricter tests beside it.

## Limits

- One old program, probably in the models' training. A case study, not a benchmark.
- A score against one report, and the report itself is not a complete list.
- The models only read. Problems that show only when the program runs are outside what they can see.
- No count of real problems is claimed. Nobody knows how many of the 38,762 suspicions are real.
