# Planted faults: can the listener hear what the engine's checks miss? (DJAI-537)

`planted.py` builds 120 intros from a seed: 80 with one fault (five kinds, clear and subtle, 8 each) and 40 clean.
`verify.py` measures each fault back from the signals. `build.py` writes the audio and answers outside Git and runs the
engine's own checks (`file_check.check` and `grid_view.verdict`) on every file.

| Fault | Clear | Subtle |
|---|---|---|
| off beat (from the switch on) | 80 ms late | 25 ms late |
| wrong bar (the song starts late) | half a bar | a whole bar |
| key clash (4 bars) | a chord a semitone up, full level | the same, -12 dB |
| double bass (4 bars) | a second bass line, full level | the same, -9 dB |
| cut word | cut in the middle of the phrase | its last 100 ms |

Build: `PYTHONPATH=src python -m tools.dj_ear.build --voice librispeech.parquet --out DIR` with the validation file of
`hf-internal-testing/librispeech_asr_dummy` (LibriSpeech, CC BY 4.0, one speaker).

## Pass mark for a listener, fixed before any listening

Each file is heard once. The answer is one fault with its bar, or "clean". Bars count from 1 at the file's first beat;
right means within one bar. The mark is taken on the files whose fault **no engine check finds** (from `report.json`).

The listener passes only if all three hold:

1. it names the right fault on at least **70 %** of those files;
2. it calls at most **4 of the 40 clean files** (10 %) faulty;
3. of the faults it names rightly, at least **70 %** have the right bar.

Each fault and strength is also reported alone; 8 files are only an indication. A fault kind counts as heard reliably at
13 or more of its 16. Misses and false alarms are never added together.

Limits: one synthetic groove and one reading voice, far barer than a song. A pass says nothing about taste, nor that the
same faults would be heard in real music. No listening call runs before the owner agrees to its cost.

## The engine's own checks on the set, 27 December 2026

`file_check.check` and `grid_view.verdict`, advisory notes left out, the true tempo and intro length given, the clean
song as the source. All 120 files measured as asked. No listening.

| Fault, 8 files each | clear: found | subtle: found |
|---|---|---|
| off beat | 8 | 8 |
| wrong bar | 8 | 8 |
| key clash | 0 | 0 |
| double bass | 0 | 0 |
| cut word | 0 | 0 |

False alarms on the 40 clean files: 0. So the pass mark is taken on the 48 key-clash, double-bass and cut-word files: at
least 34 named rightly, with at most 4 of the clean files called faulty.

This says these two gates miss three kinds of fault on this synthetic set. `intro_qa`, which needs the engine's own
record of an edit, was not run, and real songs were not tried.

## Change to the pass mark, written before any listening (27 December 2026)

The booth check (`booth_run.py`, DJAI-556) finds all 16 key clashes, so they leave the listener's set. It is now the 32
double-bass and cut-word files no free check finds, and the 40 clean ones: 72 listens. Same proportions: right fault on at
least 23 of the 32 (70 %), at most 4 of 40 clean called faulty, bar within one on at least 70 % of those named rightly.
The owner's page is `docs/DJ-EAR-TEST.md`.

## Cut-word retest of the booth check 35991049, pass mark written before the run (27 December 2026)

Second private seed, not seen by the checker's author. Two ways, reported apart: as before, and with the song's own dry
voice given to the checker (the twin's for a cut-word file, else the file's own), which an engine holds but here is exact,
so it is the best case. **Passes**, judged with the own voice: `word_cut` catches at least 7 of the 8 clear and 6 of the 8
subtle cut words, and at most 1 of the 40 clean files has any check failed.

**Result: not passed.** Caught by `word_cut`, clear / subtle, and clean files with any check failed: as before 8 of 8 /
3 of 8, 2 of 40; with the own voice 8 of 8 / 4 of 8, 0 of 40. The subtle cuts fall short of 6. One clean file failed my
kick-timing verification (22.5 ms on the full mix, 1.8 ms on its drums alone: the measure, not the file).

## Next cut-word retest: third unseen seed, mark written before any run (27 December 2026)

For the next checker head. 16 subtle cut words instead of 8 (8 clear, 40 clean as before). The own voice is given **as a
booth would hold it**: stretched by 2 to 6 % with Rubber Band and back, then shifted by up to 20 ms (my choice of
numbers). **Passes**, judged on that reading: `word_cut` catches at least 7 of the 8 clear and 12 of the 16 subtle cut
words, and at most 1 of the 40 clean files has any check failed. The reading as before and with the exact own voice are
reported beside it. The kick-timing check of a clean file now reads the drums alone (it took other sounds in the full mix
for the kick), with the limit back to 5 ms.

**Third seed, checker `fbd17ae0` (28 December 2026): passed.** Caught by `word_cut`, clear / subtle, and clean files with
any check failed: own voice as a booth holds it 8 of 8 / 15 of 16, 0 of 40 (the judged reading); exact own voice the
same; without own voice 8 of 8 / 9 of 16, 3 of 40. All 40 clean files passed verification. Limits: planted cuts in
synthetic arrangements on read speech, one seed; no sung voice, and no listener has judged it.
