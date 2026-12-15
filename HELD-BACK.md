# What is not published, and why

## The rule

A finding is published in full only if **the code it quotes no longer exists anywhere in the current
versions of OpenEMR**. The versions checked are `v7_0_4` (the last of the 7 line) and `v8_5_0` (the
newest when this was done, December 1, 2026).

A script applies the rule, not a person: `scripts/publish-sort.py`. It takes each finding's quoted code,
keeps whole lines of 12 characters or more, ignores spacing, and searches every text file of each
current version. If every such line is gone from both versions, the finding is GONE and published. If any
line is still there, or the script cannot decide, the finding is held back.

## Held back

A large number of findings were held back because their quoted code still exists in current versions.
They were offered to the OpenEMR project's security group privately on December 1, 2026, in whatever form
would help them, or not at all. They are not published here in any form.

To be clear about what that means: these are unconfirmed suspicions from AI models about code that is
still in use. Most may be ordinary code-quality remarks, or simply wrong. Nobody has checked them, and
nothing here claims any of them is a vulnerability.

## The rule's weaknesses

- **A flaw can live on in reworded code.** If the code was rewritten but the problem was not fixed, the
  rule marks the finding GONE and it is published.
- **It is cautious the other way too.** A common line that appears anywhere in either version holds a
  finding back, even if the flagged place itself was rewritten.
- **Holding back is a courtesy more than a protection.** The method, the scripts and the prompts are
  public, and anyone with the same models could produce a similar pile.

## Also not published

- OpenEMR's own code. The repository names the version tag instead.
- The 2018 report. It is linked.
- The merged database and the raw requests and answers: too large, and they hold code that is still in use.
- The author's own notes, machine names and network addresses.
- Notes from outside reviewers of the first attempt. [HONESTY.md](HONESTY.md) summarizes the kinds of
  criticism they raised.
