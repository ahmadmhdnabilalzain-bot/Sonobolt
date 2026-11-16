# Scratch demos v4 (10 Nov 2026): the strict gate with real inputs

**Not for the owner yet.** Implemented and measured on two songs; nobody has listened. Code: branch
`claude/scratch-prototype-20261110` (`scratch_context.py`, `scratch_demo_v4.py`, `scratch_transitions.word_hits`,
`scratch_ttm.chirp(on_grid=True)`); judge: `claude/scratch-judge-20261110` (merged into the prototype branch).
Scratches stay OFF in customer mixes; nothing in the engine imports any of this.

Songs: A = playlist #23, B = playlist #18 (as v3). Sounds: Citizen DJ Tony Schwartz clips (`../sounds/citizen-dj/`,
MANIFEST-citizen-dj.md) and Bronxio 239467 (CC0) for the v3 re-renders.

## What the gate now gets (it got none of this in v3)
- Vocal activity of A and B: the engine's BS-Roformer 4-stem vocals head (pinned weights) on A 10-82 s and B 0-22 s,
  with the engine's activity rule (mix.report.vocal_overlap: 50 ms frames > p95 - 15 dB and > -45 dBFS), gaps < 250 ms
  bridged, 100 ms padding. A sings 16.0-17.8 s, then 24.7-63.1 s and from 72.8 s (unstretched A).
- B's key: setplan.estimate_key on B's whole mix: E minor (margin 0.12 over G major, a heuristic, not a probability).
  The same estimator on B's first 22 s of melody stem says A major: the key is uncertain.
- Dry scratch stem, mix history = [] (a demo is its mix's first transition), source declaration from the manifest
  (R11 licence key `loc-free-reuse` for the Library of Congress grant).

## Results: in-memory gate and the judge on the decoded MP3s agree (strict mode)
(see `clips/judge_on_mp3_strict.json` and each `<name>.json`; R5 = offset/scatter, R17 = tonalness/in-key share)

| Clip | Verdict | Blocking failed | Advisory failed | Key numbers |
|---|---|---|---|---|
| v3r_stutter_intro | PASS | - | R10b (+3.1 LU over A) | v3 as rendered; A cut before the hits, so no vocal under them |
| v3r_power_in_b_first_hit | FAIL | R3 (1.0 s of scratch over A's singing) | - | v3's bar 15 sits in A's verse |
| v3r_handoff_phrase | FAIL | R3 (1.02 s over A's singing) | R19 | |
| v3r_throw_fade_echo_at_b | FAIL | R3 (0.28 s over A's singing) | R19 | |
| v4_stutter_intro | PASS | - | R10b (-1.8 LU) | B's own first hit, trimmed to its transient, 8.5 dB under B's level by the level fit |
| v4_word_hits ("hey", -1.9 st) | PASS | - | R19, R21 | R10 -15.4 dB, R10b -15.6 LU (the K cap binds); R17 in-key 0.62 (limit 0.60: marginal) |
| v4_baby_ahh_power_in ("uh", +4.2 st) | PASS | - | R6 (36 % flams), R19 | R10 -3.0 dB but R10b -23.8 LU |
| v4_handoff_phrase_ahh | PASS | - | R6 (39 %), R19 | R10 -3.0 dB, R10b -23.9 LU |
| v4_throw_fade_yeah ("yeah", +0.4 st) | PASS | - | R19 | R10 -3.0 dB, R10b -19.3 LU, echo at B's tempo (R18 pass) |

All v4 clips: 0 new clicks, true peak -2.8 dBTP, B's beat 1 clear by 107 dB, gap before B 51-182 ms.
Level sweep for the owner's ear (same clip, R10 at -9 / -6 / -3 / -1 dB = K-weighted -29.8 / -26.8 / -23.8 / -21.8 LU
under the music): `sweep-r10-minus9`, `sweep-r10-minus6`, `clips/v4_baby_ahh_power_in`, `sweep-r10-minus1`. All pass.

## Fixes made while iterating (each measured)
1. A's final bar is chosen vocal-free (bars 7/8 of A, between its intro line and verse); v3's bar 15 is in the verse.
2. Grid phase: librosa's grid sat 22.8 ms after A's own hits (393 attacks), 20.7 ms for unstretched A, 13.5 ms for B.
   Every scratch on that grid flammed against A (R6 50 %) and B entered 13-24 ms into its first kick. v4 moves each
   grid onto the song's own attacks (after: -2.7 / -1.2 / -5.8 ms) and B's beat 1 onto its nearest attack (-5.4 ms).
3. Level: the v3 band rule left the "ahh" 6-8 dB OVER the music on the judge's R10; v4 lowers each scratch until R10
   is 3 dB under its limit (a choice), from the judge's own measure.
4. Chirps: v3's second chirp sound sat 33-35 ms before the 16th (R5 fail once A's grid was right); on-grid chirps open
   both sounds on 16ths.
5. Sources tuned by record speed so most of their chroma sits in B's scale (smallest shift within 0.02 of the best).

## Honest limits (measured vs. needs his ear)
- PASS = breaks no written rule. R4 and R24 (musical sense) are never checked. Nobody has listened.
- R10 and R10b disagree: at R10 <= 0 the voice scratches are 19-24 LU under the music K-weighted, probably too quiet
  to hear in the mix; the stutter is -1.8 LU. Only the owner's ear can set this (the sweep is for that).
- R17 hardly discriminates: librosa chroma puts B's own whole song at 0.600 in its own estimated key and random
  material near 7/12 = 0.583. The voice clips pass R17 through tonalness < 2 (unpitched enough), not through key.
- R6 (advisory): 36-39 % of the ahh attacks still land 12-40 ms from one of A's hits; A's hits scatter 14 ms (median
  abs) around even the corrected grid. Stable over composer seeds 0-6. Possibly what he hears as "not on the beat".
- Vocal activity is the bsr4 vocals head alone (the customer recipe uses SYH Mel-Band, not in this session); B's key
  from its mix, not whole-song stems. Two songs only; the clips exit A at bar 7-8, which a real set would not do.
- The Citizen DJ sources are 1950s-80s field recordings; the "ahh" is a 0.65 s "uh" and the voices carry some hiss.

## After the owner's listening (DJAI-281: "I didn't hear any scratch")
- The R10-driven levels were inaudible, so R10 is now advisory. **R10b** (K-weighted loudness of the scratch layer minus
  the music, LU) is now blocking and two-sided: -15 LU <= x <= -6.5 LU. These bounds are provisional.
- R10b measured on the clips he judged: v1 technique clips +1.1..+1.5 and v1 transitions -7.0..+4.1, all "louder than the
  beat". v2 technique clips -4.6..-4.3 and v2 transitions -6.0..+1.1, all "way too loud". v4: word hits -15.6, the voice
  clips -19.3..-23.9 and the stutter -1.8 (B's own audio), none heard as a scratch.
- Under the new bounds all five v4 clips he heard FAIL R10b. Four are too quiet; word hits at -15.6 LU sat just inside
  the first draft's -18 LU bound, which is why the bound is now -15. The stutter fails as too loud (-1.8 LU).
- Blind ladder: `ladder/` (see its README; the key is in `ladder/private/KEY.json`).
