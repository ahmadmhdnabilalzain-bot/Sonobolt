# Written DJ exam (DJAI-537, 541, 542, 543, 544)

The harness for a closed-book written exam of the DJ agent. **The questions and keys are not in this repository**: it is
public, and a session that upgrades the knowledge must not read them.

* `bank.py` checks and seals a bank; a sealed bank's SHA-256 is committed before any run.
* `arms.py`: `plain` (the model alone) and `pool` (the same model with the knowledge pool through its own look-up).
  Both run through the Claude CLI with no tools, servers, settings or files, on one pinned full model ID; a reply from
  another model stops the run.
* `score.py`: marks, the paired sign test, chance and longest-choice baselines, and drops every question whose source
  page the pool cites.
* `phone.py`: one form as an offline phone page without the key, for a person.

    PYTHONPATH=src python -m tools.dj_exam.run sit   --bank B --form A --arm pool --pool-rev REV --out OUT.json      (DJAI_MIND_MODEL)
    PYTHONPATH=src python -m tools.dj_exam.run phone --bank B --form A --out exam.html
    PYTHONPATH=src python -m tools.dj_exam.run score --bank B --form A OUT.json OTHER.json

`sit` uses the account's model quota: 40 requests a form for `plain`, 80 for `pool` (a count, not a price).

## State, 27 December 2026: no valid bank

The harness is tested with a made-up model. No arm has taken an exam with it.

* **Version 1 bank (2 forms of 40) is retired.** It was too easy, not championship level, and partly keyed on a source
  that is now kept for the knowledge side.
* **Difficulty pilot: 20 of 20.** The pinned model, closed book and without the pool, agreed with the intended key on all
  20 new judgement questions written to be hard. A multiple-choice score therefore cannot be expected to show a gain
  from the pool. The questions and their key were written by one model session and judged by nobody else, so this says
  nothing about their difficulty for a person.
* What can still move before and after is how many answers rest on a pool entry that was really opened (`support` in
  `score.py`). That measures what the pool covers, not how well anybody mixes, and needs a second, blind reader to say
  that the entry carries the answer.
