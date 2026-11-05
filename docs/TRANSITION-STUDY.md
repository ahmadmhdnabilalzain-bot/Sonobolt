# How real DJs move between songs: measured study

5 November 2026. Numbers and short notes only. No audio, set stems or lyrics are in this repo. Aggregates for code: `src/djai/lean/ears/reference_transitions.json`. Detectors: `src/djai/lean/ears/transition_study.py` (tests: `tests/test_lean_transition_study.py`).

Read this first: **nobody listened to any of this.** Every label comes from signal rules. Strengths are rule margins, not probabilities. Section 2 says how far each label held on known truth.

## 1. What was studied

| Group | Material | Seams | Time between seams, median | Change zone, bars, median (p10-p90) | Cut | Short blend (4-7 bars) | Long blend (8+) |
|---|---|---|---|---|---|---|---|
| Battle routines | 2 Red Bull 3Style world final sets, 1 DMC world final routine | 75 | 18 s | 2 (0-8) | 57 % | 27 % | 16 % |
| Club quick mix | Set A, 49 min, 78 tracks | 77 | 34 s | 5 (1.6-11.4) | 17 % | 47 % | 36 % |
| Club long play | Set B, 68 min, 30 tracks | 29 | 136 s | 8 (2-14.4) | 14 % | 31 % | 55 % |
| **Ours** | `lift_new10_final`, 15.6 min, 10 songs | 9 | 91 s | 8 (5-12.8) | **0 %** | 33 % | 67 % |

- Sets A and B are mostly English rap, R&B and party pop with some Spanish and Portuguese, judged from Whisper's language and from few bars having a kick on every beat. **There is no house, techno or trance set here**, so 4/4 long-blend habits come from the literature in section 8.
- Windows: HTDemucs (internal study only, CPU, 6 threads) on 96 min of audio round the seams. Stems cover ±6 bars on set A and ±12 on set B and ours. Routines were separated whole.
- Downloaded audio was study-only and has left the working folder; section 11 says exactly how.

Parameters by tempo band, all reference seams:

| Played tempo | Seams | Cut | Zone bars, median | Kick on every beat |
|---|---|---|---|---|
| under 90 | 37 | 32 % | 4 | 3 % |
| 90-110 | 79 | 34 % | 4 | 9 % |
| 110-135 | 27 | 44 % | 4 | 22 % |
| over 135 | 27 | 19 % | 8 | 4 % (likely tracker doubling) |

Tempo band barely changes the habit. The set's style does: a routine's cut rate is about 3 times a club set's.

## 2. Method and how far it can be trusted

Per seam, 16 bars each side on the Beat This! grid:

- **Seams**: novelty on log-mel and chroma. Chapter marks only narrowed the search on sets A and B. Routines had no marks.
- **Which song is playing**: `song_presence`, how much of each song's distinctive log-frequency bins remains. NMF dictionaries were tried first and dropped: only 0-13 dB between songs on our own truth.
- **Change zone**: bars where neither song leads by 0.5 presence.
- **Stems**: level per bar, plus the same presence measure per stem.
- **Cut point**: the largest beat-to-beat step towards song B.
- **Word links**: Whisper on the vocal stem, against a chance rate from mismatched seams.

Known-truth test: each technique built 7 times from our own songs, then measured the same way. The stem-based labels (drop swap, acapella) could not be tested this way because these test joins had no separated stems.

| Built as | Cut | Short | Long | Bass swap | Balance move | Loop | Brake | Scratch |
|---|---|---|---|---|---|---|---|---|
| Hard cut | .71 | .29 | 0 | .14 | .14 | 0 | 0 | 0 |
| Cut + echo | .57 | .29 | .14 | .14 | .29 | 0 | 0 | .14 |
| 8-bar crossfade | 0 | .71 | .29 | .14 | 0 | 0 | 0 | .14 |
| 8-bar bass swap | 0 | .43 | .57 | .29 | 0 | 0 | 0 | 0 |
| Lowpass, then cut | .71 | .29 | 0 | .14 | **1.0** | 0 | 0 | 0 |
| Loop, then cut | .57 | .43 | 0 | .14 | .14 | **.43** | 0 | 0 |
| Brake, then cut | .57 | .43 | 0 | .14 | .71 | 0 | **.29** | 0 |
| Scratch, then cut | .57 | .43 | 0 | 0 | .29 | .86 | 0 | **.43** |

