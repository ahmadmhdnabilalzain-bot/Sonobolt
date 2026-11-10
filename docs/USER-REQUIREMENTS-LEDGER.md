# DJAI user requirements and decision ledger

Persistent instructions from the full conversation, including supersessions. Update this record before work affected by a new instruction. Source, tests, exported audio and listening acceptance are different evidence.

## Status rules

**Required** means not yet verified. **Source** means implemented code, not successful real-song behavior. **Scoped verified** needs exact head/run/independent evidence. **Listening accepted** applies only to the delivered version. Keep older decisions with their replacements; never infer100% universal coverage from a finite batch.

## Product and musical understanding

| ID | Requirement / decision | Status / evidence |
| --- | --- | --- |
| DJAI-001 | Upload ordinary songs + total duration; autonomously return a downloadable DJ mix. Support optional natural-language instructions. | Required; complete customer workflow not yet verified. |
| DJAI-002 | Live-DJ-style overlapping decks, beat/phrase alignment, complementary EQ, gradual bass exchange and suitable effects. Fade-out/start-next automix is insufficient. | Required; user rejected earlier automix. No expert-DJ parity established. |
| DJAI-003 | For after-second-chorus mixing, finish the chorus. Incoming intro begins in its final4–8bars; complete transition within4–8bars, never longer. | User explicitly selected final4–8bars. Chorus accuracy/connected mix not yet verified. |
| DJAI-004 | Never overlap vocals from both songs. Incoming instrumental plays under outgoing vocal; restrain competing melodies/highs. | Required; clean separation is not universal proof of vocal absence. |
| DJAI-005 | Nearby tempos only:90/92→91 or90/94→92 during overlap, then gradually return incoming song to native BPM. No distant-tempo forced blends. | Required; examples are intent, not a universal numerical allowance. |
| DJAI-006 | Analyze beats/downbeats/meter, changing tempo, key/harmony, sections/choruses, energy, lyrics, vocals/acapella/instrumentals and instruments. | Partial source capabilities; complete reliable understanding not established. |
| DJAI-007 | Broad languages, including Arabic; modern Arabic structure matters, with classical/GCC/improvisational exceptions. | Required; vocabulary availability does not establish dialect/style accuracy. |
| DJAI-008 | Judge autonomously using detailed production/editing/mixing/mastering knowledge; do not rely on routine user correction. | Engineering gates exist; professional perceptual judgment not verified. |
| DJAI-009 | Research stronger suitable GitHub tools/techniques. Shared links are hints, not mandatory installation. Check licensing and connected results. | Standing instruction; LMMS/Zrythm/openDAW/waveform-playlist were suggestions. |
| DJAI-010 | Selector/Analyst/Critic feedback may reject harmonic, phrase/vocal and energy clashes. | Required direction; a Camelot/rule pass alone cannot guarantee a perfect transition. |

## Intro and vocal entry

| ID | Requirement / decision | Status / evidence |
| --- | --- | --- |
| DJAI-011 | Intro is exactly8 musical bars maximum, using actual meter/tempo; not a fixed number of seconds or always32beats. | Development source exists; unsupported grids must not be fabricated. |
| DJAI-012 | Prefer stable actual8bars; otherwise duplicate suitable4bars twice. Both halves consistent; choose quiet, restrained melody. | Donor/renderer source exists; universal donor quality not verified. |
| DJAI-013 | Approved bed uses genuine same-track drums + restrained other material; remove vocals and lower competing melody/mids/highs. | Required; MVSEP quality/direction listening accepted, every render still needs checks. |
| DJAI-014 | Preserve exact same-track kick sound and rhythmic placement. No random replacement or imposed four-on-the-floor. Same-track drums may supply rolls/FX. | User rejected random tone/timing; not yet generally verified. |
| DJAI-015 | Continuous bar8→9 handoff: no gap, late separate sweep or extra beat/bar. Protect real pickups/opening sweeps/non-counted preambles. | Native/reference source checks exist; phase/listening quality remain separate. |
| DJAI-016 | Enter first main vocal bar after intro, preserving its pickup; avoid extra instrumental bars. Distinguish sustained singing from tags/effects/spoken preambles. No hard50s cue. | Existing guard can refuse; general first-main-vocal identification not verified. |
| DJAI-017 | Vocal-stem level, four sustained bars around−15dB, waveform/spectrogram and ASR are evidence hints to combine with structure. | User hypotheses, not universal calibrated thresholds or proof of a verse/chorus. |
| DJAI-018 | Crossmatch reference words against ASR from the actual uploaded edition. Retain repeated/ambiguous matches and unmatched preambles; never transfer other-edition timestamps. | Required; Whisper source exists. Case17 lyric diagnostic pending; not renderer cue authority. |
| DJAI-019 | Current engineering design keeps genuine voice/ASR gates and unknown states, without a lyric prompt or fake voice evidence; record full-song/native/original/stem identities. | `lyrics.py`/`lyrics_worker.py` source. Not a user ban on future explicit forced alignment; crossmatching is requested. Actual case17 not yet verified here. |
| DJAI-020 | Preserve post-intro body by default. Extra kicks/bass/energy remake is case-by-case; do not ruin identity or fill every quiet passage automatically. | Latest instruction supersedes earlier “kicks always.” Explicit requested cuts are separate. |
| DJAI-021 | Useful coloured waveform, beat/bar grid and vocal/section layers for visual review. | Required; coarse one-band overview (~1800points/45s) is not Rekordbox/Serato/DAW parity. |

## Outro, effects and gain

| ID | Requirement / decision | Status / evidence |
| --- | --- | --- |
| DJAI-022 | Default outro follows chorus3: sweep in second half of its final bar; next observed downbeat starts exact8-bar instrumental outro using the approved intro bed. | New required mode, replacing earlier default near-song-end/fade placement. Chorus3 end not verified. |
| DJAI-023 | Ending sweep stays inside outro bar8, second half consistent with clarification. No extra bar, gap or FX extension beyond8bars. | Required; integration not yet verified. |
| DJAI-024 | After-chorus3 authorizes cutting later body. Preserve original SHA/EOF separately and prove retained body/vocals unchanged through explicit cut E. | New contract required. Keep song_end full-EOF mode distinct; never silently crop and reuse its old proof. |
| DJAI-025 | Smooth melody fades and suitable sweep/snare/clap/drum roll, fitted to actual bar/BPM timing. Avoid melodic attacks/level jumps; FX cannot mask a failing dry handoff. | Construction gates exist; their pass is not perceptual acceptance. |
| DJAI-026 | One uniform gain targets−3dB true peak, raising quiet/reducing hot tracks. No overshoot including FX/encoded exports; no requested compression/limiting or dynamics change. | Replaces attenuation-only ceiling. Development saved WAV/MP3 checks exist; equal peaks do not imply equal loudness. |

## Stems, cost, evaluation and future scope

| ID | Requirement / decision | Status / evidence |
| --- | --- | --- |
| DJAI-027 | Clean vocals, melody and rhythm. Initial five-group request later relaxed: bass/drums/snare may combine; three useful groups acceptable. | Supersession recorded; MVSEP listening accepted. Saved inputs have six genuine stems + source. |
| DJAI-028 | Preserve snare/clap/hi-hat detail. Earlier30–500Hz suggestion is not a blanket filter for every drum; clean suitable layers according to production practice. | Clarified requirement; no universal hard cutoff. |
| DJAI-029 | Separation≤US$0.10 per full3–6minute song; estimate4minute average, never a30s sample. | Hard provider budget; verify current route/credits/price. AudioShake rejected as expensive; Music.ai declined. |
| DJAI-030 | Solve sequentially: clean stems, vocal cue, intro/outro, then mixing. Keep solved vocal integration; deliver music, not endless reviewer scaffolding. | Standing priority; each next task needs affected IDs and concrete acceptance evidence. |
| DJAI-031 | Test10 per genre using freely available lawful sources; supplied30-song My Playlist #24 is current cohort. Retain every refusal/not-attempted and exact denominator/head. | Required; historical candidates are not one fresh30/30 result. No finite batch proves universal support. |
| DJAI-032 | Demonstrate≥3 real songs consecutively, after-second-chorus switches with approved intros and smooth overlap. | Required product checkpoint; not verified end-to-end. |
| DJAI-033 | Future clean versions silence explicit words in vocal stem, preserving accompaniment. Initial scope excludes Arabic. | Future work; reliable recognition/alignment/clean-edition verification incomplete. |
| DJAI-034 | User accepted later Mamma Mia, corrected El Haraka de and One In A Million deliveries; other revisions were rejected/corrected. | Historical version-specific listening acceptance only; not all variants/genres/current engine. |

## Execution, storage and authority

| ID | Requirement / decision | Status / evidence |
| --- | --- | --- |
| DJAI-035 | GitHub always source of truth. Actual processing/builds on Ubicloud; GitHub-hosted Windows checks are explicit exception. Avoid OneDrive work storage. | Standing instruction; local source/metadata preparation is not published capability or cloud execution. |
| DJAI-036 | Merge only exact-head fully green CI/integration, independently verified. No inherited/manufactured green context or automatic merge. | Exact4cf selected38823258381/qualifier38824856624 independently verified; does not qualify later heads or authorize merge. |
| DJAI-037 | No recordings/stems/credentials in Git. Temporary private transfers do not authorize committing audio; respect destination-specific permissions. | Standing instruction; current lyric diagnostic needs no API key. |
| DJAI-038 | After verified transfer/preservation, delete useless local copies via safe allowlist; preserve laptop originals/unrelated work and the only verified copy. | Required cleanup when evidence closes; no indiscriminate deletion. |
| DJAI-039 | Continue authorized work; no routine approval/partial-stop questions. Coordinate parallel agents. Claim background work only with real jobs; stop for real blockers/user stop. | Standing preference; continuous-execution applies; maintain recovery state across compaction. |
| DJAI-040 | Later approval removes routine Ubicloud spending ceilings/questions. Separation still≤US$0.10/song. Earlier one-hour/US$1 pilots are historical. | Supersession; no authorization for unrelated services, purchases or disclosure. |
| DJAI-041 | Persist instructions/notes, be candid and correct mistakes. Distinguish source, scoped verification, listening acceptance and readiness. | Ledger created; keep maintained. No invented dates/progress/universal claims. |
| DJAI-042 | User requested a five-day delivery target and clear capability/progress/remaining-work accounting. | Historical urgency, not an evidence-backed completion promise. Report concrete blockers/outcomes. |
| DJAI-043 | Automatic lyric-specialist role: identify metadata, research online lyrics/section references, map against actual-edition ASR and save the analysis record for reuse. | Required; current-chat research allowed. OpenRouter model is optional later, not an installed capability or required new account. |
| DJAI-044 | Waveform target exceeds Rekordbox: zoom/frequency detail, aligned stems, spectrogram, native grid, phrases, lyric mapping and visible uncertainty. | Required; current one-band25ms overview is insufficient. Do not equate a plot with this editing/analysis capability. |
| DJAI-045 | Consider SuperSimpleDrum as an external rhythm/section reference; verify recording edition and clock before use. | Research hint, not trusted truth or permission to transfer timestamps blindly. No current integration verified. |

## Mandatory analysis at attachment

| ID | Requirement / decision | Status / evidence |
| --- | --- | --- |
| DJAI-046 | Automatically analyze every attached track before editing: source/edition, BPM, beat/downbeat/bar grid and meter, key estimate, stems, voice/lyrics and structure in one connected track record. Reuse existing analyses; missing or uncertain data must stay explicit and cannot be called complete. | Required. At e8a5265 public engine/automatic analysis and playlist rendering remain disconnected: playlist launch consumes rhythm/stems, not the complete fused map. Existing triad candidates are not reliable key detection. The connected entry pilot now calls the existing original-file analyzer and joins separate stem ASR/provenance; actual run38832708685 passed111controls and measured393beats/133downbeats on the original native clock; two shifted rescans returned45/80estimated words. ReferenceHTTP429 prevented lexical replay. Actual83.333-versus166.667 pulse/bar-unit disagreement remains unresolved; the editor still does not consume the full map. Key estimation and wider launch/editor integration remain required. |

## Labelled lyric references are the primary section source

| ID | Requirement / decision | Status / evidence |
| --- | --- | --- |
| DJAI-047 | Use credible labelled lyric references, including Genius when accessible, then crossmatch the words against the actual uploaded edition's ASR timestamps. Preserve Intro/Verse/Pre-Chorus/Chorus/Bridge labels and repeated occurrences. Grid and level evidence support alignment or expose conflicts; they do not replace lyric labels with new dB heuristics. | Primary current correction. Reproduced existing actual output:34lexical anchors but no section labels. Actual run38837685549 passed4controls and mapped Verse1/Chorus2/Chorus3, but refused Chorus1: sung121.48s and spoken145.34s opening matches tied. Partial3-5token reference phrases now support later-line order only; they cannot invent an unmatched section opening. Actual repair verification is pending. Shazam provides the labelled7Days reference; no other-edition timestamps are transferred. No renderer activation or musical acceptance from label matching alone. |
| DJAI-048 | At19:00Dubai/15:00UTC on16October2026, stop engine feature work, prepare the complete Claude handover, preserve source/history/evidence in the private GitHub repository as the source of truth, remove only proven redundant local project files after fresh durable remote verification, preserve originals/credentials/unpublished work/required unbacked models, then STOP. | Operational handover instruction. Engine frozen at6d6b218; final handover records exact archive, cloud, cleanup and independent evidence. Handover does not grant merge clearance, universal track coverage or professional musical acceptance. |

