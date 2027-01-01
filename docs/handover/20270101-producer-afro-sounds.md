# The producer's Afro and amapiano sounds (1 January 2027, DJAI-695, DJAI-696)

**State: made and measured. Nobody has heard any of them. None is called good: the owner's ear is the last step.**

## What is there
`src/djai/lean/producer/sounds_afro.py`, our own synthesis except the djembe (CC0 recordings); tests in
`tests/test_lean_producer_sounds_afro.py`; rows in `sound_yardstick.json`.

| Sound | What it is |
|---|---|
| `bass.log_deep`, `bass.log_wood`, `bass.log_dirt` | FM log drums (Chowning): round falling tone; wooden knock and click; growl that stays through the tail |
| `shaker.shekere`, `perc.shekere_slap` | beads as random collisions (after Cook's PhISM); strokes alternate down and up; slapped gourd |
| `perc.talk_open`, `perc.talk_up`, `perc.talk_down` | talking drum: skin modes with a squeeze that lands on the written note, so it plays in the song's key |
| `keys.organ_deep` | drawbar-like house organ with a percussion knock |
| `stab.deep` | detuned saws, added harmonic by harmonic, opening and closing quickly |
| `djembe.bass`, `djembe.tone`, `djembe.slap` | CC0 recordings (Karoryfer Swirly Drums), takes sorted into strokes by their spectrum, not by ear |

Kept by others: marimba, kalimba and balafon (instruments builder), `hit.djembe` and the congas (hits builder), `bass.log` (bass).
`styles/afro_house.toml` now names the shekere, organ and stab; the amapiano builder was told when to use which log drum.

## Measured
- Shared yardstick: no fault on any of the thirteen (onset, level, cut tail, DC, stereo lows, velocity, pitch).
- Log drum tails within 5 cents of the written note from MIDI 28 to 45; talking drum within 12 cents from 0.16 s.
- Inside a 16-bar beat on store song 66 (G minor, 125 BPM, run at 115): its hook on marimba, then the singer's chorus. Set
  beside the parts of the human remix of the same song (`docs/research/producer/remix-parts.json`: a splitter's estimate of a
  128 BPM club remix, so a rough bar), each part's own level taken off:
  - log drums, 400 Hz to 3.2 kHz: dirty and wooden within 1 to 6 dB of the remix's bass, deep 10 to 32 dB darker (meant
    round); 100 to 200 Hz all three 4 to 12 dB leaner.
  - organ: fuller than the remix's other instruments at 200 to 800 Hz, 6 to 25 dB darker from 1.6 to 3.2 kHz.
  - drums as a whole: peaks 22 dB over the average against the remix's 12.5; the mix stops at -11 LUFS with the limiter at
    its 8 dB. That is the drum bus and the mix's work, not one sound's; answered since by the drum-bus recipe in
    `docs/proof/PRODUCER-AFRO-DROP66-20270101.md` (drums alone 10.5 dB, mix -8.1 LUFS, with other drum sounds).

## Missing
- Nothing here has been judged by ear.
- The kit builder's drums were not compared with these.