Confidence in each label:

| Label | Confidence | Why |
|---|---|---|
| Cut vs blend | Good | No blend read as a cut; about 30 % of cuts read as short blends, so cut shares are low estimates. Zone resolution about ±2 bars: our true 8-bar joins read 16, 9, 8, 8, 8, 5, 5 |
| Balance move (filter) | Medium | Finds every test filter, but 14-29 % false on other joins. The 35-52 % measured is not all filters, and ours reads 44 % with 2 true sweeps |
| Scratch | Medium | Misses over half; 0-14 % false |
| Loop | Low | Misses over half. Scratched audio also triggers it. Frequencies are floors |
| Brake | Low | Misses 70 %, no false hits |
| Bass swap | Low | Finds 29 %, 14 % false. The 7-16 % measured is not a usable frequency |
| Echo and reverb tail | Low | Read from the vocal stem where no new vocal follows. Unit-tested only. Test joins had no vocal stem. Our echoes end on the downbeat by design |
| Vocal overlap | **Failed** | Reads 4 bars on our mix, where the true overlap is 0. No vocal-on-vocal rule is claimed |
| Tone play, flare, crab, finger drumming | **Not detected** | No claim made. Scratch style names are low strength too |
| Song form (hook, verse) | Not labelled | Only energy against the next or last 16 bars and vocal presence are reported |
| Half or double-time pivots | Unusable | 11 of 12 flagged seams have an unsteady tracker either side |

Seam finding: on our mix, 8 of 9 known joins were found within 6 s. Unaided recall against chapters was 62-86 % with precision 18-46 %, partly because chapters are coarse. Routines have no chapters, so some of their "seams" are section changes inside one song. Their seam count is an upper bound and their time between seams a lower bound.

## 3. Technique frequencies

Share of seams carrying each label. A seam can carry several.

| Technique | Routines | Quick mix | Long play | Ours | Typical parameters |
|---|---|---|---|---|---|
| Quick cut | 57 % | 17 % | 14 % | 0 % | 48 % within 60 ms of a beat, 37 % of a downbeat (chance at 100 BPM: about 24 % and 6 %) |
| Short blend | 27 % | 47 % | 31 % | 33 % | 4-7 bars |
| Long blend | 16 % | 36 % | 55 % | 67 % | 8-14 bars |
| Balance move | 52 % | 35 % | 52 % | 44 % | 16-32 dB over 1-2 bars, both lowpass and highpass |
| Kick gap before the seam | 23 % | 17 % | 31 % | **0 %** | 1-3 bars |
| Drop swap (kick gap, then incoming near its peak) | 11 % | 3 % | 7 % | 0 % | Incoming within 3 dB of its next 16-bar peak |
| Scratch at the seam | 15 % | 1 % | 3 % | 0 % | Section 6 |
| Acapella over instrumental | 13 % | 13 % | 3 % | 0 % | 2+ bars. Low strength; 0 on our mix, whose true count is 0 |
| Echo out | 9 % | 14 % | 10 % | 11 % | Vocal tail median 0.8-1.0 beat, p90 2.5-3.7 beats |
| Loop and exit | 1 % | 1 % | 3 % | 0 % | Floors |

## 4. What makes the good ones work

Measured rules. Medians are across groups unless a count is given.