### Current labelled entry integration evidence

DJAI-016/018/043/047: actual38838212826 maps required first verse/three choruses
with estimated word starts. Disjoint-support correction and explicit source-bound
Verse1-containing-DBN-bar renderer are now staged for guarded cloud validation.
No old RMS guard pass is asserted. Full-EOF outro remains separate from required
after-third-chorus mode (DJAI-022/024). The30-song baseline is unchanged until
fresh integrated outputs and their refusals are verified.

### Third-chorus cut construction

DJAI-022/023/024: an explicit estimated Chorus3 cut route is staged separately
from the full-EOF outro. Original file/ranges stay recorded; the exact intro
bed supplies eight outro bars and both sweeps stay inside their half bars.
Final-line phrase evidence proposes the saved DBN cut; actual vocal-boundary
measurements and construction checks remain distinct from section-end truth.
Fresh integrated cloud verification and broader30-track coverage are pending.

### Labelled-reference matching across actual uploaded recordings

DJAI-047 is now exercised on the actual extended7Days recording. The next
six-case integration generalizes identity-bound full-song ASR and published
label matching without a track17/English-only assumption. Reference labels
and times from the uploaded edition remain distinct. Published labels can
be missing or inconsistent; the adapter does not manufacture a third chorus
or call unresolved candidates ready for rendering.

## Claude continuation decisions (3 November 2026)

| ID | Requirement / decision | Status / evidence |
| --- | --- | --- |
| DJAI-049 | **Lean rebuild.** Consolidate working code on one branch, close stale draft PRs, and use ordinary tests plus CI per PR. Supersedes the frozen-receipt / independent-qualification / exact-head-qualifier process in DJAI-036 and the matching AGENTS.md rules for new work. Still: private repo, no audio/stems/credentials/weights in Git (DJAI-037), no merge with failing tests. | Recorded; user selected "Lean rebuild". |
| DJAI-050 | **First target: a three-real-song mix** (DJAI-003/004/005/011/026/032): switches in the final 4–8 bars of chorus 2, 8-bar source-stem intros, one lead vocal at a time, bass exchange, nearby tempos meeting at a midpoint. | Source implemented in `src/djai/lean/` (docs/LEAN-PIPELINE.md). First real mix rendered 3 Nov 2026: Say It Right → 3 Daqat → Sapés, 0.0 s measured vocal overlap, handover downbeats within 6 ms, −3.1 dBTP. **Listening acceptance pending.** |
| DJAI-051 | **Compute: this cloud workspace only.** The Ubicloud account is suspended. Supersedes DJAI-035's Ubicloud-only rule while suspended; GitHub-hosted runners stay acceptable for source CI. | Recorded; user answer "Here only. Ubicloud account is suspended". |

| DJAI-052 | User listened to the first 3-song mix (3 Nov 2026, 20:10): "there is no mixing at all". During the 8 bars where song A's 2nd chorus plays with song B's 8-bar intro, the **bass must move gradually from A to B through the intro bars; by bar 7 all bass comes from B; when the 8-bar intro ends, A must be completely faded out.** B's intro must be clearly audible in the overlap. Refines DJAI-002/003. | Recorded; implementation follows in `src/djai/lean/mix.py`. Previous render (intro −9→−3 dB under the chorus, bass swap bars 3–6, intro bed faded across its last bar, A cut at the downbeat) is rejected. |

| DJAI-053 | Tempo workflow (3 Nov 2026, 20:14). Find the midpoint BPM of the two songs; allowed only when they are at most **10 BPM apart**. Example 130→140: song A slowly speeds up and is **exactly 135 BPM when it reaches its 2nd chorus**; song B already plays at 135 instead of 140; once the transition is fully done, B is brought back **slowly** to 140. Beats stay aligned throughout. Refines DJAI-005 (replaces its "nearby" examples and the earlier 6 % limit / 8-bar ramps). | Recorded; implemented in `mix.plan` (16-bar ramps, hold at midpoint from chorus 2 start through the overlap). |

| DJAI-054 | User (3 Nov 2026, 20:56/21:02): choruses are 8 or 16 bars; for a 16-bar chorus 2 the incoming intro plays under its **second half**, and when those 8 bars are done the outgoing song is gone. After every 8-bar intro the song starts **directly with its vocals** (verse 1, or chorus 1 if it starts with the chorus). Heard a 0.5–2-bar delay/misalignment after the transition. The generated intro is always instrumental, so aligned playback against the outgoing vocal never puts two vocals together. | Recorded. Fixes: exit exactly at chorus end (sustain-extension removed); outgoing plays at full through its last line and fades only within bar 8; second-half vocal onsets treated as pickups (cue moves to next bar, pickup sung over intro bar 8); grids snapped to drum transients. |

| DJAI-055 | Overlap technique (3 Nov 2026, 21:33), "the most important technique to master": instrumental intro of song B played aligned with vocal song A. **Bars 1–4:** A unchanged (bass full); B's fader fully up so its instrumental is clearly heard, with its bass knob at minimum (≈ −12 to −15 dB). **Then** the bass knobs cross gradually like a DJ mixer: B's bass rises toward centre while A's falls; by bar 7 all bass is B's; after bar 8 A is gone. User heard "I don't actually hear the second song" and "the cue point is not happening correct" in v5 → verify the intro files themselves. Supersedes the bars 1–6 bass ramp and the −4.4 dB intro ride of DJAI-052. | Recorded; implementation follows. |
| DJAI-056 | Later techniques, only after DJAI-055 is mastered: (a) scratch-style transitions — study the technique, its waveform effect and copyright-free effect samples; (b) **energy flow** — besides BPM and key, estimate each song's energy and order/blend so the set builds up gradually instead of dropping from a hyped song to a flat one. | Future; not started. |

| DJAI-057 | (3 Nov 2026, 21:56) The outgoing song's **last bar fades out with an echo**, together with a **small riser effect throughout that last bar**, to smooth the incoming song's entry. And **at any point all songs must be at the same loudness level** ("peaks the same") so no song dominates. | Recorded. Implemented as: beat-synced 1/8-note feedback echo engaged on the outgoing song for overlap bar 8 (tail ≤ 1 beat past the downbeat, high-passed), plus a synthesized noise riser (rising band-pass sweep) across bar 8 cut on the downbeat; per-song channel trims matched on the integrated loudness of the portion actually played (equal *loudness* is what the ear compares; equal sample peaks can still leave one song louder). The mix report measures each song's loudness in the output. |

| DJAI-058 | (3 Nov 2026, 22:09) Risers, sweeps, echoes and any transition effect **end exactly at the bar boundary** of the transition (or major event: intro end, chorus start, outro). They occupy the last half bar or one bar before it and never extend past it; bar counting (the "one" of the next section) must stay clean. | Recorded; echo-out tail removed (repeats decay inside the last bar), riser already ends on the downbeat; intro roll/lift and chorus-3 sweep already end at their cue. |

| DJAI-059 | (3 Nov 2026, 22:00–22:55) Target: working app by **Saturday 7 Nov 2026**. Delivery form: **web page** (upload songs, duration, optional request → mix). The engine analyses all songs, verifies every intro/outro, then queues them in the most suitable order: default energy build-up (last song highest), accommodating client requests (e.g. start high / end lowest); BPM matters most, then energy and key (prefer next song slightly higher/similar energy with a compatible key). A short sweep/riser of half a bar or one bar precedes every major event (intro end, outro, transition); a varied bank of copyright-free sweeps at optimal (low) levels. Do not assume Codex's work is correct; use parallel agents. | Recorded. FX bank (40 synthesized presets), set planner (key/energy/BPM, shapes, start/end, minutes) and `set` command implemented; web app in progress. |

| DJAI-060 | (4 Nov 2026, 00:14) **No hosting until the app is perfect**; more features to come. Supersedes the DJAI-059 hosting step; development and previews stay in the Claude workspace. | Recorded. |

| DJAI-061 | (4 Nov 2026, 00:39) **Genre remixes**: the client attaches a song (e.g. Michael Jackson – Beat It) and requests a remix in another genre (e.g. house); the app produces a full reproduction in that genre. Research the complete method and workflow first. | Recorded; research in progress (docs to follow). |

| DJAI-062 | (4 Nov 2026, 01:22) **Analysis must beat Rekordbox/Serato**: beat grid, downbeats, waveform shape/detail and related analysis to the maximum; do not assume Codex's work is the ceiling. | Recorded; audit + upgrade plan in progress. |
| DJAI-063 | **Production engine as strong as a professional DAW back end** (FL Studio / Ableton class: sample playback, sequencing, mixing, effects), no user-facing DAW UI. Use **free, copyright-free sound packs** (e.g. Afro House claps, percussion, drum rolls, FX). Minimise paid third-party APIs for cost efficiency. | Recorded; sound-library research in progress. |
| DJAI-064 | **Business model**: US$50 per hour of mix; the engine estimates how many songs a requested length (e.g. 3–4 h) needs. Two presets: **(1) DJ trim mix** (switch after chorus 2, current rule) and **(2) full-songs mix** (whole songs joined via the generated intros/outros; for stores such as Zara). Clients upload their own files (client responsible for rights). Mix download link valid **48 hours**, then the audio is deleted; the **invoice is kept**. For the DJ preset ask **"clean mix?"** — clean = +US$10 per hour. | Recorded; implementation planned. |
| DJAI-065 | Later, gradually: advanced DJ techniques (wordplay, scratches, etc.) beyond the basic blend; staged, not all by Saturday. | Recorded (extends DJAI-056). |

| DJAI-066 | (4 Nov 2026) For quietly-mastered songs that cannot reach the set loudness without their peaks forcing the whole mix down, apply a **gentle per-song peak limiter** (only the dB that stick out). User chose this over "keep them quieter" / "whole mix quieter". Partly supersedes DJAI-026's no-limiting rule for individual songs; the master stays one uniform gain with no limiting. | Implemented in `limiter.py` + `cli.render_songs`. |

