# Written DJ exam (DJAI-537, 541, 542, 543, 544)

The harness for a closed-book written exam of the DJ agent. **The questions and keys are not in this repository**: it is
public, and a session that upgrades the knowledge must not read them.

* `bank.py` checks and seals a bank; `SEAL.txt` holds the SHA-256 of the sealed one.
* `arms.py`: `plain` (the model alone) and `pool` (the same model with the knowledge pool through its own look-up).
  Both run through the Claude CLI with no tools, servers, settings or files, on one pinned full model ID; a reply from
  another model stops the run.
* `score.py`: marks, the paired sign test, chance and longest-choice baselines, and drops every question whose source
  page the pool cites.
* `phone.py`: one form as an offline phone page without the key, for a person.

    PYTHONPATH=src python -m tools.dj_exam.run sit   --bank B --form A --arm pool --pool-rev REV --model ID --out OUT.json
    PYTHONPATH=src python -m tools.dj_exam.run phone --bank B --form A --out exam.html
    PYTHONPATH=src python -m tools.dj_exam.run score --bank B --form A OUT.json OTHER.json

`sit` uses the account's model quota: 40 requests a form for `plain`, 80 for `pool` (a count, not a price).

## Version 1: what it can and cannot show

Two forms of 40: 30 keyed on a quoted published page, 10 on arithmetic. **It is too easy to measure a gain.** A blind
checker (a Claude Sonnet agent, not the pinned exam model, no pool, no key) agreed with the key on 79 of the 80
questions of a draft, so a model alone is at the ceiling and a before/after comparison would show nothing. Several
questions are also answerable without DJ knowledge. The sources are working-DJ advice, not championship craft, so this
is not the exam DJAI-544 asks for. A few wordings were fixed after that check; the fixed bank was not checked again.
Passing it says nothing about how anybody mixes (DJAI-540).
