# Drums fine-tune: pre-registration, Gate 0 and run record

Sonobolt (code name DJAI). Plan: [FINETUNE-PLAN.md](FINETUNE-PLAN.md). Owner's choice on 10 November 2026: fine-tune first,
to lift EDM, metal and world/funk (about 7 on the judge; his floor is 8). Code: `tools/stemtrain/`. Tests:
`tests/test_lean_stemtrain.py`.

## Pre-registration (10 November 2026, committed before any training number)

Machine-readable copy: `tools/stemtrain/gates.py` (`EDM`, `METAL`, `WORLD_FUNK`, `LAUNCH`, `GATE0`, `GATE2`). Nothing
there changes once a training number exists; a change is a dated amendment below.

**Metric.** `stemcheck_full.check_full(...)["score_full"]` from PR #251's judge (calibrated on CC0/CC BY music), on
the product's own separation (`stems_local.separate`, recipe `cascade`, clean-up on, bass off so the layout is
drums / vocals / melody). References are independent: Mega53's drums and vocal heads on the mix, melody = mix minus
both. Mega53 makes neither the drums nor the vocals in the product. True stems give truth mode where they exist. The
score is a heuristic 0 to 10 scale, not a probability; n is stated with every number.

**Held-out windows, never used for training.** One 30 s window per licence-safe track, chosen by
`licence_safe.windows(count=1)`:

- EDM, 13 tracks: the 13 whose source calls them EDM, dance, house, trance, drum and bass, jungle, hardcore,
  dubstep or electronic (`gates.EDM`). Producers: Wainwright 7, deadrobotmusic 2, Arteshtorm 2, Pascoe 1,
  opticalnoise 1, so the set describes these producers more than "EDM".
- Metal, 3 (`gates.METAL`) plus launch window s26; world/funk, 1 (`gates.WORLD_FUNK`) plus s25. The plan asked
  for 5 of each; the licence-safe set has no more (no live metal, no world music), so these are guardrails only.
- The owner's 8 launch windows (60 s) are guardrails; s30 is also reported alone.

**Gate 2, all must hold (scaled from the plan's 8 windows to 13):**

| Check | Bar |
|---|---|
| Median EDM change in `score_full`, fine-tuned minus ep_17 | at least **+0.5** |
| EDM windows strictly better | at least **10 of 13** (one-sided sign test p = 0.046) |
| Median melody-in-drums drop on EDM | at least **6 dB on both** the tonal-safe and loop-safe readings |
| Any metal, world/funk or launch window | falls by no more than **0.2** |
| Drums SDR, 40 held-out synthetic songs | no lower than ep_17's |
| Median true drums SDR on the 13 EDM windows | no lower than ep_17's |
| Owner listens to at least 3 EDM windows | approves (his ear outranks the score) |

Run B (metal, world/funk) happens only if run A passes all seven.

**Gate 0 rules** are the plan's (section 3.0), in `gates.GATE0`; step 1's set is the one above.

**Decision under DJAI-212 (legal is ours): gilliaan's rows are dropped.** His weights are CC BY-NC-SA 4.0. An
internal benchmark that steers a commercial product is not clearly "not directed towards commercial advantage", so
running them is not "safe 100% legally". The plan allows exactly this ("or the gilliaan rows are dropped"). Its own
rule then applies: the anchor must be shown to count, so an unmeasured anchor is void.

## Training data rules (run A)

- Allowed: songs we synthesise (`tools/stemtrain/synth.py`), CC0 and CC BY one-shots and loops, CC BY 4.0 Groove
  MIDI, CC0 and CC BY vocals. Each source file is listed with URL, licence and sha256 in
  `tools/stemtrain/sources.json`; audio and weights stay out of Git.
- Never: MUSDB, MoisesDB, MedleyDB, Jamendo, DSD100, gilliaan weights or outputs, any NC, ND or SA licence, any file
  from the evaluation windows' tracks.
- Target: "drums" is kit hits (kick attack and body up to about 150 ms included); 808 and sub tails are not drums.
