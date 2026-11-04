# Producer ears: checklist of builds (DJAI-116)

Goal (DJAI-083, 114): the engine judges a mix the way a major-label producer does, without
waiting for a person to listen. Each item is a check the critic (`src/djai/lean/ears/`) can run.
Status words: **have** = a check exists; **partial** = covers part of it; **build** = not yet;
**limit** = can only be approximated, because no measurement replaces a person's feeling.
A check is done when it has a test and is calibrated on real mixes.

## Order of work

### 1. Reference comparison (first, because professionals calibrate this way)
- [ ] **build** Reference profiles stored as numbers only, never audio: tonal balance, loudness, dynamics, stereo, low end, per genre and tempo.
- [ ] **build** Compare each song section and each join against the profile; report distance per area.

### 2. Tone
- [x] **have** Low-mid mud in transitions (`lowmid_mud`).
- [ ] **build** Harshness and resonance peaks (2-6 kHz) across the mix.
- [ ] **build** Sibilance on vocals.
- [ ] **build** Thin or boomy low end against the reference.

### 3. Balance
- [x] **have** Double bass, double vocals, buried incoming song, FX too loud or inaudible.
- [ ] **build** Vocal sits on top: vocal against backing level, section by section.
- [ ] **build** Kick and bass working together: masking and timing.
- [ ] **in progress** Melody clashes in overlaps (DJAI-113).

### 4. Space
- [ ] **build** Stereo width, mono compatibility (what collapses on a phone or club mono sum).
- [ ] **build** Depth: reverb tails and wash across joins.

### 5. Dynamics
- [x] **have** Loudness steps, limiter load, energy drops.
- [ ] **build** Over-compression: crest factor by section against the reference.
- [ ] **build** Section contrast: does the chorus really lift over the verse?

### 6. Groove and timing
- [x] **have** Flams, cuts off the one, tempo holds, bridge tempo.
- [ ] **build** Groove feel: microtiming and swing kept through stretching and blends.

### 7. Pitch and harmony
- [x] **have** Key clash by Camelot distance.
- [ ] **build** Measured harmonic clash at the overlap, from actual chords, not just the song's key.
- [ ] **build** Pitch artefacts from stretching (Rubber Band), and out-of-tune vocals.

### 8. Translation
- [x] **have** FX audibility on a phone speaker.
- [ ] **build** Whole-mix checks for phone, car, earbuds and club curves.

### 9. Song and arrangement (approximation)
- [x] **have** Chorus complete, entry on first phrase, transition runs into next section.
- [ ] **build** Hook strength: repetition, melodic and lyric prominence.
- [ ] **build** Boredom detector: long stretches with no new element.
- [ ] **build** Effect and transition variety across the whole set (fills and joins counted today).

### 10. Feeling
- [ ] **limit** Emotion, vibe, "does it give you something". Approximate with the optional Audiobox Aesthetics model (`ears/learned.py`, CC-BY-4.0, off by default) and the user's notes. Report honestly as an estimate.
- [ ] **build** Every listening note from the user becomes a calibration entry and, where needed, a new check.

### 11. Stems (DJAI-112, 114)
- [ ] **in progress** `ears/stemcheck.py`: clean drums, vocals, melody, calibrated on test mixes with known stems.

## Not engine checks
Business knowledge (budgets, split sheets, sample clearance, credits, delivery specs) is out of scope for the critic.
