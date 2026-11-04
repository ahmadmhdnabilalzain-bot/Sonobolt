# DJAI producer brain: capability map

Target (user, 4 Nov 2026): the engine works like a top senior producer, mix
engineer and DJ, with its own ears. It runs fully automated: render, listen,
fix, and only then deliver. Status words: **built** (code and tests exist),
**building** (agent working now), **next**, **later** (research needed).

## 1. Ears (self-critique and automatic revision)
| Capability | Status |
|---|---|
| Critics for beat alignment/flams, cuts on the one, chopped words, clicks, double bass, double vocals, key clash, low-mid mud, loudness steps, dead air, energy drops, FX audibility (incl. phone speaker), intro vocal bleed and loop seams | building (`ears/`) |
| Producer-style review (`critique.md`) with timestamps and fixes | building |
| Render → critique → revise loop: retry with another cue, chorus, overlap, fill or level until the critics pass | next |
| Learned perceptual "ear" (quality/aesthetics model, if the licence allows commercial use) | building (research) |
| Gold set of the 30 songs, with hand-checked cues as the regression benchmark | next |

## 2. Analysis (Rekordbox/Serato class and beyond)
| Capability | Status |
|---|---|
| Beat grid (Beat This!), constant/curved tempo, drift checks | built |
| Beat 1 by weighted vote (kick, bass, harmony, lyric line starts, phrase periodicity) and self-QA flags | building |
| Phrase labels, hot cues, 3-band waveform | built; wiring in progress |
| Song structure from reference lyrics (LRCLIB) aligned to Whisper | built (30/30 found; beat-level check flags 22) |
| Energy per song with confidence; online lookup when unsure | building |
| Key / Camelot | built (Krumhansl; improve with a chord model, next) |
| Chord and melody transcription (for harmonic mixing, mashups, remixes) | later |
| Genre/style and rhythm-family detection (house, afro, amapiano, reggaeton, Arabic iqa'at incl. 2/4) | later |
| Vocal analysis: lead vs ad-lib vs backing, hook detection, words for wordplay | later |
| Danceability, mood/valence, crowd suitability | later |

## 3. Production (DAW-class back end)
| Capability | Status |
|---|---|
| Timeline/tempo map, sample-accurate clips, fades, automation lanes | building (`daw/`) |
| DJ 3-band EQ with kill, filters, tempo-synced delay, reverb, bus compressor, true-peak limiter | building |
| Mixer: tracks, buses, sends, master at −3 dBTP | building (limiter built in `levels.py`) |
| Sampler: CC0 sound library (claps, rolls, percussion, FX) | built (`sounds.py`) |
| Fills and sweeps locked to tempo, ending on the downbeat | built; levels being raised to audible |
| Synth and drum programming, bassline/chord generation (for remixes) | later |
| Pitch shifting for key matching; vocal processing (de-ess, tuning check) | later |

## 4. Arrangement and DJ craft
| Capability | Status |
|---|---|
| DJ-edit format: intro → chorus → verse 1 → mix chorus | building (`djedit.py`) |
| Full-songs preset (whole songs via intros/outros) | built, not yet rendered on real songs |
| Bass-knob swap, tempo meet, echo-out, risers | built |
| Set planning: BPM, key, energy flow, client constraints | built; energy rule building |
| Half/double-time blends | next |
| Loops, acapella-over-instrumental, mashups, wordplay, scratches | later (DJAI-056/065) |
| Genre remix ("Beat It → house") | later (docs/REMIX-RESEARCH.md) |

## 5. Engineering rules (the engineer's knowledge, in code)
Gain staging (each song peaks at −3, master hard limit at −3), one bass at a time,
effects end ½–1 bar before events, cuts on the one, fill levels audible but not
dominant, overlap EQ, and constant energy through transitions: building
(`daw/engineer.py`). Every rule cites its ledger ID.
