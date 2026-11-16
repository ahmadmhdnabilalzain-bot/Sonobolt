# Real scratching vs ours (DJAI-289..291), 10 Nov 2026

References (research data only, never product audio):
- Mr Viktor, "Scratch Game: Daily Thrill Freestyle" (scratchscience), sha256 6ed7926df6dbda0422c2846c7644887c900569b47eac4bef9e8f21206392b885, 146.5 s.
- DJ Blakey, "90s Hip Hop Mix: 16 Songs In 5 Minutes", sha256 5257c076e9e939c1d36b77a3ef5c5d8e617e3751d7c4be9037a216fceef2a47c, 312.4 s.

Data: `work/` (ref_bsr4_*.json, ref_hpss.json, blakey_*.json, ours_*_private.json, spectrogram sheets). Nobody listened; Blakey
technique labels are read from spectrograms.

## 1. Scratch vs beat (Mr Viktor)
Separation: engine BS-Roformer 4-stem on CPU. Scratch = vocals + (mix − drums − vocals) above 150 Hz; beat = drums + remainder
below 150 Hz. HPSS rejected (fast glides land in neither part). Grid 80.0 BPM.
- Scratch − beat, median: whole −2.2 LU (p10..p90 −3.0..+0.6); intro −2.8; main −1.6. Integrated scratch −16.0 LUFS vs beat
  −14.0 LUFS; mix −11.9 LUFS. The scratch sits loud and forward, 0-3 LU under the beat.

## 2. Strokes, speed, fader (Mr Viktor, intro)
- Stroke length p10/median/p90 20 / 95 / 452 ms; gaps 5 / 45 / 150 ms (main 10 ms).
- Level rise to −3 dB median 15 ms (p90 60); fall 20 ms (p90 162).
- Sharp fader edge in 39 %, out 29 % (main 16 % / 11 %).
- Peak speed median 1.14, p90 2.28 (relative to the performance's median pitch).
- In-stroke speed range median 0.08 octave, p90 0.78 octave; speed peaks early (position 0.27).
- Density 2.24 strokes per beat (main 1.64).
- Rhythm on the grid: not measurable with this method (needs a better onset model or an ear transcription).

## 3. What is scratched
- Mr Viktor's scratch layer: centroid p10/median/p90 406 / 765 / 1568 Hz; 10 % rolloff 237 Hz; voiced, vowel-like, pitch about
  137 Hz, harmonics to 1.5-3 kHz, no sub-bass.
- Ours: v7 C (sine kick, E1 41 Hz) centroid 65 Hz; v6 p2 B (stem kick, saturated) 152 Hz; v5 p2 C 80 Hz. v7 is 3.5 octaves
  below real scratching; phones and laptops barely play 41 Hz.

## 4. Transitions with scratches (DJ Blakey, about 99.4 BPM)
About 13 true transitions; about 4 carry a clear scratch (61.3, 94.7, 206.2, 246.1 s):
- Length 1.3-3.7 s (2-6 beats), starting 2-6.6 beats before B's 1, ending 0-0.7 beat before it.
- Mix loudness during the scratch within −2.7..+0.9 LU of A just before.
- A keeps playing in 3 of 4 (lows unchanged or −2 dB); one cut.
- Source: a mid-range tonal or vocal hit, fundamental about 190-440 Hz; mix centroid rises 130-270 Hz during it.
- Motion: sweeps of 0.8-1.8 octave, glide p90 4-6 octaves/s, 2.3-3.7 sweeps per beat.
- B lands on the 1 with a hard cut; one adds a spin-back first.

## 5. Comparison (same tool, 2.6 s before B's 1)
| Statistic | Mr Viktor | Blakey | v7 C | v7 off by |
|---|---|---|---|---|
| Scratch − music | −2.2 LU | mix ±2 LU | 0 (+3.6 vs carved bed) | level OK; our bed is over-carved |
| Centroid | 765 Hz | 450-1300 Hz | 65 Hz | 3.5 octaves low |
| Stroke length median | 95-150 ms | – | 150 ms | OK |
| Gap median | 10-45 ms | – | 20 ms | OK |
| Fader edges in/out | 39 % / 29 % | transforms | 38 % / 25 % | OK |
| In-stroke speed range p90 | 0.78-0.9 oct | 0.8-1.8 oct | 0.47 oct | about half |
| Level rise median | 15 ms | – | 50-100 ms | too slow |
| Strokes per beat | 1.6-2.2 | 2.3-3.7 | 1.9 | OK |
| Length before B | – | 1.3-3.7 s | 1.8 s | OK |
| A under the scratch | – | playing, lows kept | carved to 350 Hz, −6 dB | stripped too much |
| Source | voiced vowel ~137 Hz | tonal/vocal hit 200-450 Hz | 41 Hz sine kick | wrong sound |

## 6. Proposed rebuild (not built)
1. Source: a mid-range hit from B in key (first sung word/vowel or hook from B's vocal/melody stem; fundamental 120-450 Hz,
   centroid 500-1500 Hz); second choice B's snare/clap or B's kick high-passed and pitched into 120-250 Hz; third the Citizen DJ
   vowels. Neither reference scratches a kick.
2. Motion transfer from his statistics (not his performance): strokes ~95 ms, gaps 10-45 ms, ~1/3 fader-cut, level rise ~15 ms,
   in-stroke range p90 0.8 octave, peak up to ~2.3x, 2-3.7 sweeps per beat; babies, chirps, a transform in the last beat.
3. Placement: 2-6 beats ending 0-0.7 beat before B's 1; A keeps playing (lows −2..−6 dB, no 350 Hz carve, no fade); B on the 1
   with a hard cut; scratch about 1 in 3 transitions.
4. Level: scratch − beat −3..+1 LU; mix during the scratch within ±2 LU of A before.
5. Judge rules R37-R45 as distances to these statistics (p10-p90 widened ~25 %), blocking; R36 cap to ~3.7 s.
6. Gate: recompute this table on new renders; all pass; then one pair to the owner, once.

Unmeasured: stroke placement on the grid and swing; forward/back asymmetry; whether reversal is heard; "smooth" (his ear).
