# Producer ears: checklist of builds (DJAI-116)

Goal (DJAI-083, 114): the engine judges a mix the way a major-label producer does, without
waiting for a person to listen. Each item is a check the critic (`src/djai/lean/ears/`) can run.
Status words: **have** = a check exists; **partial** = covers part of it; **build** = not yet;
**limit** = can only be approximated, because no measurement replaces a person's feeling.
A check is done when it has a test and is calibrated on real mixes.

## Order of work

### 1. Reference comparison (first, because professionals calibrate this way)
- [x] **have** Reference profiles stored as numbers only, never audio: tonal balance, loudness, dynamics, stereo, low end. One playlist-wide profile: 40 songs do not allow a split per genre or tempo (`docs/PROGRESS.md`, 5 Nov 2026).
- [x] **have** Compare each song section and each join against the profile; report distance per area.

### 2. Tone
- [x] **have** Low-mid mud in transitions (`lowmid_mud`).
- [x] **have** Harshness and resonance peaks (2-6 kHz) across the mix.
- [x] **have** Sibilance on vocals.
- [x] **have** Thin or boomy low end against the reference.

### 3. Balance
- [x] **have** Double bass, double vocals, buried incoming song, FX too loud or inaudible.
- [ ] **build** Vocal sits on top: vocal against backing level, section by section.
- [ ] **build** Kick and bass working together: masking and timing.
- [ ] **in progress** Melody clashes in overlaps (DJAI-113).
- [x] **partial** What plays at once, bar by bar, per deck: clutter, two harmony parts, seconds with no voice (`ears/transition_judge.py`, provisional).

### 4. Space
- [x] **have** Stereo width, mono compatibility (what collapses on a phone or club mono sum).
- [ ] **build** Depth: reverb tails and wash across joins.

### 5. Dynamics
- [x] **have** Loudness steps, limiter load, energy drops.
- [x] **have** Over-compression: crest factor by section against the reference.
- [x] **have** Section contrast: does the chorus really lift over the verse?

### 6. Groove and timing
- [x] **have** Flams, cuts off the one, tempo holds, bridge tempo.
- [ ] **build** Groove feel: microtiming and swing kept through stretching and blends.

### 7. Pitch and harmony
- [x] **have** Key clash by Camelot distance.
- [x] **partial** Measured harmonic clash at the overlap, from actual chords (`music/clash.py` through `ears/transition_judge.py`). No listener has rated its scale.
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
- [x] **partial** "Does this make sense": each join rated on what carries from one song to the next, and the mix held to its worst join (`ears/transition_judge.py`, `report.strict_score`, `docs/PRODUCER-KNOWLEDGE.md`). One graded mix so far: a sanity check.
- [ ] **build** Audio quality at a join (artefacts, dirty loops, dull stems): no check yet, so no mix scores 9.
- [ ] **limit** Emotion, vibe, "does it give you something". The optional Audiobox Aesthetics model (`ears/learned.py`, CC-BY-4.0) was measured on real mixes: it catches gross damage but does not rank DJ transitions, so it stays off and advisory. That leaves the user's notes.
- [ ] **build** Every listening note from the user becomes a calibration entry and, where needed, a new check.

### 11. Stems (DJAI-112, 114)
- [ ] **in progress** `ears/stemcheck.py`: clean drums, vocals, melody, calibrated on test mixes with known stems.

## Not engine checks
Business knowledge (budgets, split sheets, sample clearance, credits, delivery specs) is out of scope for the critic.

### 12. Genre (DJAI-083, 116)
- [x] **partial** `genre.py` + `genre_rules.json`: genre family, rhythm pattern and a data table of DJ rules. 21 of 40 songs on the strict check, in sample. Advisory: nothing acts on it yet.