1. **The seam changes shape from join to join.** Zone p90 minus p10 is 8-12 bars in every reference group. 7 of our 9 joins are the same 8-bar shape by construction.
2. **The outgoing song leaves on its voice, without its low end.** Last 2 bars, dB against the stem's own p90: bass -18 to -33, drums -11 to -15, melody -5 to -10, vocal -3 to -7. Low end gone with the voice still up: 34-61 % in the club and 3Style sets, 15 % in the DMC routine.
3. **The incoming song often arrives voice first, low end later.** First 2 bars after the zone: bass -7 to -34 dB, drums -9 to -15, vocal -4 to -5. Incoming bass at least 12 dB down: 38-72 % of seams.
4. **Bass is rarely doubled.** In zones of 4+ bars, both bass lines read as present for at most 2 bars in 52 of 99 and at most 4 bars in 66 of 99.
5. **Exit and entry both happen near the song's peak.** Exit is 1.1-1.2 dB under its last 16 bars' peak, entry 1.2-1.9 dB under its next 16. Nobody fades out of a low point.
6. **Vocals are not avoided at a seam.** A vocal is active at exit in 72-97 % and at entry in 88-94 %.
7. **Level holds.** Zone against the 4 bars before: median 0 to -0.9 LU, p10 -1.7 to -5.1. Step across the seam: median 1.3-1.9 LU, p90 under 4.8.
8. **Tempo is flat at the seam.** 106 of 141 steady seams have a gap of 3 % or less, with a median drift before the seam of 0 %.
9. **Key is not a hard gate.** Only 18 of 35 clear-key seams are within 2 Camelot steps. The sample is small and key fit is noisy, but it does not support blocking on key.

## 5. Big tempo gaps and genre jumps

The owner called our 35 -> 33 bridge "horrible, instrumental with instrumental, extremely random". It runs 108 -> 128 BPM, an 18.5 % gap.

| | Gap 3 % or less (n=106) | Gap over 8 %, steady sides (n=14) | Ours 35 -> 33 |
|---|---|---|---|
| Drums fall 12+ dB in the zone | 73 % | **93 %** | Yes, then a generated kit plays through the tempo change |
| Lowest drums bar, dB | -22 | **-30** | -21 |
| Lowest melody bar, dB | -10.5 | **-24** | -43 |
| Beat interval spread in the zone (CV) | 0.02 | **0.29** | 0.52, a programmed ramp |
| Vocal within 2 bars on a side | 91 % | 86 % | Incoming only |
| Zone, bars | 5 | 4.5 | 12 |
| Drift before the seam | 0 % | 0.8 % | 9.8 % |
| Balance move | 38 % | 50 % | Yes |

The actual moves, from the 14 seams. This is a small sample.

- **They do not ride the tempo.** Median drift is 0.8 %. They let the beat go: the tracker's beat spread is 14 times wider through the seam. It is free time, not a ramp.
- **13 of 14 pull the drums out.**
- **5 of 14 hold one thing across the gap**: a vocal (2) or a melody (3).
- **8 of 14 let nearly everything fall, 14+ dB at some bar.** That is a breath, then the next song. The last seam dips less than that everywhere, on a half or double-time reading.
- **11 of 14 land the next song with its vocal on.**
- **They are short**: 4.5 bars at the median, 5 of 14 at 3 bars or fewer.
- **They are rare.** Over 8 % is 14 of 141 steady seams. Long play climbs in small steps, with long plateaus at one tempo.

Where ours differs: we add new material and programmed acceleration for about 12 s, and the outgoing side has no voice. No reference seam shows a measured drum part continuing through a tempo change, though a DJ tool track would be indistinguishable from a song here. Practitioner reports agree on echo and reverb bridges, slowing a loop, half-time pivots and an 8-bar ramp for 130 -> 108. Those are single sources, section 8.

## 6. What wordplay and scratches look like as signals