| DJAI-067 | (4 Nov 2026) Billing decisions: bill the **actual delivered length** (pro-rata, never above the quote); **no VAT line** on invoices for now; **hide "clean mix"** (and its +US$10/h) until clean processing exists. | Recorded; web app update in progress. |
| DJAI-068 | (4 Nov 2026) **Levels by peak**: gain every song so its peak sits at **−3 dB** (a song peaking at −6 gets +3 dB); no song may peak above −3. The final mix gets a **hard limit at −3 dB**; never two basses together (gradual knob swap, DJAI-055). Supersedes DJAI-057's LUFS matching and DJAI-066's per-song limiter and the "no master limiting" part of DJAI-026/066. | `levels.py`: 4x true-peak, per-song peak trims, master brickwall. Measured (ears critic): pure peak matching left 3.2 LU steps between songs, so songs are also brought within 1 LU of the set median without any peak exceeding −3 (louder songs turned down, quieter ones lifted ≤6 dB through the DJAI-066 limiter); overlaps get a constant-energy fader ride (`mix.overlap_ride`) so the brickwall only shaves kick peaks. Pending the user's confirmation. |
| DJAI-069 | (4 Nov 2026) **DJ-edit song format** for DJ mixes, like record-pool edits: [8-bar instrumental intro from the song's stems, smooth sweep before it ends] → **one chorus** → **verse 1** → the chorus after it, where we mix out (last 8 bars). Songs that already open with the chorus play on from it. Every cut exactly on the one; joins get a sweep and/or a short clap/drum roll in the last half beat (flavour, low level, ends on the downbeat). Fixes: re-entry was starting on the 2nd/3rd phrase; the chorus-2 cue was late. | In progress (`djedit.py`, `fills.py`). |
| DJAI-070 | (4 Nov 2026) **Section cues from reference lyrics**: use online lyrics with structure/timing, compare to the Whisper transcript of the client's file (versions can differ/extended) to locate verse 1 and every chorus exactly. | In progress (`lyrics_ref.py` via LRCLIB, `structure.py`). |
| DJAI-071 | (4 Nov 2026) **Energy must be understood properly**: a calm song (Zina) after a very energetic one (They Don't Care About Us) kills the vibe. Improve the energy analysis; when unsure the engine may look the song up on reputable sites. | In progress (`energy.py`, planner energy-jump rule). |
| DJAI-072 | (4 Nov 2026) **Build-up definition** (from the DJ's notes on the 28-song set): the energy trend rises through the set; plateaus and short dips are fine, long declines are not; BPM gap between neighbours ≤10 stays hard, BPM may step down to keep the energy rising. Client shapes: start high, end low/peak end, fixed first/last song. | `setplan.plan_order` global shape terms + `set_metrics`; 28 songs: Spearman(energy, position) 0.79 (ceiling under the 10-BPM rule). |
| DJAI-073 | (4 Nov 2026, engine decision under DJAI-053) **Half/double-time blends** like DJs do (e.g. 72 ↔ 138–144 BPM): the slow song's bars split at beat 3 into the fast frame; the ≤10 BPM rule applies in the fast frame; direct joins preferred; both songs must share the meter. **Entry/exit tempos**: a pair blends the outgoing song's exit tempo against the incoming song's entry tempo, and songs that change tempo keep their own change outside the overlaps. | `mix.join_relation`, `tempo_frames`, `entry_exit_bpm`; planner `pair_feasible`. |
| DJAI-074 | (4 Nov 2026, engine decisions under DJAI-064 preset 2) **Full-songs preset**: the first song plays from its own start, the last to its own end; inner joins use a song's own intro/outro when vocal-free (≥8 bars), otherwise generated ones; gentle ending fader ride (gain only, ≤+4 dB, never above the song's peak); the revise loop runs on it. Every client job is critiqued and a rejected mix is held for review (DJAI-060 automation). | `web/fullsongs.py`, `web/jobs.py`. |
| DJAI-075 | (4 Nov 2026) **DJ-mix style: no song plays more than 2 minutes** (from first heard to gone). For slow build-ups (e.g. Zina) the engine focuses on the high-energy parts. | Implemented (`djedit.plan_edit(max_play_s=120)`: full → verse_trim → skip_verse → mix_chorus_only, energy-first); Zina 150 → 120 s. |
| DJAI-076 | (4 Nov 2026) **Half/double-time transitions**: 8 bars become 16 or 4 when halved/doubled, so the transition must end exactly with the last bar of the outgoing chorus; bar counts in each song's own bars. | Implemented: handover = outgoing mix-chorus end (0.000 ms on 30→03, 03→30); overlap counted in each song's own bars; `handovers` report section. |
| DJAI-077 | (4 Nov 2026) **Define the chorus exactly** (still wrong on some songs). | Implemented and measured: chorus start exact 73% → 91% (16 songs with published labels); chorus end = next section's downbeat; ASR-only path for unseen songs (CC corpus: start+end right 8 → 19 of 28). Remaining failures listed in CLAUDE_HANDOVER_20261104.md. |
| DJAI-078 | (4 Nov 2026) **New test corpus**: 10 more tracks beyond the 30 for a fresh test after the fixes. The workspace cannot download songs (network allowlist; commercial songs would need licences) — the user is asked to attach them. | Waiting for the files. |
| DJAI-079 | (4 Nov 2026, new session) **Finish and prove the current work**: finish the no-drop branch; re-render the 10-song test set (**all 10 must play**) and the 28-song set; run the ears critic on both and **fix the engine until there are no blocking findings**. The engine judges its own output; the user does not listen first. | In progress. |
| DJAI-080 | (4 Nov 2026) **Working rules**: several agents in parallel, each owning its own files; everything on GitHub through PRs with auto-merge (`scripts/ship.sh`); every new test file added to the pytest line in `lean-tests.yml`; never commit audio, stems, lyrics or credentials; record every new instruction here; short updates (user is often on a phone); **send the rendered mixes as MP3s with the critic's review**. | Recorded. |
| DJAI-081 | (4 Nov 2026) **Test data**: 30 songs from the private draft release; MVSEP stems via the `MVSEP_API_KEY` secret; the 10 test songs come from JamendoLyrics on Hugging Face (resolves the waiting state in DJAI-078). | Secret is readable only in GitHub Actions, so `lean-mvsep-stems.yml` makes the stems there and keeps them in a private draft release (not git). The 10 CC songs use local HTDemucs. |
| DJAI-082 | (4 Nov 2026) **Install and add all required or helpful skills, plugins and tools.** | Python/FFmpeg tools installed; plugins needing the user's approval are offered as cards. |
| DJAI-083 | (4 Nov 2026, 03:58–03:59 Dubai) **The engine needs the ears of a producer**: the app will be fully automated, so the engine must judge, analyse and reason about its own output like a top senior producer / audio engineer, and the user will not be the listener for every render. "Ears of a producer and advanced engine" means much more than a short list of checks: see `docs/PRODUCER-BRAIN.md` for the capability map (ears, analysis, production, arrangement/DJ craft, engineering rules). | Ears critic + revise loop + web hold-for-review built; calibrated on the DJ's notes; not yet validated by ear. |
| DJAI-084 | (4 Nov 2026, 03:34) **Foundation first**: upgrade the engine to Rekordbox/Serato-class analysis and DAW-class production with senior-engineer knowledge (DJAI-062/063) in parallel with the feature work, so that every later task (DJ edits, remixes) is easy. Positioning goal: the user will launch it as "the smartest DJ system in the world"; no online service he tried does the job the way he expects. | Recorded; analysis v2, DAW core, producer brain map built; the live mixer is not yet on the DAW core. |
| DJAI-085 | (4 Nov 2026, 03:56) **Fills and effects must be audible**: the user could not hear any difference between the first fill demos (−17 dB under the music). Fills/sweeps stay a flavour under the music overall, but must clearly poke through in their band, including on a phone speaker. | `fills.audibility` / `place_fill` auto-raise; ears `fx_inaudible` check (calibrated as blocking). |
| DJAI-086 | (4 Nov 2026) **Open decision for the user**: DJAI-068's implementation adds loudness matching within 1 LU on top of the −3 dBTP peak rule (louder songs turned down, quieter songs lifted ≤6 dB via the per-song limiter), because pure peak matching left 3+ LU jumps between songs. The user has not confirmed this yet. | Waiting for the user's answer. |
| DJAI-087 | (4 Nov 2026) **Always use multiple agents when possible to speed up the work** (strengthens DJAI-080). | Standing rule. |
| DJAI-088 | (Recovered 4 Nov 2026 from the user's October Codex thread; never recorded before.) **Confirmed verbatim in that log:** "a verse will never be repeated": only the chorus or the pre-chorus directly before it repeats (16 Oct); "Any track on the planet" must work (13 Oct); the set moves tempo gradually, e.g. first song 70 BPM, last song 130 BPM (8 Oct). **Reported by the spec audit, wording not independently re-checked:** DJs "get ready files", i.e. per-song delivery (15 Oct); stores need clean versions (15 Oct); a vocal of about 3 s counts as an effect (14 Oct). | Not built as stated; `structure.py` does not apply the verse rule explicitly (to check). Needs the user's confirmation that these still stand. |
| DJAI-089 | (4 Nov 2026) **First listening note on the new engine** (10-song baseline draft): "good, not perfect", and the user is happy with what was achieved so far. | Listening note on that one render only, not full acceptance. |
| DJAI-090 | (4 Nov 2026) **Vary the transition effects**: not always the same sweep, which gets boring. Use different sweeps and sometimes a drum roll, clap roll or snare roll, signalling that the transition is coming. Keep the echo-out; the last bar is always the chorus. Choosing them is part of the senior-producer/DJ knowledge the engine must have. | In progress. Critic to flag repetition. |
| DJAI-091 | (4 Nov 2026) **Generated transitions when no good neighbour exists**: when a client's songs (e.g. 100 with big gaps) have no possible consecutive pair under the agreed flow (energy, BPM, key), use a transition: instrumental, catchy, not always the same, produced by the engine to suit what is happening at that join; it may carry encouraging MC-style vocals ("put your hands up"). Refines the tempo cut in DJAI-064/079. | In progress. |
| DJAI-092 | (4 Nov 2026) **DJ scratches as a transition effect** when switching songs. Moves part of DJAI-056/065 up. | In progress, with DJAI-090. |
| DJAI-093 | (4 Nov 2026) **Brand first, in this order**: choose a name, logo and full brand identity using the available skills and plugins, tell the user what is missing, and agree them with the user. Only then design the web app. | Naming, identity and legal agents started. Web design waits for agreement. |
| DJAI-094 | (4 Nov 2026) **Web app design**: extremely futuristic and professional, more advanced than the Pioneer DJ and rekordbox sites, with smooth advanced motion graphics that do not hurt page load time. | Later; after DJAI-093 is agreed. |
| DJAI-095 | (4 Nov 2026) **Distribution**: web app, then mobile apps on the Apple App Store, Google Play and all other stores, once the web app is 100% good and the user is happy with all features; then social media pages. | Recorded for later. |
| DJAI-096 | (4 Nov 2026) **Legal protection**: confirm whether user uploads protect the user from copyright claims; terms and conditions extremely protective; the user is in the UAE and the app will be international, so age checks and terms depend on the country and need to be handled smartly. | Answered in short: uploads alone do not protect him. Research brief in progress; a real lawyer is needed before launch. |
| DJAI-097 | (4 Nov 2026) **Sign-up** by Apple ID, Google and the other standard methods. **Payments** later via Stripe, Apple Pay, Google Pay, whichever is valid. | Later. App Store rules on in-app payments may limit Stripe in the iOS app; legal brief to confirm. |
| DJAI-098 | (4 Nov 2026) **Launch target**: web app live within about a week, "by maybe next Sunday" at the latest, otherwise the week after. Hosting on Vercel or whatever is recommended; the user buys the domain. Refines DJAI-059; DJAI-060 still applies: no hosting until the user says the app is ready. | User confirmed **Sunday 8 Nov 2026**; if not reached, the week after (15 Nov). Note: the render engine cannot run on Vercel alone; it needs a separate worker. |
| DJAI-099 | (4 Nov 2026) **Compute**: this session runs on the user's own Windows PC, not in a cloud workspace; the user had thought otherwise and plans to give laptop access for hosting work later. Supersedes DJAI-051 for this session. | Recorded; AGENTS.md still says cloud workspace. |
| DJAI-100 | (4 Nov 2026) **Claude does all the work**: no human designer or developer will help. Canva is a trial account only, so nothing may depend on it. | Brand and web assets are built as files in the repo (SVG, HTML, code); Figma, CreativeClaw and 21st are not needed. |
| DJAI-101 | (4 Nov 2026) **Name rule**: Mixanta, Mixaveo and Mixvanta are rejected because close or same names exist on YouTube, Instagram and in trademark records abroad. Give **5 names not on any social media platform and not belonging to a famous trademark**, checked the same way as France and India. UAE trademark search is not a concern for now. | Second naming search in progress. |
| DJAI-102 | (4 Nov 2026) **Company**: the user already has a UAE trade licence for another app and can add this as an activity. | To confirm with the licence provider and Stripe that the added activity is enough. |
| DJAI-103 | (4 Nov 2026) **Local stems at MVSEP quality**: asked why we cannot do what MVSEP does locally, and what computing power is the weakness. | Agent testing open BS-RoFormer weights: licence, quality against MVSEP stems, speed. |
| DJAI-104 | (4 Nov 2026) **Retention**: asked why MVSEP copies cannot simply be deleted at 48 hours, and for the exact time frame that means no one can sue. Told: no legal time frame gives immunity; 48 hours is a business rule; a copy can infringe when made. Recommended deleting songs and stems as soon as the mix is rendered, keeping only the mix for the download window. | Waiting for the user's decision. Supersedes nothing yet (DJAI-064 stays). |
| DJAI-105 | (4 Nov 2026) **No lawyer will be hired**: Claude does the research and verification and drafts the terms and conditions and the privacy policy. Supersedes the "lawyer" recommendations in DJAI-096/101 and `docs/legal/LEGAL-BRIEF.md`. | In progress. The user was told Claude is not a lawyer and that residual legal risk stays with him. |
| DJAI-106 | (4 Nov 2026) **Keep responsibility on the uploaders**: per-job tick box and saved evidence (time, account, hashed IP, terms version, file fingerprint, no audio), warranty and indemnity in the terms, real identities via sign-in and payment, takedown and strikes, private-only service. | In progress on `claude/attestation-20261104`. User told this shifts cost but does not stop a label suing him directly, and that a separate company and insurance are options to protect his other app. |
| DJAI-107 | (4 Nov 2026) **Build our own stem separation**: paying MVSEP is rejected ("478 usd a month is not an option. we have to build that"). The user was told the figure is pay-per-use at 730 mixes a month, about $0.67 per 10-song mix, and that a local GPU server also costs money. | Agent building from commercially licensable models (Mega53 MIT claim, drums the weak point). HTDemucs ("scientific purposes" weights) and BS-Roformer SW (no licence, unverified Apple claim) are not cleared for customers. |
| DJAI-108 | (4 Nov 2026) User questioned Arabic roots in names; they were the agent brief's choice, not a user request. | Awaiting his decision: drop Lahnelo and Mawjelo, or keep. |
| DJAI-109 | (4 Nov 2026) **The 10-song set is enough to judge the engine.** Refines DJAI-079: iterate and judge on the 10-song set; the 28-song set no longer has to be rendered each round. | Applied. Final numbers reported on the 10-song set. |
| DJAI-110 | (4 Nov 2026) **Claude does all the work**: no one will help; Canva is a trial account, and it works. Do not send customers' songs to MVSEP: the user does not hold commercial rights to them, so stems must be solved locally. | Recorded with DJAI-100/107. |
| DJAI-111 | (4 Nov 2026) **Name**: no Arabic roots; the round-2 names are rejected. It must be catchy and futuristic, because this will not be only for mixing songs: **the product will grow to provide all audio and production solutions.** Positioning is a full audio and production platform; supersedes the mix-only positioning in naming so far. | Round 3 search running. Brand copy and web design must fit the wider platform. |
| DJAI-112 | (4 Nov 2026) **Stems are internal only**, never given to customers, purely for production (intros, outros, added elements). **Three clean stems are enough: drums (all kit together), vocals, melody.** Clean is mandatory. Must run locally. Refines DJAI-103/107. | Stems agent retargeted. Model licence still matters inside a paid product. |
| DJAI-113 | (4 Nov 2026) **Tame strong melodies in overlaps**: when song 2's intro melody hits hard against song 1, especially with a key or genre mismatch, EQ the melody so strong frequencies drop and it does not sound harsh. | Agent started. |
| DJAI-114 | (4 Nov 2026) **Avoid outside services; build locally** ("I don't want headache later"). Claude tests stem quality itself and does not wait for the user to listen. **The engine's judgement must be extremely advanced and in time better than the user's ears and his audio and production knowledge.** | Stem judge in progress. Remaining services flagged to the user: LRCLIB lyrics (chorus accuracy depends on it for now) and ReccoBeats. Told him: the critic is not better than his ears today; his notes become new checks. |
| DJAI-115 | (4 Nov 2026) **Online lyrics lookups are fine with the user** (LRCLIB, Genius or similar): he sees reading a site as not stealing, and asked Claude to say if he is wrong. | Answered: reading is lower risk but not zero; lyrics are copyrighted and scraping can breach a site's terms, so use LRCLIB's public API, keep lyrics only during the job, never display them; no Genius scraping without checking its terms. |
| DJAI-116 | (4 Nov 2026) **Turn what a major-label producer knows and hears into a checklist of builds** for the engine. | `docs/PRODUCER-CHECKLIST.md`; first batch in progress: reference comparison, tone, stereo, dynamics. |
| DJAI-117 | (4 Nov 2026) **Name Sonobolt chosen by the user; domain bought** through tasjeel.ae (the user planned both `.com` and `.ae`). Hosting direction: Vercel for the website, an engine server elsewhere, RunPod under review by the user for GPU. | Availability check still running; no public announcement until it reports. No accounts or spending by Claude. |
| DJAI-118 | (4 Nov 2026) **Logo**: "a really pro logo", like top audio brands such as Serato, rekordbox and Pioneer. | Two designers working on Sonobolt: wordmark-led and symbol-led. Must not imitate those marks. |
| DJAI-119 | (4 Nov 2026) **Web and mobile must look identical somehow**; most people will use the mobile app. | One shared design system, mobile-first screens, same flow; web works in a phone browser from day one. User told payments and native details differ by store rules, and 3D is lighter on phones. |
| DJAI-120 | (4 Nov 2026) **Reliability matters more than a small hosting cost**; US$20 a month is no issue. | Launch plan includes a job queue with retry, GPU fallback, monitoring and backups of invoices and accounts. Hosting choice: Cloudflare Pages recommended, Vercel acceptable. |
| DJAI-121 | (4 Nov 2026) **Final name: Sonobolt.** The user confirmed after being told of a medium risk that Sonos objects (it has opposed SONO, SONITUS and SONITHOS; 115 live SONO- marks in class 9). | `docs/brand/SONOBOLT-CHECK.md`. No trademark filed yet. Handles to be registered by the user. |
| DJAI-122 | (5 Nov 2026) **Merge only on green checks. The build must be extremely organised, to proper software engineering standards**, so adding features is easy and bugs are easy to find; no messy code. | Required `test` check plus auto-merge in place. Code audit and clean-up plan in progress. |
| DJAI-123 | (5 Nov 2026) **Font**: user liked options 5 and 7 and left the pick to Claude. Chosen: **Martian Mono + Host Grotesk** (SIL OFL). | `docs/brand/fonts/`. |
| DJAI-124 | (5 Nov 2026) **Splice wordmark approved. Colours: black background and white type.** | Near-black `#0B0B0C`, off-white `#F4F4F2`, white buttons by default; an accent only if the owner asks; Quadrant app icon awaits confirmation. |
| DJAI-125 | (5 Nov 2026) **Symbol**: slight adjustment; variant B (slanted step) chosen; check it is safe and, if not, change its centre to make it more unique. | Check running. |
| DJAI-126 | (5 Nov 2026) **Stems: no training budget.** Upgrade the code to reach 9/10 on the stem judge without training. | Agent on TTA, ensembling, Wiener and targeted clean-up. The user was told 9 is a target, not a promise. |
| DJAI-127 | (5 Nov 2026) **Push the engine standard much higher before launch, and do not build on messy code.** The engine is not yet comparable to a senior producer. Order: finish running work; lock the sound with a golden test; split `mix.py` and `structure.py` with no behaviour change; then build the producer brain (several candidates per transition, musical understanding, genre knowledge, learned ear, notes as training, set storytelling). Supersedes the audit's "split after launch". | User told 15 Nov is more realistic than 8 Nov and not guaranteed. |
| DJAI-128 | (5 Nov 2026) **Launch moves to 15 Nov 2026** (supersedes 8 Nov in DJAI-098). **Use more agents; reach a significant milestone by 8 Nov:** split and locked core code, stems judged on 8 genres, a real job end to end, brand kit, first producer-brain modules. | In progress. |
| DJAI-129 | (5 Nov 2026) **Slit symbol approved; brand final** (Splice wordmark, Slit symbol, near-black and off-white, Martian Mono + Host Grotesk). Web design starts. | Accepted risk: lower-medium for the symbol, low for the wordmark; no professional trademark search. |
| DJAI-130 | (5 Nov 2026) **Website v1 rejected**: below 1/10; too simple, messy animation and contrast, not futuristic, looks like a 10-minute AI site. Black and white stays but with real craft. **No legal warnings or rights questions on the homepage**: they belong in the privacy policy, FAQ and terms ticked at sign-up. **Language as top international brands use it, like Apple: premium, not AI-sounding.** **Audience is wider: DJs, producers, musicians, the public**; production help too, e.g. recreating a song in a different format. The user sees it as the first platform in the world for proper DJ mixes. Expects a huge improvement. | Site v2 in progress: 3 directions, copywriter, independent critic. PR #169 auto-merge disabled. "First in the world" to be checked against competitors before use. |
| DJAI-131 | (5 Nov 2026) **Every instruction goes in the ledger, kept as an organised checklist**: "whenever I mention any instruction in our chats, it should always be in the ledger in an organized way, so you can have it always as a checklist of where you reached with the work." | `docs/CHECKLIST.md` created and the rule added to AGENTS.md in this change. |
| DJAI-132 | (5 Nov 2026) **Website graphics come from real audio analysis**, to give the site life. | Required; not started. Analysis data exists (`waveform.py`), no site graphic uses it. |
| DJAI-133 | (5 Nov 2026) **Create-mix flow**: sign up, then create a mix by uploading files together or as a zip. Show one nice graphical line per track with BPM, key and energy. Do not reveal the processing: intriguing, in professional language. | Required; not built. The current page takes several files but has no sign-up, no zip and no track lines. |
| DJAI-134 | (5 Nov 2026) **"My mixes"** shows the customer's mixes. **Retention cut from 48 to 24 hours (supersedes 48 h in DJAI-064).** After payment and completion, a download link by email. The email states: no backup, this link is the only copy, valid 24 hours, not downloaded means paying again; professional wording. | Required; not built. `retention.py`, `deploy/README.md` and `TERMS.md` 9.1 still say 48 h; no accounts, no email sender. |
| DJAI-135 | (5 Nov 2026) **Age**: Claude to advise. Advised: 18+ or the local age of majority, self-declared. | Advice recorded. The tick box and its saved record are on `main` (`web/app.py`, `tests/test_lean_web_attestation.py`). |
| DJAI-136 | (5 Nov 2026) **Domains and routing**: `.com` is the main site; UAE visitors go to `.ae` automatically. About 99% of users will be in the UAE, so route for low delay. Include server location. | Required; not built. Nothing is hosted (DJAI-060); server location not chosen. `PRIVACY.md` still has `[SERVER COUNTRY]`. |
| DJAI-137 | (5 Nov 2026) **Price: AED 100 per hour, flat**, replacing US$50 (supersedes that part of DJAI-064). No one should think twice before paying. Stripe fees are absorbed, not added. | Required; not built. `pricing.py`, the invoices and the page still charge US$50 in USD; no Stripe. |
| DJAI-138 | (5 Nov 2026) **Maximum 8 hours per mix. Never segments, always one file.** | Required; not built. Code caps at 6 hours (`max_minutes` 360). One MP3 per job today. Longest measured render is 2 hours; 4 h is an estimate, 8 h is unmeasured. |
| DJAI-139 | (5 Nov 2026) **Founder and story**: DJ Zaino (Ahmad Al Zain), sole founder. About page story: private parties without a DJ or gear; long drives without passing phones around; later retail, bars, pubs and clubs on quiet nights; a DJ on stage still brings energy and reads the crowd. Press kit to come from him. The story runs across the site. | Required; not built. No About page yet. Press kit: see DJAI-143. |
| DJAI-140 | (5 Nov 2026) **Venue marketing is held until he approaches them.** | Standing rule. Still to fix: `pricing.py` describes the full-songs preset as "background music for stores". |
| DJAI-141 | (5 Nov 2026) **Reconfirmed: stems are internal only, three clean stems, local** (DJAI-112, 114, 126). | Standing rule. Stems are not served by the API and MVSEP is off by default; the quality target is not reached and the default HTDemucs weights are not cleared for customers. |
| DJAI-142 | (5 Nov 2026) **No VAT on the price or invoices** (reaffirms DJAI-067). To verify with his accountant: if the company is or becomes VAT-registered in the UAE, charging VAT may be required by law. | Invoices have no VAT line today (`pricing.py`). Accountant check is the owner's; `docs/legal/CHECKLIST.md` lists the UAE registration thresholds. |
| DJAI-143 | (5 Nov 2026) **Press kit received, used for the About page. No client logos or implied endorsement.** | Rule recorded; About page not built. The press kit is not in this repository. |
| DJAI-144 | (5 Nov 2026) **The 10-song set is the judge** was applied; **listening notes on the latest mix, part 0**: 1st to 2nd small loudness drop before the 2nd chorus; 3rd to 4th audio quality drops, then volume rises after; 5th to 6th sweep loud; 6th to 7th drum loop of the 7th not clean and louder after the transition; 7th to 8th (generated bridge) horrible, "instrumental with instrumental, extremely random". 2nd to 3rd and 4th to 5th are fine. | Critic scored this mix 9.4 pass, so it missed them; agent is fixing the engine and adding checks. Part 1 notes awaited. |
| DJAI-145 | (5 Nov 2026) **Delivery checks by the user**: domains bought; Cloudflare token and account ID, RunPod key on GitHub secrets. Hero line and logo-free client credits await his OK. | Recorded. |
| DJAI-146 | (5 Nov 2026) **The critic standards are too low**: the engine is weak in knowledge, reasoning and logic, and does not check a mix like a professional producer. Raise the standards. | Agent building a knowledge base, a per-transition judge and strict scoring (mix limited by its worst join). User asked for his own DJ sets as the reference. Critic scores are not to be presented as quality until this lands. |
| DJAI-147 | (5 Nov 2026) **Study two public DJ sets from YouTube as examples of a good set**, then delete them: "We're not going to promote them." The user's own mixes cannot be found for now. Decision taken after he was told of the YouTube terms and copyright risk. | Audio local only, outside git; keep aggregate numbers only; delete after study. |
| DJAI-148 | (5 Nov 2026) **The focus of the set study is how the music shifts from song 1 to song 2**: scratches, wordplay, Red Bull 3Style style. Not timestamps. Narrows DJAI-147. | Study written in `docs/TRANSITION-STUDY.md`. Nothing from it is in the engine yet; nobody has listened. |
| DJAI-149 | (5 Nov 2026) **Overnight, carry on working**; he expects major progress by morning. | Standing for that night. Work continues through agents and merged PRs. |
| DJAI-150 | (5 Nov 2026) **Use Microsoft Edge for browser checks**, and double-check GitHub, because his email shows failures only. | Open. The Claude extension is not connected to a browser; Edge is read-only for me. Checked with `gh` instead. |
| DJAI-151 | (5 Nov 2026) **Go through the GitHub settings and change the wrong ones.** | Done for repo settings: update-branch and delete-branch-on-merge on, 32 dead runs cancelled. Left to him: billing check, Dependabot alerts, deleting 5 old secrets, because my rules bar security-setting changes and permanent deletion. |
| DJAI-152 | (5 Nov 2026) **He can't listen for now.** Work continues without waiting for his ear; an independent review stands in for merge clearance. A cloud session: "Not now". | Standing until he says otherwise. |
| DJAI-153 | (5 Nov 2026) **Focus engine upgrades on functions, knowledge, reasoning and logic rather than rendering; no trial-and-error learning; the plan must be clear.** Supersedes rendering candidates per join in DJAI-146 work. | Plan in `docs/ENGINE-PLAN.md`. Building. |
| DJAI-154 | (5 Nov 2026) **All engine plan targets finish today; don't assume dates.** The dates in the first plan were invented by Claude. | Dates removed from `docs/ENGINE-PLAN.md`. Building in parallel; whatever is unfinished gets reported plainly. |
| DJAI-155 | (5 Nov 2026) **Ignore MC shouts totally. Scratches are doable; the study didn't really study them.** Supersedes the MC vocals part of DJAI-091 and the plan's move of scratches to after launch. | Scratch study and build started. MC shouts removed from the plan. |
| DJAI-156 | (5 Nov 2026) **Launch worldwide.** Which company carries the app is decided later. Supersedes the recommendation to leave out the EU and UK. | Open. Needs EU and UK representatives and consumer build; legal pack being updated. |
| DJAI-157 | (5 Nov 2026) **Songs and stems are deleted when the mix render is ready.** The finished mix keeps its 24-hour link (DJAI-134). | Being built. Terms and Privacy to match. |
| DJAI-158 | (5 Nov 2026) **Legal entity: quotesdone technologies, under the QuotesDone trade licence, Dubai, UAE. Emails info@sonobolt.com and support@sonobolt.com.** | Being applied to Terms, Privacy, Copyright. Street address and phone not given. Sole establishment, per the licence. |
| DJAI-159 | (5 Nov 2026) **Claude handles the DMCA agent.** | Preparing the filing. Creating the Copyright Office account and paying are his to do under Claude's rules. |
| DJAI-160 | (5 Nov 2026) **Set up Cloudflare and Tasjeel in Microsoft Edge.** | Blocked: Claude's browser extension isn't connected to Edge. No hosting until he says the app is ready (still applies). |
| DJAI-161 | (5 Nov 2026) **RunPod test allowed if justified.** | Justification given to him; about US$10 cap proposed; awaiting his go. |
| DJAI-162 | (5 Nov 2026) **Hero line "The mix that listens to itself" rejected.** Real name may show; all press kit credits are true. | Options offered. Credits marked confirmed. |
| DJAI-163 | (5 Nov 2026) **Remove old files if not needed.** MVSEP stems may be deleted once the comparison with our local stems is finished. | Old-file removal started behind a restore tag. MVSEP deletion waits for the comparison. |
| DJAI-164 | (5 Nov 2026) **Hero line: "Bring the songs. We'll play the set."** | Being applied to the homepage. |
| DJAI-165 | (5 Nov 2026) **RunPod test waits until the build is nearly ready, before launch.** Supersedes DJAI-161's go-ahead. | Deferred. |
| DJAI-166 | (5 Nov 2026) **Profile pictures and covers for Instagram and the other social platforms.** | Built from the brand kit, PR #183, sent to him. |
| DJAI-167 | (5 Nov 2026) **Use the skills library to build the stem separator faster.** | Searched: no audio separation skill exists. PyTorch and benchmark skills passed to the stems agent. |
| DJAI-168 | (5 Nov 2026) **Verify all Tasjeel settings; extension is connected on Edge; Tasjeel is logged in.** | In progress. Found: `.com` registrant verification pending; domains don't resolve; both auto-renew on. |
| DJAI-169 | (5 Nov 2026) **"fine use runpod"**: run the RunPod test now. Supersedes DJAI-165. | Running with a cap of about US$10. |
| DJAI-170 | (5 Nov 2026) **WHOIS can be quotesdone. He will add the licence activity later, after verifying, since portal may already cover it.** | WHOIS change in progress. Activity left with him. |
| DJAI-171 | (5 Nov 2026) **No marketing in Europe at launch.** The service stays open worldwide. Narrows DJAI-156. | EU, UK and DSA representatives move to before any European marketing, or if European users grow large. Claude's reading, no lawyer has checked it. |
| DJAI-172 | (5 Nov 2026) **Block any country that causes issues; keep to the UAE or safe countries. UAE IPs go to .ae automatically.** Supersedes DJAI-156. | Cloudflare at launch. Which countries: awaiting him; recommendation UAE alone. `.ae` alone doesn't add speed: server location does. |
| DJAI-173 | (5 Nov 2026) **Leave Stripe and all payments for later, on the website stage.** He already has Stripe for quotesdone.com. | Deferred. Recommend a separate account under the same login. |
| DJAI-174 | (5 Nov 2026) **Public phone +971 56 791 8605. Address "UAE, Dubai only"; the e-trader licence needs no office. Adding an activity costs AED 200 at most; he will check.** | Applied in PR #186. DMCA needs a street address, so the US stays closed unless he gives one. |
| DJAI-175 | (5 Nov 2026) **No VAT yet: threshold not reached.** Replaces the open conflict in DJAI-142. | Consistent with the FTA's AED 375,000 rule. Watch the threshold across the whole business, including QuotesDone. Accountant to confirm once. |
| DJAI-176 | (5 Nov 2026) **Launch in the UAE first. Other countries later, maybe after a month or so.** Settles DJAI-172's choice. | Terms say the United Arab Emirates. Country gate to build. |
| DJAI-177 | (5 Nov 2026) **Build the stem separator from scratch: "the whole point is that you build it from scratch".** He had believed this was done. Corrects Claude's use of third-party trained models under DJAI-107, 112, 126. | Claude's failure to say so plainly is on record. Plan and pipeline being built; paid training needs his budget approval. Local third-party stems PR #188 held. |
| DJAI-178 | (5 Nov 2026) **No third party for stems; deep study first; no useless training unless the code is extremely strong; never trial and error. Leave Arabic for now. First run must score at least 8.** | Study and code in progress. 8 is the first-run gate; Claude has told him it can't be promised before a run measures it. |
| DJAI-179 | (5 Nov 2026) **Website rejected, 3 out of 10; wants 7-8.** Slow and laggy, confusing shapes, dated; 60 fps on iPhone 13 and up, Samsung S22 and up; real 3D; copy at Apple and Pioneer level; standard elegant tabs with smooth dropdown; nice motion when loading and uploading songs; colour only if it works with black and white; must be unique, copy no one; don't rely on him for links; use the skills well; next revision one shot. | New brief and copy in progress. Direction A stopped. |
| DJAI-180 | (5 Nov 2026) **Lyric video for the mix, at launch.** Dark background, professional animation; optional client picture as background. Later: party visualizer, then licensed video clips. He will attach one of his songs and withhold the lyrics, to test detection and language on the first minute. | Build started. Waiting for his test song. Lyric display added to the legal review. |
| DJAI-181 | (5 Nov 2026) **Zip concept rejected: "Forget that idea totally."** Must relate to audio and look really advanced. Supersedes the zip choice. Lyric video: 9:16, 60 fps, and lyrics must move with the audio exactly. Agents: cheapest capable model, always high effort. Before approving training budget he wants the mechanism explained. | New concepts in progress. Budget not approved. |
| DJAI-182 | (5 Nov 2026) **No paid training without a guaranteed result. Find existing trained models and GitHub code and build on them.** Supersedes DJAI-177 and 178's no-third-party for launch. | Pretrained local stems PR #188 landing; research on best models running. Claude refused only the part about hiding the source: notices stay. Training cost and own model code held, no spend. Licence risk told to him. |
| DJAI-183 | (5 Nov 2026) **Phone speed test fine. Website background feels dead: plain black with text; needs more life and elements, professional and neat.** | In the concept round. |
| DJAI-184 | (5 Nov 2026) **Lyric video: first video's timing fine, second not; feels like PowerPoint, no emotion or story like big artists' videos. Don't spend time on it for now.** Top priority: stems, website, code arrangement. | Lyric video paused, PR #195 held. |
| DJAI-185 | (5 Nov 2026) **Use the numbers of existing trained models and build on top: "what is there, you add on... we're upgrading. So this is totally fine."** Settles stems after DJAI-177, 178 and 182, and his brief "we always build our own" for code. | Local pretrained stems on main (#198), with our combining and clean-up. Research on the best per-stem set running. Licence notices stay. Licence risk accepted by him. |
| DJAI-186 | (5 Nov 2026) **Website: combine all four concepts, "in a smart way. I like them all."** One journey, not four looks: Desk is the hero (the mixer moves itself), the camera follows a lit channel into Lock (two waveforms locking is the mix moment), then Driver (the sound leaves through a speaker), then Range (the whole set seen as a landscape), then a close. Background alive on every screen, professional and neat; headline on two lines; hero visibly moving; 60 fps on iPhone 13 and up; only one scene's weight loaded at a time. Supersedes the "choose one of four" step in DJAI-181 and 183. Zip stays rejected. | Decided. Built 8 Nov 2026 in PR #207 (one journey on the index; separate concept pages archived in `archive/site-v3-concepts-20261108`). 60 fps on a real phone not yet checked. |
| DJAI-187 | (5 Nov 2026) **"Let's finish running tasks; handover on GitHub as the source of truth; audio by address."** Everything (handover, brand kit, website, code) must be in the repository; audio and other files that cannot go in Git are kept as addresses so a cloud or local session knows where they are. | `HANDOVER.md` is the entry point; `docs/SETUP.md` lists every address. Songs 31 to 40 are not in any release (gap). |
| DJAI-188 | (5 Nov 2026) **"I don't want any open PR to be left out for next week. All has to be merged."** End state: zero open pull requests. Changed later the same day: he kept #186, #195, #196 and #204 open into next week, so this week only #200 and the handover land (see `HANDOVER.md`, section 6). |
| DJAI-189 | (5 Nov 2026) **Stems by combining pretrained models and our own filtering.** Claude's note on record: this is not risk-free (weights' licences, and the filtering is unproven by ear). | Local stems on main (#198); research on the best per-stem set (`claude/stem-models-research-20261105`) running. `docs/STEM-MODELS-RESEARCH.md` when it lands. |
| DJAI-190 | (5 Nov 2026) **Learning over time must be in the structure.** The system should improve as it is used. Customer audio is excluded, because it is deleted when the mix is ready (DJAI-157). | To build; nothing built. Only derived numbers may be learned from, never customers' songs. |
| DJAI-191 | (5 Nov 2026) **Lyrics are checked by browsing** (web lookup, nothing stored). Terms and copyright for lyrics go on the legal list. | Lyric lookup and the legal line are to do. The lyric-video PR (#195) is code only, off by default. |
| DJAI-192 | (5 Nov 2026) **Licence activity costs AED 200 at most, as he said.** Restates DJAI-174. | His to check and add; nothing for Claude to do. |
| DJAI-193 | (5 Nov 2026) **Standing rule: "once something is rejected it gets cleaned out on spot immediately."** In the same turn: tag under `archive/`, remove from main and open PRs through a PR, close the PR, drop the branch, take it off previews. Local files that need permanent deletion are his to run, by a prepared command. Prompted by: "If it's something rejected then why its still there?" | Applied 5 Nov: tags `archive/website-rejected-20261105`, `archive/website-v1-20261105`, `archive/website-preview-20261105`, `archive/brand-rejected-20261105`, `archive/naming-round3-a-20261105`, `archive/naming-round3-b-20261105`; PR #169 closed; MC shouts and rejected logo and name concepts removed (#200). In `AGENTS.md` and `docs/OWNER-WORKING-RULES.md`. |
| DJAI-194 | (5 Nov 2026) **Render the website directly on Cloudflare so it is always accessible to him, with a small "Under development" mark.** | Live at https://sonobolt-preview.pages.dev/ (Cloudflare Pages project `sonobolt-preview`, no custom domain, noindex). Deploys on every push to main that touches `site-v3/`, and by hand. |
| DJAI-195 | (5 Nov 2026) **Stems are paused until next week, when he will explain exactly how it works.** Method he wants: collect data from every model; put it all side by side; understand each one's methodology and how it reached its score; learn how to raise the score. His words on the data: "$2,000-$3,000 worth of data, if not more". Target: "not a single genre for us should be below 8, and on average we should be above 8.5 or 9". | Resumed 8 Nov, see DJAI-198. Honest state beside the target: 6 models tested; EDM 6.7, Metal 7.0, World 7.0 (mean of 7 windows 8.34); Arabic out for now; models excluded by Claude's licence filter are untested; per-genre routing and frequency-band mixing are not done. The collected data is in `docs/STEM-MODELS-RESEARCH.md` (`claude/stem-models-research-20261105`, PR #204). Refines DJAI-189. |
| DJAI-196 | (8 Nov 2026) **"you keep asking me about merges. i am not the one to decide such technical coding matter."** Merge decisions are Claude's, under AGENTS.md: independent review cleared and CI green on the exact head commit. Do not ask him whether to merge. | Applied 8 Nov 2026: PR #207 merged on that basis; rule saved in Claude's memory. |
| DJAI-197 | (8 Nov 2026) **"I've already explained that in the ledger in the handover. So my method was already explained."** The stem method is DJAI-195; do not ask him to explain it again. Order: finish code arrangement first, then stems. | Applied: stems follow the DJAI-195 method. Code arrangement is PR #209. |
| DJAI-198 | (8 Nov 2026) **"start stems in parallel"**: stems start alongside the code-arrangement review instead of after it. | Started 8 Nov 2026. Step 1 of DJAI-195 (public data and methodology) is `docs/stems/MODEL-LANDSCAPE.md`; local measurement runs in a separate agent. |
| DJAI-199 | (8 Nov 2026) **Legal: "protect us in any case and become 100% safe", "locally and internationally".** Finalize the legal pack; plan, then attack it as every authority that could sue us, adjust terms and privacy, and keep going until it can be confirmed safe. | Legal pack merged (PR #186, PR #215); launch code fixes in progress (PR #212 site, PR #214 web). Verified laws (UAE and international) and red-team rounds in `docs/legal/RED-TEAM.md`. Claude's note on record: no document makes a business 100% safe; the verdict states residual risks honestly. |
| DJAI-200 | (8 Nov 2026) **"license activity on trade license dont worry about it. and for UAE i wont have a lawyer so the agent can study UAE law before making any call. the music itself, the agent has to find the way to keep the responsibility on the customer 100%."** | Applied to the legal agent: trade-licence activity dropped; no lawyer, so every UAE call cites the law's own articles; customer-responsibility structure for uploaded music is its core task (what the law cannot shift is stated plainly). Supersedes the lawyer and licence-activity items in DJAI-105, 174, 192. |
| DJAI-201 | (8 Nov 2026) **"make sure that we have ponytail skill running and agent reach and browser reach, like all these tools that would help actually in the build of this app or any other app."** | Applied: ponytail and the browser tools are named in every agent brief; saved as a standing rule. Agent Reach install was blocked for Claude by the app; the owner installed it himself on 8 Nov. |
| DJAI-202 | (8 Nov 2026) **"Posthog added"** (after asking about Playwright, PostHog and Firecrawl). | PostHog plugin enabled on his account. Before it tracks anyone: consent banner, input-masked replays, privacy-policy coverage (legal agent, PR #186). Claude-session capture left off. Playwright already installed; Firecrawl not added. **Update 9 Nov:** EU Cloud project 341814 set up in his account by Claude: client IP discarded, no session replay, events kept 1 year, PostHog DPA signed; the public project key and EU host are repo variables used only by the production site build. |
| DJAI-203 | (8 Nov 2026) **Account sign-up model.** Sign-up with name, phone, email, date of birth and an email one-time code; record the sign-up IP and approximate location; the customer opens the Terms and ticks acceptance before the account exists; rights confirmed at every upload, for every service used (reproduction, DJ mix, features added later); we own no rights in the music; no copies of songs or stems are kept: everything is deleted at mix generation except the mix link, which expires. Terms and Privacy as protective as the law allows. | Documents applied in PR #215 (merged): Terms 5, 6.1, 6.6, 6.8, 9; Privacy 2, 4, 5; `docs/legal/DELETION-PROOF.md`. Code: `docs/legal/CODE-CHANGES.md` A1 to A10 and D1 to D11, not built. |
| DJAI-204 | (8 Nov 2026) **E-trader licence.** Its two activities, software house and portal, cover the platform and future AI services (he checked with the authority). No LLC. Licence activity and LLC conversion are not open risks. | Applied in PR #215: operator "Sonobolt, a service of Quotesdone Technologies", E Trader licence no. 1633275 (Dubai DET); personal liability stated once as a fact (`docs/legal/RED-TEAM.md` section 7, F1), insurance optional. Settles the company question left open in DJAI-156. |
| DJAI-205 | (8 Nov 2026) **Payments: Stripe first, with alternatives ready if Stripe refuses.** Claude drafts any message to Stripe and the owner approves it before it is sent. The mobile app uses in-app purchase. | Terms 10.4 covers app-store payments; `docs/legal/CODE-CHANGES.md` M1 (Apple In-App Purchase and Google Play Billing in the apps, Stripe on the web). No message to Stripe drafted yet. |
| DJAI-206 | (8 Nov 2026) **Serve the whole UAE, not only Dubai.** His reasoning: a Dubai licence lets an online business serve the whole UAE; licence instruction 12 is about the physical place of business, and a home-based e-trader operates from Dubai. **Address:** Botanica, Jumeirah Village Circle (JVC), Dubai, United Arab Emirates, his home, published at his instruction. | Applied on `claude/legal-followup-20261108`: Terms summary, 1.1, 4.5, 18.3; Privacy 1, 2, 8; Copyright Policy introduction and section 2. Residual uncertainty and optional written confirmation from DET in `docs/legal/RED-TEAM.md` 9.1. Supersedes the Dubai-only draft merged in PR #215. |
| DJAI-207 | (8 Nov 2026) **No VAT until registered.** He is not registered and charges none. | Terms 10.3 says so; invoices must not say "Tax Invoice" or show a VAT line (`docs/legal/CODE-CHANGES.md` B2). Change both on registration. |
| DJAI-208 | (8 Nov 2026) **AED 99 per hour everywhere, website and app.** "psychologically better"; he accepts the lower net; may change after the first customers. Supersedes the AED 100 in DJAI-137. | Legal documents applied on `claude/legal-followup-20261108` (Terms 10.1; example in 10.2: 3 hours quoted AED 297.00, 2 h 52 min billed AED 283.80). Code (`pricing.py`, invoices) and site copy belong to the web and site agents. |
| DJAI-209 | (8 Nov 2026) **"You are the expert. I rely on you"** (asked to read the Arabic legal text himself). Claude checks the Arabic and legal texts; there is no human legal or Arabic reviewer. | Arabic check in `docs/legal/AR-CHECK.md` (legal pack). Applied. |
| DJAI-210 | (8 Nov 2026) **"Yes no need for flat number."** The business address is Botanica, Jumeirah Village Circle (JVC), Dubai, United Arab Emirates, with no unit number. Refines DJAI-206. | Applied in the legal pack and site footer. |
| DJAI-211 | (8 Nov 2026) **Production checklist** (four screenshots): "Do we have these stuff? Are they needed?" | Audited item by item in `docs/PRODUCTION-READINESS.md` (PR #223); launch items in progress. |
| DJAI-212 | (9 Nov 2026) **Technical, legal, data and merge decisions are Claude's; the owner gives product direction only.** "what I do is give you the direction of what I want to achieve in my app ... legal review, technical issues, and such stuff, this is purely your thing to manage and solve." Target: "safe 100% legally ... works 100% perfectly with no bugs ... quality is mastered and perfected." Extends DJAI-196 beyond merges. | Decision taken under it the same day: MUSDB18 (research-only licence) is no longer used for any stems scoring or calibration; replaced by test music whose licence allows commercial use, and the judge calibration and held-out checks are rebuilt on it. Numbers measured on MUSDB stay in the record, marked as such. |
| DJAI-213 | (9 Nov 2026) **No monthly server; pay per use only.** "I'm not gonna be renting a server. I will do per usage... maybe I will not get any customer in a month. That would be a pure waste of money." Confirmed again: the GPU is "100%" per use, never monthly. | Supersedes the hosting direction in DJAI-117 (Vercel, an always-on engine server, RunPod under review). Design not merged yet: the first draft of `docs/OPS-PER-USE.md` (unmerged branch `claude/ops-launch-20261109`, commit 59721588) chose Cloudflare Pages, Azure Container Apps in UAE North scaled to zero (about $0.03 a month at zero customers) and RunPod Serverless for the GPU. Claude's decision under DJAI-212 the same day: customer audio must not leave the UAE, so the GPU must be UAE-resident and started per order; RunPod only as a documented fallback if no UAE GPU can be obtained. The note is being revised to that and is not yet verified. |
| DJAI-214 | (9 Nov 2026) **Stripe: use his existing account for Quotesdone Technologies** (same business as the trade licence). Invoices labelled Quotesdone Technologies are fine; the name is generic on purpose. He signs in on his laptop himself. | **Superseded the same day:** Claude may not create accounts and the owner chose not to, so Sonobolt uses the existing QuotesDone account itself; PR #230 sets `statement_descriptor_suffix=SONOBOLT` (statements read QUOTESDONE* SONOBOLT) and only touches holds tagged `metadata.app=sonobolt`. Merged 9 Nov. Business address in Stripe updated to Botanica, JVC by the owner. |
| DJAI-215 | (9 Nov 2026) **Supabase offered** for accounts and sign-ups if needed (he has an account). | Not used: accounts are already built; Supabase's free plan pauses after a week idle, Pro is monthly, and it has no Middle East region. Records stay as files on UAE storage (DJAI-213). |
| DJAI-216 | (9 Nov 2026) **GPU: pay per use; RunPod for now.** "we can use runpod for now till we are ready to launch fully". Later clarified: "I didn't say no AWS... if we opened Azure, then why do we need AWS?" | RunPod for build and test with test audio only. Production order (Claude's decision): Azure UAE North GPU if it passes Gate 0, else AWS me-central-1 (UAE), else RunPod. RunPod has no UAE location, so using it in production would be an exception to the UAE-only audio decision under DJAI-213: allowed only if both UAE options fail, and only after the privacy documents name RunPod as a processor abroad. In `docs/OPS-PER-USE.md` (PR #231). |
| DJAI-217 | (9 Nov 2026) **Uploads: a zip or individual files, and every file scanned for malware** ("connect VirusTotal or whatever is a free tool"). | Zip upload already on main (zipsafe: bombs, unsafe paths, nested archives refused; each member sniffed and probed). Scanner: ClamAV on our own server, not VirusTotal (its public API forbids commercial use and shares uploads with third parties). Scan before any decoder, fail closed, refused orders deleted with proof and not charged. In progress. |
| DJAI-218 | (9 Nov 2026) **Arabic: the word for a mix is مكس (plural مكسات, "my mixes" مكساتي), everywhere**, replacing مزيج. | Website pages: site wiring PR. Legal texts, emails and invoices: separate PR (formal texts use the accusative مكساً). In progress. |
| DJAI-219 | (9 Nov 2026) **Domains: he booked .com and .ae so nobody else can.** | Claude's decision: sonobolt.com is the primary address (site, email, Stripe, legal); sonobolt.ae redirects to it when the site goes live. App emails send from notify.sonobolt.com through Azure Communication Services (data location UAE); the existing mailbox (mail.sonobolt.com) is unchanged. |
| DJAI-220 | (9 Nov 2026) **Browser setup is Claude's work on his laptop** ("the whole point of me opening local sessions is that you do it on my browser. i am giving you full permission"). | Done in his Edge: Stripe review, PostHog EU project (IP discarded, no replay, 1 year retention, DPA signed), Azure budget $20/month, email service and domain. Limits that stay: Claude does not create accounts or type passwords, and some saves (Stripe business address, Cloudflare DNS) were blocked by Claude's safety checks, so he clicked Save. |
| DJAI-221 | (9 Nov 2026) **The old plain app pages are "extremely horrible, not our design".** | Every customer-facing page uses the Sonobolt site design; the old plain pages are a technical reference only and get removed or redirected once the new pages cover the flow (site wiring PR). |
| DJAI-222 | (9 Nov 2026) **The customer does not pick hours: we estimate the mix length from the uploaded songs.** "when the client uploads 50 songs and requests 4 hours, that's not possible unless it's full songs... as per the amount of songs shared, the estimated duration of the mix is this much... from 30 songs we tested, what was the length of that mix if we always transition on the second chorus... they add more or that's it... we quote the exact duration, e.g. 1 hour 20 minutes, not whole hours." | Built (PR claude/length-estimate-20261109): estimator calibrated on 9 real renders (`docs/LENGTH-ESTIMATE.md`), `/api/quote` from song lengths, hold at the top of the band, bill by delivered minutes. Terms 10.1 and 10.2 wording is a separate legal pass. |
| DJAI-223 | (9 Nov 2026) **The whole web app must carry the four-concept world** (Desk, Lock, Driver, Range): the app pages were "very basic, extremely basic... I want the whole web app to look like someone is diving into the future of music, technology". | Design prototype in draft PR #239 (owner judging stills and 60 fps clips; round 2 in progress). |
| DJAI-224 | (9 Nov 2026) **Every animation at 60 frames per second or better**; "I don't want anything slow. I want it to feel really advanced"; use the installed motion and design skills. | A floor, not a target: frame times measured per page (p95 at most 16.7 ms, no long frames). Long frames of 25-108 ms found in the prototype are being removed. |
| DJAI-225 | (9 Nov 2026) **Card hold = estimate + 10%**; "if still after the 10% the customer owes us, it's our mistake in the estimation, we shouldn't charge them"; shorter mixes pay less. | Merged in PR #236: hold ceil(estimate x 1.10) minutes, capture the exact delivered minutes, never above the hold. Chosen over charge-then-refund because Stripe keeps its fee on refunds. |
| DJAI-226 | (9 Nov 2026) **Launch gate:** our own optimised stems numbers; a 10-genre, 10-song stems test; a trial mix that passes the judge and then the owner's ears; then a SOFT launch without heavy social media; then more transitions, especially scratches "so that it gives the mix more energy". | Stems licence-safe test set and scratch prototype in progress; launch waits for these steps. |
| DJAI-227 | (9 Nov 2026) **A mix should take about its own length to make; 24 hours at most**; "there is no way that we will ever need 96 hours, and that would actually be the biggest failure"; an email to him on the spot when something major goes wrong; songs kept as briefly as possible. | Job limit 96 h to 24 h and email alerts to management@quotesdone.com in progress; Blob backstop stays 2 days; legal texts changed to 24 h (PR #241). Reaching about 1x the mix length needs parallel per-song analysis (part C). |
| DJAI-228 | (9 Nov 2026) **DJ mixes: delete each original upload as soon as its edited excerpt is made**; keep only the short edit. | Claude's advice recorded: the edits are still copies and adaptations under Decree-Law 38/2021, so deletion is data minimisation and good-faith evidence, not a cure; the Terms warranty, private delivery and takedown remain the protection. Implementation with part C (worker split). |
| DJAI-229 | (9 Nov 2026) **A DJ listener**: a second reviewer that listens like a DJ (separate from the loudness checker) and repairs weak transitions the way he does in FL Studio; OpenRouter acceptable. | Prototype in progress: the listener runs on our own machines only (the same GPU that makes the mix, which is in the UAE unless the DJAI-216 RunPod exception is ever used); no customer audio is ever sent to OpenRouter or any AI API; OpenRouter may only see numbers; a rating page to learn his ear. |
| DJAI-230 | (9 Nov 2026) **The end-to-end workflow** (upload, estimate, pay, deep analysis, song ID, lyrics, stems, intros, two energy shapes, BPM-gap transitions, second-chorus switch, a final reviewer that fixes peaks above -3 dB with gradual ~10 s gain dips and never whole-file limiting, MP3 320 only, ready email with the 24 h no-copy reminder, receipt to the customer and to him, download tracking, a WhatsApp reminder, no AI calls). Hand-over: the incoming intro over the outgoing second chorus as heard; never the verse after it. "ignore bcc": no copies of mixes to him. | Gap analysis done; fixes in progress: peak gain ride, two shapes + BPM-aware order, receipt/owner copy/download tracking/expiry reminder, no-post-chorus test. WhatsApp after the soft launch (needs a dedicated number in his Meta business account). BPM-gap bridge needs a new design: the generated bridge heard on 5 Nov sounded wrong (DJAI-144); the owner wants bridges, see DJAI-235. |
| DJAI-231 | (9 Nov 2026) **Lyrics and song ID: the safe version.** A licensed lyrics service only if it costs about US$0.01 per song (a few dollars per order); later, for the lyric video, price about +50% and up to about US$10 per order for a licensed service. | Research: no licensed lyrics source with section labels fits; song ID via AcoustID/MusicBrainz needs monthly fees (EUR 50 / US$100), so none at launch; tracklist from file tags; structure from local detection; no outside lyrics. |
| DJAI-232 | (9 Nov 2026) **Social media priority:** Instagram and LinkedIn first, then Facebook, then TikTok and Snapchat; he creates the accounts. | Not started; profile copy and images on request. |
| DJAI-233 | (10 Nov 2026) **Clean code throughout the build:** "make sure you are building like a proper software engineer. i dont want the code to be messy". Restates DJAI-122 and DJAI-127. | Standing rule. Every builder brief and independent review checks maintainability. Code-health audit of main done 10 Nov; cleanup of quiet files in progress; jobs, cli, setplan and djedit splits wait until the open PRs on those files merge. |
| DJAI-234 | (10 Nov 2026) **The customer has no say in tempo: "we are the experts".** The customer picks only the energy direction (low to high or high to low). Tempo, BPM order and how a tempo gap is crossed are ours. | Applied to the two-shapes review (PR #246): nothing customer-facing offers tempo control, the free-text box ignores tempo requests, and a BPM gap never reverses the energy direction the customer picked. |
| DJAI-235 | (10 Nov 2026) **The BPM-gap bridge: "the bridge would sound great if it was a instrumental beat with some scratches on".** His spec, same day: when song A and song B are over 10 BPM apart (the 10 BPM limit is DJAI-053), an instrumental beat in a key similar to song B blends in on song A's second chorus; when the chorus ends, 16 bars of that beat play; bars 1–8 the BPM rises gradually with scratches on top ("the scratches, if they are played really well, they would actually make that transition... sounding really smooth"); bars 9–16 song B's intro blends in, so that song B's vocal starts as bar 16 ends. Study scratching from proper sources (online, YouTube channels); beats and scratch samples must be completely fine for us to use, and we may train on them. Corrects Claude's summary that the bridge was rejected: the 5 Nov generated bridge sounded wrong ("instrumental with instrumental, extremely random", DJAI-144). | Prototype and scratch-technique research started 10 Nov. Beats made by us or CC0/public domain with licence proof; no samples from records; audio assets outside Git. Local learning only; paid training needs his budget approval. Off by default until he approves the demo clips. |
| DJAI-236 | (10 Nov 2026) **"all scratches rejected. i am quite sure you didnt study what scratches are."** Every scratch demo of PR #242 (one bar on the switch downbeat, from the incoming song's own word or drum hit, ducked under the music) is rejected. | PR #242 closed the same night, kept only as tag `archive/scratch-transitions-20261110`; the bridge is parked with them (DJAI-237). Scratches restart from a real study of turntable technique (published measurements such as Hansen and Bresin; research notes kept outside Git) and reference recordings that are licence-clean, judged by his ear before any code is kept. |
| DJAI-237 | (10 Nov 2026) **The bridge and scratches are parked until last, just before launch:** "keep the bridge and the scratch matter for later... finish the rest of the stuff and don't worry. There's a lot you need to learn before we build that." Supersedes the 10 Nov start of the bridge prototype in DJAI-235. DJAI-226 placed scratches after the soft launch; his words now make bridge and scratches the last work before launch. Which launch (soft or full) is confirmed when he reopens the item. | Bridge prototype stopped and saved on a branch without a PR; scratch PR #242 archived (DJAI-236). All other launch work continues. |
| DJAI-238 | (10 Nov 2026) **"Launch" means sonobolt.com live and working for him; posting on social media is a separate, later step.** "when I say launch, I mean, I really want to see things there running on the website... no one knows about it... That would be me accessing it." Bridge and scratches come after the site is live (DJAI-237). Supersedes the order in DJAI-226 (stems, 10-genre test, trial mix, soft launch, then scratches) and DJAI-237 ("the last work before launch"): the site goes live first; the stems fine-tune (DJAI-241) runs alongside; bridge and scratches follow. For the trial: "use 10 songs that are nearby in terms of the BPM, and you wouldn't require a bridge." He approved the current normal transitions: "it was fine... It needs just little tuning." | Deploy track started: Azure CLI installed and signed in; providers, budget and GPU quota being set up; deploy waits for the 24 h limit (PR #243). Trial mix will use 10 songs within 10 BPM of each other. |
| DJAI-239 | (10 Nov 2026) **Spending caps:** Azure "50 is fine for azure" (US$50 a month, email alert at 80%); stems fine-tune on RunPod "Yes, up to $12", then "Yes, $24" to cover vocals and bass; US$24 supersedes US$12. Supersedes the US$20/month Azure budget set up under DJAI-220 (DJAI-120's "US$20 a month is no issue" was a remark, not a cap). The US$6 ceiling per run is Claude's own limit from `docs/stems/FINETUNE-PLAN.md`, not his figure. | Budget alert being created as code; each fine-tune run reports its expected and actual cost. |
| DJAI-240 | (10 Nov 2026) **Building is not launch (narrows DJAI-212 to launch):** "safe 100%... that's when we launch, not when we are building now." Research data may be used to study and compare. MUSDB, deleted the same night by Claude's mistake, is re-downloaded "onto RunPod" for comparison only; it never trains the weights that ship. Heavy tests run on RunPod ("my laptop is not powerful... I want to finish") and move only the clips a test reads ("15 gigabytes... that's nonsense"). | Supersedes DJAI-212 in part: MUSDB may again be used for comparison and scoring while building; it still never trains shipped weights, and the stems judge stays calibrated on the licence-safe set. MUSDB is evaluation-only on RunPod; training loaders refuse it. |
| DJAI-241 | (10 Nov 2026) **Stems end in our own numbers: "Sonobolt Vocals, Sonobolt Drums, Sonobolt Bass", plus Sonobolt Melody; exactly four stems: "vocals, drums, bass, melody. That's it."** in one table beside every public model, by genre and stem, on the same songs: "No one can ever tell me that I'm using someone else's number... Because I have fine-tuned them." No pick-the-best-model-per-genre copy. He chose "Fine-tune first" over closing the chapter on the cascade. | Claude's gate, not his words: a part takes the Sonobolt name only if our fine-tuned version beats the original on held-out data; base-model licence credits stay in `third_party/`. |
| DJAI-242 | (10 Nov 2026) **Order of work from the 10 Nov handover, and no secret ever passes through a session:** "1) finish merging the reviewed PRs (#248, #252, #247, #256) with green CI on the exact head; 2) finish #246, then #239; 3) build GitHub Actions workflows for Azure deploy (OIDC), RunPod runs and Stripe setup, so no session ever needs a pasted secret; 4) fix #254 review items and #257, then deploy sonobolt.com; 5) stems fine-tune on RunPod within the $24 cap, ending in the Sonobolt Vocals/Drums/Bass/Melody scoreboard." "Do not ask me for API keys or secrets in chat." | #247 merged on green CI at its exact head. From 10 Nov 10:30 UTC every Actions job is refused by GitHub billing, so the other merges wait for the owner to fix billing; nothing is merged without green CI. #246 and #239 fixes pushed; #257 reconciled; #254 review fixed with the OIDC deploy workflow; Stripe and RunPod workflows in PR #258. Secrets are entered by the owner in GitHub's environment settings only. |
| DJAI-243 | (10 Nov 2026) **Scratching is to be learned and built: supersedes the scratch half of DJAI-237 (the bridge stays parked).** He sent five YouTube lessons: "you can study this content to understand how scratching is done. this feature should be built in our code", then ten more: "if you master these, the engine will be good enough to launch". He wants to be told "what did you learn and what you built in the code to apply what you learned". | Study blocked on 10 Nov: the cloud session's network refused YouTube; after the djai-engine environment allowed it, YouTube asked for a sign-in bot check, which we do not get around. The owner fetches the 15 lessons on his own PC (DJAI-099) into a private draft release; the study then runs from those files. Videos stay out of Git (DJAI-037); notes outside Git (DJAI-236). Code only after the study, demo clips for his ear first. |
| DJAI-244 | (10 Nov 2026) **Use more parallel agents, and match the model to the task:** "You can use more agents. However, if the task is simple, give them Sonnet or Haiku depending on the task. Don't use Opus always." | Applied from 10 Nov: simple fetching or mechanical work goes to Sonnet or Haiku; reviews and design keep the stronger model. |
| DJAI-245 | (10 Nov 2026) **Browser steps wait for a local session:** "Anything that requires actually me doing stuff on the browser, keep it for later. I'll mark them down so that I can open a local session later and you do it all on the browser. Unless you can access the browser here and finish everything. On Microsoft Edge, already Claude plugin is there." | The cloud session cannot reach his Edge. Every browser and laptop item is kept in `docs/OWNER-LATER.md` for a local session; cloud sessions add to it instead of asking. Same day: "Don't write steps. Just keep those points... I'm not gonna go manually and follow your steps. Only when there is a step that requires a password or a payment, I will interfere. Otherwise, you can do the whole thing." The file lists points only; Claude does them in Edge; the owner steps in for passwords and payments. |
| DJAI-246 | (10 Nov 2026) **No RunPod top-up now:** "it's not needed. I opened it. There's $13 there. It's not needed now. Once they finish, I will refill." Keeps the US$24 total and US$6 per run of DJAI-239. | The first fine-tune runs spend inside the about US$13 balance: the runner's floor is max(0, balance - 24) until his refill, then raised so that total spend stays within US$24. |
| DJAI-247 | (10 Nov 2026) **sonobolt.ae for the UAE, sonobolt.com for everyone else:** "people who are accessing the website from UAE will get the .ae", for speed ("it's much faster") and SEO ("When the domain is .ae ... it pops faster up than just .com"). Supersedes the plan in docs/DEPLOY-FIRST.md row 10 that sonobolt.ae only redirects to sonobolt.com. | Claude's advice, not yet his decision: the domain does not change speed (the site is served from Cloudflare's UAE locations and the app from Azure UAE North under either name); .ae is a real UAE search signal. Google advises against redirecting by visitor IP (its crawler mostly comes from the US and would not see the .ae pages), so the proposal is: the marketing site on both domains, sonobolt.ae marked as the UAE version (hreflang en-AE and ar-AE, each domain its own canonical, .com as x-default), a one-line "UAE? sonobolt.ae" link instead of a forced redirect, the app on one host. Needs the .ae name servers at Tasjeel first. |
| DJAI-248 | (10 Nov 2026) **One Stripe account: QuotesDone's.** "use the same one for [QuotesDone]. That's my trade license account, so we use it the same. I don't want to create another account. We can mention on the invoice it's partner company with [QuotesDone], or it's the same family anyway." Also, on sonobolt.ae: "I have both domains. They are in tasjeel.ae." | Already so in code: payments use the QuotesDone account with the statement suffix SONOBOLT (statement "QUOTESDONE* SONOBOLT"); invoices name the seller Quotesdone Technologies with "Sonobolt, a service of Quotesdone Technologies" (invoices.py). The QuotesDone webhook on the same account is never touched by stripe-setup (tested). For .ae nothing is needed from him now: the local session changes sonobolt.ae's name servers at Tasjeel to Cloudflare (he signs in) and carries out the DJAI-247 plan. |
| DJAI-249 | (10 Nov 2026) **Sonobolt invoices look like Sonobolt's own formal documents:** "make sure that those invoices are having like a format, like a template with our logo, letterhead, like formalities... It should become different when it's shared with the customer than what I have with my company quotesdone". | In progress on branch claude/invoice-letterhead-20261110: a letterhead invoice (logo, header, From/Billed-to, formal bilingual footer naming Quotesdone Technologies as the seller); Stripe's hosted payment page branded "Sonobolt" per order (Checkout branding_settings). Stripe's own emails carry the account's QuotesDone branding, so customers get only Sonobolt's emails. The Tasjeel name-server change waits for the local session (his signed-in Edge tab is on his PC; this cloud session cannot reach it). |

## Required update workflow

1. Before acting on a new instruction, amend/add stable IDs and explicit supersessions; preserve earlier evidence.
2. Name affected IDs, exact source head/owned files and smallest concrete acceptance outcome. Reconcile new requests with old contracts before coding.
3. Update source status separately from actual guarded run/head/attempt + independent receipt and listening acceptance. Otherwise state **not yet verified**.
4. Preserve fixed batch denominator, source/edition identities, every attempt/refusal/route and export proof. Workflow success alone is not musical acceptance.
5. Next: DJAI-016/018/019/043 actual case17 word crossmatch, then DJAI-022/023/024 third-chorus outro/reference contract. Lexical matching does not establish chorus identity or authorize cues. Track DJAI-044/045 as distinct work.
6. Publish ledger with source changes, check documentation whitespace, and report remaining unverified IDs before handoff/closure. Apply DJAI-036 before any merge.


### Complete reference coverage with visible missing labels

DJAI-047: the complete30-order reference index preserves missing labelled
sources as explicit ASR-only inputs. Never rename repeated Verse labels to
Chorus without evidence, import another edition's timestamps, skip an earlier
main vocal merely because a later Verse is easier to match, or treat a third
published Chorus as the final Chorus. The user's after-third-chorus cut policy
remains distinct from lyric-reference coverage and actual boundary verification.


### Earliest main vocal and per-recording metric evidence

DJAI-047: main-entry selection must support first Chorus and PreChorus rather
than unconditionally skipping to Verse1. Selection precedes grid/donor fitting;
unresolved preceding main material stays a refusal. All source Intro labels
remain separate contextual candidates, not automatically proved speech.
DJAI beat-grid requirements: the per-order source producer preserves official
decoder hypotheses and raw logits. Four-state spacing is an inferred grid,
never independent proof that the music has four beats per bar.


### Source-aware recovery before accepting a lyric cue

DJAI-047: labelled references must be cross-matched to actual words decoded
from the uploaded recording. Unrelated ASR output or an unresolved first main
section cannot become a cue just because later material matches. Bounded
shifted-context probes preserve the original full ASR and their own native
source offsets; they do not replace the original transcript or certify a
musical start merely by completing transcription.


### Reference tokenization must not manufacture or discard a real lyric onset

DJAI-047: when a published full line and the uploaded recording differ only
in word boundaries, an explicitly sourced whole-line alternative may preserve
the observed onset. Require exact joined characters, retained raw timing and
later ordered full-line support. Keep original and revised reference versions
distinct, replay the original failure, and connect a resolved match to actual
rendering before reporting progress in prepared-song capability.


### Repair known failed evidence before repeating an entire batch

DJAI-047: retain correct source-bound section evidence and target the missing
opening context. Recovery must preserve the independently selected chorus
and the original full transcript; completing ASR alone is not a cue pass.


### Repeated lyrics must stay inside the selected musical occurrence

DJAI-047: a later repeat of the same words cannot extend a selected chorus.
The outro proposer and renderer must use the same source-bound section window,
and a corrected proposal must pass the actual consumer before costly rendering.


### Match the observed first words without requiring an entire flawless ASR line

DJAI-047: an explicit exact opening prefix may locate an observed first word
only when it belongs uniquely to that source line and at least two later
canonical complete lines support the order. Word-boundary aliases retain exact
whole-line letters. Reconstruct original full/context evidence and preserve
the selected chorus before any real render; do not synthesize ASR proof.


DJAI-047 correction: a sung word can cross a bar line. Select the bar containing
the observed vocal-word START, preserve its complete original interval and
audio, and record the crossing. Do not reject solely because that word ends
in the following bar; retain the independent grid qualification and source
evidence. A lyric section start and a sustained edit-entry decision remain
distinct, so this correction does not admit an isolated opening tag.



### Actual-recording crossmatching and bounded outro assembly evidence

DJAI-018/019/043/047: the user's Genius correction remains the source of the
section-identification method: credible published labels, then actual-recording
word alignment. Source520dd544 adds a separate three-line acoustic diagnostic for
an opening missed by the existing voice gate. Actual run38854044333 is pending;
guided alignment does not become unprompted recognition or an accepted cue.

DJAI-012/022/023/024/025: case26 run38852400615 passed69 controls and real lyric
entry/cut-consumer checks, but refused assembly. Its donor and source final bar
missed the unchanged3% compatibility limit; its cut also overlaps the following
chorus's estimated vocal pickup. The correction under review chooses the donor
jointly with that final bar. An explicit optional tail-release policy may remove
only a measured later-context pickup after the selected chorus's complete last
matched word and100ms tail allowance, with a supported quiet interval. This is
an implementation proposal for the requested end transition, not a new user
instruction or a universal safety claim. It must record the exact modified range
and cannot claim the old unedited-body-through-cut invariant for that range.
Default body/vocal unity stays unchanged. Missing quiet evidence refuses the edit.
Actual render, source-preservation checks outside the declared transition and
independent review remain required. No listening acceptance is claimed.

DJAI-035/036/037: selected-native run38853246913 at35627fc passed9 controls,
24 selected content checks, seven fresh normalized PCM comparisons and a real
waveform probe identical to the old whole-archive result. The independent receipt
is .runtime/selected-grid-actual-independent/ACTUAL-REVIEW.json. Only selected
members were transferred/verified. The source branches remain draft and unmerged;
new heads require their own green applicable CI and integration evidence.


DJAI-018/019/035/047 update: acoustic pilot38854044333 passed12 controls and input
admission but stopped at model installation before inference. The next attempt
adds one officially observed public download host while retaining exact asset
hashes, performs a safe CPU loader/synthetic check before audio transfer, and
records installation diagnostics. This dependency failure is not evidence for or
against vocal-alignment quality. Model output and a production cue remain unverified.


DJAI-018/019/043/047 clarification: retain the user's Genius method: credible
published section labels followed by actual-recording word crossmatching.
Missing or clip-edge-biased ASR times do not invalidate a labelled reference.
Preserve source labels, repeated occurrence order and uploaded-edition timing
separately. Acoustic alignment remains a diagnostic until its own gates pass.

DJAI-015/018/019 implementation clarification: the labelled-entry adapter's
containing-word-bar convention is not universal musical authority over the
existing pickup-capable renderer. A genuine source pickup can occupy bar8
before the counted entry, with no gap or extra intro bar. The case05 replay
keeps that existing RMS/grid route; it does not change labelled-entry defaults,
waive the acoustic refusal or claim an independently verified musical downbeat.

DJAI-022/024/035/036 update: the16 recovered historical full-song candidates
are recorded with their refusals/advisories and producer identity. They are
separate from after-third-chorus edits and current-head acceptance. The next
one-case current-source replay reuses both saved clocks and the old successful
terminal_endpoint profile. Source-only publication or green controls cannot
substitute for fresh exported audio, independent verification or listening.


DJAI-035/036 verification correction: run38858161847 stopped at97P/1F before
audio admission. Repair the historical test's fixture epoch while preserving
the immutable compatibility contract and rejection of changed current source.
Do not treat that failed run as an audio judgment, remove a failing control,
or grant current-head acceptance from the earlier source-only review. The
same bounded existing-pickup workflow must pass fresh controls and actual
export/readback/independent verification on its successor head.


DJAI-015/024/025/026/035/036 update:749ddfe0 has fresh98-control and actual05
construction evidence plus Linux/Windows source CI. Its protected pickup and
uniform master reproduce the old candidate; the outro loudness advisory still
fails. Do not call that file fully accepted or equate peak normalization with
perceived loudness. Preserve original dynamics and separate any future generated
outro level correction from the song body and final uniform master.

DJAI-016/022/035/036/046 implementation trial: case01 reuses a different genuine
saved clock as its explicit ending input, leaving the failed report unchanged.
The existing regular-bar guard remains in force. Fresh actual reference/body/
EOF/peak checks must establish the result; a regular retained clock alone is
not musical phase truth or a successful edit. This is a one-case recovery proof
before any generic clock-candidate selection, not a song-specific product rule.


DJAI-021/044/046 progress boundary: a reusable spectral waveform diagnostic
is proposed for the saved preparation export, using explicit source/output
clocks, aligned measured source stems and an offline zoomable display. Source
inspection alone is not delivery. Fresh cloud controls, complete saved-input
readbacks and browser evidence are required. This does not resolve beat/key/
chorus accuracy, automatic attachment analysis, canonical editing integration
or the requested stronger-than-Rekordbox benchmark. The existing partial
analysis must remain labelled partial. No vendor-parity claim is granted.


DJAI-021/044/046 actual update:0dde692b/run38890415917 has106 passing controls
and a real offline spectral waveform export with source/output clocks and
aligned source-stem activity. Viewer/browser source and file preservation were
independently audited. This is experimental export integration, not canonical
attachment analysis, superior rhythm recognition or vendor parity. Scope of
browser interaction checks is retained in the actual receipt.

DJAI-025/026 implementation trial: explicit generated-outro-copy gain leaves
the song body and saved vocals unchanged before the single uniform master.
Independent reference reconstructs the scaled copy rather than trusting it.
The five fixed diagnostic levels record headroom and advisories; they do not
define a universal loudness target or compression rule. Source-only component
review is accepted; fresh cloud controls/audio comparison remain necessary.
The12dB cap and trial values are engineering choices, not user-specified levels
or asserted music-production standards.


DJAI-025/026/035/036 verification update: the first112-control gain pilot was
111 pass/1 fixture failure before media. Correct only the synthetic test's owned
JSON rewrite; preserve production exclusive writes, negative verification and
all source/peak/reference guards. Failed receipt remains evidence. Fresh exact
successor CI/controls/actual audio are required; source review is not clearance.


DJAI-025/026/035/036: actual285 gain comparison passed112 controls and all five
engineering renders, with original-body preservation, one uniform master and
peak ceiling. Only the+6dB generated-bed case passed outro M/S advisory, at a
4.5dB whole-song attenuation cost. Do not auto-select it or call it expert
acceptance. No dynamics processing was used and the source song was not remixed.

DJAI-016/022/035/036/046: case04 tries a different existing source-bound clock
under unchanged runtime tolerances; the prior refusal remains evidence. Short
opening viewer mapping must prove actual saved source PCM independently. This
is a limited recovery/diagnostic trial, not a universal cue/grid or product fix.


DJAI-015/024/025/026 automatic short-opening correction: use the existing
bounded measured final-bar prefix choice when the recording has less than one
intro bar before its cue. Preserve song body/identity and existing stem rhythm;
do not boost the entire intro to repair a drop into a quiet source opening.
No customer tuning field, invented pickup, new kick or blanket body processing.
Require unchanged3LU actual saved WAV/MP3 seam measurements and existing peak,
sample/reference/frame/source guards. Source review is not actual acceptance;
verify on the failing track and another genuine short opening before promotion.
