# Can AI in your own office review your code?

A test of open-weight AI models, run on machines in one office, against a known answer: a
security audit that people did by hand in 2018.

**The short version.** Two models read every file of an old version of OpenEMR (an open-source medical
records system). Between them they flagged 78 of the 83 places the 2018 human audit pointed to (94%),
and 81 of 83 once one model was shown the extra files it asked for. They also flagged 38,762 other
suspicions. Nobody has confirmed any of those, and a third model asked to sort them could not do it
reliably. Finding worked. Sorting did not.

No code left the building. The models only read the code. Nothing was run, and no live system was
touched.

I am not a developer. AI assistants wrote nearly all of the scripts and much of the text here, and
they are named in [HONESTY.md](HONESTY.md). Please read everything with that in mind. I would welcome
hearing about mistakes.

## Where to start

| If you want | Read |
|---|---|
| The story, in plain words | [PAPER.md](PAPER.md) |
| Every number, and how it was made | [RESULTS.md](RESULTS.md) |
| What could have biased the result | [HONESTY.md](HONESTY.md) |
| What is not published, and why | [HELD-BACK.md](HELD-BACK.md) |
| The exact words sent to the models | [prompts/](prompts/) |
| The scripts | [scripts/](scripts/) |
| The answer key (from the public 2018 report) | [answer-key/](answer-key/) |
| What each model knew about OpenEMR before it saw any code | [memory-check/](memory-check/) |
| The findings that may be published | [findings/](findings/) |
| The first attempt, which was set aside (its instructions and scripts) | [round1/](round1/) |

## What was reviewed

- **The program:** OpenEMR, tag `v5_0_1_3`, from its public repository. Its code is not copied here.
- **The answer key:** Project Insecurity's 2018 report on that version, published by the OpenEMR
  project: https://www.open-emr.org/wiki/images/1/11/Openemr_insecurity.pdf . It is linked, not copied.
  The 83 checks taken from it are in `answer-key/known.csv`.
- **To be fair to OpenEMR:** this is an eight-year-old version, long since replaced. The size of the pile
  says far more about the AI than about their code.

## What is published, and what is not

Published in full: the method, the scripts, the exact prompts, every count, the honesty notes, each
model's findings for the 83 checks of the 2018 report (public and fixed for years), and every other
finding whose quoted code no longer appears anywhere in current versions of OpenEMR (`v7_0_4` and
`v8_5_0`).

Not published: findings whose quoted code still exists in those versions. They were offered to the
OpenEMR project privately. [HELD-BACK.md](HELD-BACK.md) explains the rule and its weakness.

## Using the scripts

They were written for one run on one setup and are shared as a record, not as a finished tool. They
expect an OpenAI-compatible chat server. Its address and key file are shown as `<model server>` and
`<key file>`; set them to your own. Every change made to the copied files is listed in
[REPLACEMENTS.md](REPLACEMENTS.md), and the scripts' fingerprints as they ran are in
`scripts/FINGERPRINTS.txt`.

## License

The scripts and text are MIT licensed ([LICENSE](LICENSE)). OpenEMR and the 2018 report belong to their
owners.