**Wordplay** (from reading Whisper's words at the seams, none kept here):

- **Shared content word across a seam**: 3Style 6 of 21 seams where both sides are sung, against a chance rate of 0 % from mismatched seams. Long play 1 of 16 (chance 1 %).
- Quick mix reads 15 of 47 (chance 1.2 %), but about half of those look like one hook carrying on, which a misplaced seam also produces. Not counted as evidence.
- **My reading: about 6-8 of 62 3Style seams are deliberate.** This is a judgement from short, noisy transcripts. The shapes:
  - Last word of A is the first word of B, with under 0.2 s between them (3 cases, for example a word such as "jamming" handed over).
  - One word chained across two consecutive seams.
  - The DJ's own name spliced into the vocal on both sides (2 cases).
  - Parallel stutters: one repeated word answered by another repeated word.
- **Hook stutter before leaving.** The last 6 words repeat one word in 41 % of 3Style seams against 23 % earlier in the same window, 15 % against 5 % in quick mix, 13 % against 0 % in long play. Whisper can invent repeats, which the earlier-window baseline only partly controls.
- Wordplay is what 3Style does. There is little sign of it in long play.

**Scratches** (`scratch_events`: a hand-moved record shifts every partial together, so the frame-to-frame shift of a log-frequency spectrum shows it):

| Measure | Routines | Quick mix | Long play | Ours |
|---|---|---|---|---|
| Passages per minute | 1.72 | 0.03 | 0.28 | 0.12 (1 passage) |
| Strokes per second, median (p10-p90) | 5.6 (3.8-10.9) | n/a | 6.4 | n/a |
| Sweep, semitones per second, median | 275 (200-350) | n/a | 238 | n/a |
| Passage length, s, median (p10-p90) | 1.2 (0.4-2.7) | n/a | 0.7 | n/a |
| Fader depth, dB, median (p10-p90) | 12 (7-25) | n/a | 15 | n/a |

The stroke rate matches Hansen et al.'s 5.7 tones per second, measured independently on other DJs. Styles read in routines: baby-like 27, chirp-like 5, transformer or flare-like 3, unclear 30. Direction flips on 58 % of strokes.

## 7. Where our engine differs most, ranked by audible importance

The ranking is my judgement from these numbers; nobody has A/B listened.

1. **Big-gap bridge.** Generated drums through a tempo ramp for 12 s, against drums out, free time and 4.5 bars of real material. This is the join the owner already rejected.
2. **One shape on every join.** 8-bar bed, handover at chorus end, riser. 0 cuts against 14-57 %. Zone spread 0 bars by construction on 7 joins, against 8-12.
3. **We leave the wrong way round.** At exit we keep bass -4 dB and drums -4 dB and pull vocal to -7 and melody to -10. References keep vocal -4 and melody -6 and pull bass -28 and drums -13. The cause is the rule that the outgoing vocal must not meet the incoming one, plus a bass swap that happens late.
4. **Incoming low end too early.** Bass -4.6 dB at entry, against a pooled -17.5.
5. **No kick gap ever.** 0 of 9, against 17-31 %. Nothing creates the small silence that makes a drop land.
6. **Tempo rides.** We ride whole decks and meet at a midpoint, so only 2 of 9 joins read as flat. References are flat at 75 % of steady seams. Riding also moves pitch.
7. **No word logic.** Nothing links the end of one song to the start of the next, and hooks are not repeated on the way out.
8. **Scratches are not from the song.** Rare, tempo-locked emulation from CC0 snares and claps. Real ones use the song's own material. Only worth it in a battle-style set.

Not worth chasing: energy at exit and entry, level through the zone and step size are already in range. Echo cannot be compared yet.

## 8. External evidence

Full notes were kept outside the repo during the study. Source links:

- Kim et al. 2020, https://arxiv.org/abs/2008.10267 : 1,557 mixes, mostly house and trance. Tempo adjusted under 5 % on 86.1 % of tracks. Transition lengths peak every 32 beats, which is the 8 bars our long play shows. It reports no median length, and no gap between consecutive tracks.
- Kim et al. 2022, https://mac.kaist.ac.kr/pubs/KimYangNam-dafx2022.pdf : real mixes keep relatively constant energy through transitions. Agrees with rule 7.
- Hansen et al., https://www.speech.kth.se/~hansen/files/thesis/HansenEtAl09_AAA.pdf : 3 DJs, one sample. 5.7 tones per second, tone duration 93 ms, about 21 semitones per tone, peak speed about 4 times nominal, crossfader leads tone onset by 51 ms.
- Practitioner opinion, single sources: https://www.digitaldjtips.com/2014/04/7-insider-tips-making-exciting-tempo-changes-djing/ (5 % rule); https://blog.pioneerdj.com/?p=959 (artist reports on tempo moves).
- 3Style format, secondary and undated: https://musicinafrica.net/node/79720 (15 min, 3+ genres, originality weighted highest). The official rules page could not be read.
- Not established anywhere I could read: bass-swap prevalence, key relation between consecutive tracks, BPM gaps between consecutive tracks, cut against blend share, anything measured on open-format or battle sets. This study's numbers on those are a first small sample.

## 9. For the critic (`transition_judge.py`, branch `claude/critic-standards-20261105`)

Machine-readable under `critic_rules` in `reference_transitions.json`. All provisional: thresholds come from these 5 sets, and none has been checked against the owner's ear. Advisory means do not lower a score on this alone.

| Rule | Measure | Flag when | Evidence |
|---|---|---|---|
| `zone_variety` | p90 - p10 of zone bars across a set | under 6 | 8, 9.8, 12.4 |
| `one_shape` | Share of joins in one technique family | over 60 % | Max 57 % |
| `exit_low_end` | Outgoing bass stem, last 2 bars, dB re p90 | over -6 | -33.5, -18.3, -27.1; ours -4.0 |
| `entry_low_end` (advisory) | Incoming bass, first 2 bars after the zone | over -3 | -33.6, -13.7, -6.7; ours -4.6 |
| `double_bass_stem` | Bars with both bass lines, zones of 4+ | over 4 | 66 of 99 within; this reads high on us (5) where the critic's level-based measure reads 0.2-0.7 |
| `big_gap_drums` | Gap over 8 %: lowest drums bar, dB re p75 | over -12 | 13 of 14 |
| `big_gap_zone` | Gap over 8 %: zone bars | over 9 | Median 4.5, p90 9 |
| `big_gap_vocal` | Gap over 8 %: vocal within 2 bars on a side | none | 12 of 14 |
| `tempo_drift` | Tempo change before the seam, % | over 4 | p75 3.9, 1.8, 0.8 |
| `energy_step` (advisory) | Absolute LU across the zone | over 4.7 | p90 |
| `zone_level` | Zone minus 4 bars before, LU | outside -5.1 to +2.3 | p10 and p90 |
| `cut_on_beat` | Cut distance from the beat, ms | over 60 | Our renders can hit this exactly |
| `kick_gap_in_set` (advisory) | Share of joins with a 1+ bar kick gap, 8+ joins | under 10 % | 23, 17, 31 % |
| `key_soft` | Camelot distance | never block on key alone | 51 % within 2 |
| `scratch_shape` | `scratch_events` on any scratch used | outside 3.8-10.9 strokes/s, 200-350 st/s, 0.4-2.7 s | Routines |

Do not use: vocal-on-vocal readings from this study's presence measure (false on our truth); filter share as evidence of filters; any loop, brake or bass-swap frequency.

Caution on "no two vocals": this study neither supports nor refutes it. References do sing right up to the seam on both sides, so a rule that forces silence there is stricter than the data.

## 10. Engineering plan

**Add a chooser.** `plan_transitions` today picks only the effect over a fixed blend. Make it pick the technique per join from join facts: tempo gap, entry energy, whether an exit line ends cleanly, whether the incoming song has a usable first line, stems quality. Each candidate returns a plan or a refusal with a reason. Set-level target mix comes from `reference_transitions.json` by style (long play by default, quick mix on request). No family over 60 % of a set. Each candidate is rendered and judged by the critic, and the best one wins.

**Feasible now, in order of value:**

| Candidate | How | Uses | Open point |
|---|---|---|---|
| Big-gap join (replaces the generated bridge as default) | Pull A's drums and bass 2 bars out. Hold A's vocal or melody stem, or let it fall. Echo or reverb tail 1-2.5 beats. B enters on its line, on the one, 4-5 bars in total. No tempo ride, no generated kit | Stems, `echo_out`, `phrasestart` | Bridge stays available only if the owner wants it |
| Quick cut on the one | A ends at a phrase end, B starts at a line start. Kick out for the last bar when A has one. Level matched by `seam_ride`. Beat error under 30 ms by construction | `mix.plan` cut mode, `phrasestart`, `djedit` | Needs the outgoing tail rule below |
| Exit shape on existing blends | Move the bass swap earlier, so A's low end is gone 2+ bars before it leaves. Keep A's vocal and melody up. Bring B's bass in at or after the handover | `BASS_KNOB_MIN_DB`, swap bars, crossover | Conflicts with the outgoing vocal fade (DJAI-004) when a pickup collides |
| Drop swap | 1-3 bar kick gap on A, B's hook lands within 3 dB of its peak | Stems, sections | Needs a reliable hook location |
| Echo out that rings on | Let the tail run 1-2.5 beats over B | `echo_out` with `tail` above 0 | **Reverses DJAI-058** (effects end on the one). Owner's call |
| Filter fade | 1-2 bars, 16-26 dB of balance move, lowpass or highpass, ending at the exit | `fx.sweep_for` | None |
| Loop and exit | Loop 1 bar or a shrinking roll on a vocal line, cut on the one | `djedit`, stems | Rare here. Low priority |
| Acapella over instrumental | A's vocal stem over B's drums, bass and melody for 2-8 bars. Refuse on key clash | Stems, `music.clash` | Stem leakage is audible. Our local stems are not clean yet (see stemlab report) |

**Stop riding whole decks by default.** Flat at the seam when the gap is 3 % or less. A short move only where needed, or none with a big-gap join.

**Needs more work:**

- **Wordplay.**
  1. Whisper words per song are already there. Add a line index with the last and first content words, and the bar each falls on.
  2. Score each candidate pair: same last and first word, chained word, rhyme, parallel repeated word.
  3. Require the hand-off gap to be 0.25 s or less, on a beat, with a tempo pair the join can carry.
  4. Phrase meaning needs a local embedding model, or only exact and rhyme links at first. Arabic needs separate checks. Whisper misreads sung words, so use `lyrics_ref` where available.
  5. Set order must consider it, so it belongs in `setplan`, not only the join. Offer it as a hint, not a guarantee.
- **Scratches from the song itself.**
  1. Source: one word or a short hit from the vocal stem (B's first word is the classic). Clean stems matter here.
  2. Render through a platter speed curve driving resampling with better than linear interpolation. `sounds.scratch` already has the shape.
  3. Use the measured targets: 3.8-10.9 strokes per second, 200-350 semitones per second, 0.4-2.7 s passage, fader depth 7-25 dB, fader leading the stroke by about 50 ms.
  4. Gate on `scratch_events` reading it as a scratch. Only for battle-style sets until the owner approves one by ear.
  5. Tone play and juggling: not studied here, because no detector worked. Do not build from this study.

**Before any of this ships:** owner A/B of 35 -> 33 (current bridge, against the big-gap candidate) and of one long-play join with the new exit shape. Those two answer whether the top findings hold by ear.

## 11. Limits

- 181 seams from 5 sets chosen by what was available. Three of the sets are competition performances, not club nights. Single-set groups can reflect one DJ's habits.
- Zone bars and stem presence carry about ±2 bars of error. The bar grid is tracker output through hard material, including scratches.
- Stem levels use each stem's p90 in a ±16 bar view that contains both songs, so they measure how far down a stem sits, not an EQ setting. EQ knob positions are not recoverable from a stereo recording.
- HTDemucs was used for this study only. It is not cleared for the product.
- The per-seam driver scripts were not committed. The sets are no longer in the working folder, so they could not be rerun anyway. The detectors and the 21 synthetic tests are in the repo. Tests establish the signal logic only.
- The study audio left the working folder only by moving 3.28 GB to the Windows Recycle Bin. It has not been permanently deleted and stays on this machine until the Bin is emptied.
