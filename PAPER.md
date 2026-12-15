# Can AI in your own office review your code? A test against a known answer

Douglas Ring, December 2026

## 1. The question

Many ministries and small organizations run software that someone built years ago. Often nobody has
looked closely at it since.

I know this from experience. Until 2026 I was CIO at a mission organization that ran two systems it had
built in-house. A proper code review came up for years. It was always a good idea for later, and later
never came.

A professional security audit is expensive and rare. Cloud AI tools are easy, but they mean sending your
code out of the building. So I wanted to know: **can open AI models, running on hardware in one office, do
a serious review, with nothing leaving it?**

I should say up front: I do not write code. AI assistants built nearly all of this, and they are named in
[HONESTY.md](HONESTY.md).

## 2. The test

To judge a review you need an answer key, so I picked a program that already had one.

- **The program:** OpenEMR 5.0.1.3, a widely used open-source medical records system, as it stood in 2018.
- **The answer key:** a security audit of that version by Project Insecurity, published in 2018. The
  auditors had a running copy and tested their suspicions by hand. Their report gives 83 checks. To be
  plain about it: two broad problems account for 60 of the 83.
- **The rule:** the models only read the code. Nothing was run, and no live system was touched.

To be fair to OpenEMR: this is an eight-year-old version, long since replaced.

## 3. The setup

Four NVIDIA DGX Spark machines (GB10, 128 GB of memory each), in two pairs joined by a direct cable, with
one small server in front. Three open-weight models:

- **DeepSeek V4 Flash** and **GLM-5.3 Flash** read the code.
- **MiMo-V2.6 Flash** later judged what they found.

The main run kept both pairs busy for about eight days and used about 145 kWh of power.

## 4. The first attempt, and why it was set aside

In round 1 the models read the program one file at a time, inside an AI coding assistant. They caught
53 of the 83 checks (64%).

Looking back, the problems were mostly in how the code was handed over: one file at a time hides problems
that live between files; some shared files were left out; and the grading could not say "this isn't
real." Round 1 is published in `round1/` as a record of what did not work.

## 5. The method that counted

**Hand each file over with the files it works with.** A script picked them: the files it includes, the
code it calls, and where its data goes. Each group, called a bucket, was capped at 40,000 tokens, a size
measured first on a made-up program with planted flaws, never on OpenEMR. That gave 2,663 buckets.

**Read everything three times.** Each model read every bucket three times, in a different order each
time. That is six readings of nearly every file (three buckets were too big to send).

**Let the models ask.** After the first pass, each model could name files it wanted to see together. Those
2,362 pairs were sent as follow-ups.

**Keep the test fair.** The exact words sent to the models were approved before any run and never changed
after seeing results. The scoring script was frozen before the three-pass results existed. Each model was
asked what it already knew about OpenEMR. Every look at the results before the freeze is listed in
[HONESTY.md](HONESTY.md).

## 6. What it found

| | Round 1 | Round 2, first pass | Round 2, all three passes |
|---|---|---|---|
| Checks found, of 83 | 53 (64%) | 66 (80%) | **78 (94%)** |

With the follow-up files one model asked for, **81 of 83**.

There were two stricter tests. Where the report names the exact input, the models named it in 33 of 33.
Where it names the exact spot in the code, they reached it in 17 of 17.

The five misses were all one kind: forged requests (CSRF), a problem spread across the whole program and not
sitting in any one file.

Then the catch. Besides those 83, the models reported **38,762 other distinct suspicions**. None has been
confirmed.

## 7. The part AI could not do

A list of nearly 39,000 suspicions is not a review. Someone has to sort it. So a third model, MiMo, which wrote
none of the findings, was shown one file and one reported problem at a time and asked: real, not real, or
can't tell?

It said "real" to about half. Then I tested the judge, three ways.

1. **On problems the human auditors had proved:** it said "real" to 73%, and to 78% of the proven SQL
   injections, never rejecting one. Where the proof sat in another file, as with the sign-in bypass, it mostly said
   "can't tell" and said "real" to only 20%. So it does recognize some real problems.
2. **On strong against weak suspicions:** suspicions reported in three or more of the six readings got "real"
   52% of the time. Those reported once or twice got 47%. A useful judge would separate those far more.
3. **Against what the project actually fixed later:** the places the human auditors proved were rewritten
   in the very next patch three times more often than chance. The lines MiMo called real were rewritten no
   more often than the lines it rejected.

**My conclusion: on this program, finding worked well. Sorting did not.** The last step still needs a person who can
test.

## 8. What the models could not do, and why

- **They read; they do not run anything.** Problems that only show when the program runs, or that are
  spread across the whole program, are their blind spot. All the misses were of that kind.
- **They see only what they are handed.** If the proof sits in a file they were not given, they miss it or
  say "can't tell."
- **They make things up at the edges.** About one finding in eight quoted code that is not in the file. A
  script set those aside; without that check they would have been counted.
- **They repeat themselves.** 325,127 findings merged into 38,762 distinct suspicions.
- **They do not agree with themselves.** The same model on the same file finds different things each pass.
  That is why three passes found more than one.
- **They cannot reliably say what matters** (section 7).

**Two ways of working.** Round 1 ran inside an AI coding assistant that lets a model open files and follow
a trail on its own. Left alone overnight, it wandered, and three times it wrote over its own results.
Round 2 was plain scripts, one request at a time, everything saved. The lesson: an assistant like that is
good with a person beside it, asking about one thing. A script is better for reading everything. They fit
together: the script for breadth, the assistant and a person for depth.

## 9. What this means for a small organization

- **What you can do now:** a private first pass over your own code, inside your own walls, for the cost of
  power.
- **What you should not do:** treat the count as the result, or ship fixes without someone testing them.
- **What to ask anyone selling an AI code review:** how many findings did a person confirm?

## 10. Limits

- One old program, probably in the models' training. This is a case study, not a benchmark.
- The score is against one report, and that report is not a complete list.
- Findings whose code still exists in current versions are held back (see [HELD-BACK.md](HELD-BACK.md)).
- No person verified any finding.

## 11. What comes next

The same test with one larger model running across all four machines: same code, same rules, pass by pass.

---

If your ministry has software of its own and you have been wondering whether a first look like this is
worth trying, I'm glad to compare notes. Impact Ministry Partners, LLC: https://impactministrypartners.com/
