# Scratch transitions: research, rules and design

Written 9 Nov 2026 for DJAI-226 ("we really need to work out the scratches so that it gives the mix more energy"). The hands
and the sound of a record are in `docs/SCRATCH-KNOWLEDGE.md` (5 Nov) and `src/djai/lean/scratch.py`; this document is about
the *transition*: where a scratch goes in a join, what it is made of, how loud, what happens underneath, how often, and which
genres take it. Section 5 is the design that `src/djai/lean/scratch_join.py` builds, behind `DJAI_SCRATCH_JOINS=1`.

**Nobody has listened.** The critic's numbers in section 7 are a check, not a verdict: the owner's ear decides (his 9.4 "pass"
join was "horrible" to him).

Evidence labels as in the knowledge doc: **P** practitioner teaching, **F** forum (one DJ's say), **I** interview,
**V** vendor blog or product page, **M** measured, **D** my own derivation. "Snippet" = only a search summary was readable.

## 1. What the sources agree on (and how little that is)

No source gives a number for where, how loud, how long or how often a transition scratch goes. No measurement or
crowd-response study exists. Everything below is practitioner opinion, mostly forums, and it is consistent on five points:

1. **The next song lands on the one of a phrase boundary**, the scratch sits immediately before it and is released on a
   downbeat; never released on an upbeat (P [NI], [DDJT-H]; F [VDJ-72494]). One variant drops one beat early, "on the four",
   when the incoming vocal starts before the bar (P [DDJT-H]).
2. **Short.** "One or two beats can be enough" (V [DS]); hip-hop transitions as a whole run 4-8 beats (F [DJTT-HH]).
3. **Rare.** Not on every transition, not the same idea twice (V [DS]); one forum DJ does "tricky" scratching about once
   every five tracks, another a subtle baby on most transitions (F [DJTT-Q]). Our own measurement of recorded sets: 0.28
   scratch passages a minute in long play, 1.72 in 3Style routines (M [TS]).
4. **Not over lyrics people sing.** Avoid busy choruses and important lyrics (V [DS]); scratching over sung vocals distracts a
   singalong crowd (F [SER-223763]); dropped randomly over vocals it sounds like rehearsal left in (F [DJTT-Q]).
5. **Not louder than the track, bass cut.** "Don't scratch too loud" (F [DJTT-Q]); cutting the lows of the scratch is the most
   repeated EQ move, for a crisper cut and no low-end clash (F, V; no frequency given anywhere [SND]); cut the playing track's
   lows right after the release (F [VDJ-72494]).

When it adds energy: short, locked to the beat, tied to the music, followed by a drop that restores the energy (F
[DJTT-Q], [SER-223763]). When it annoys: off the beat, too loud, too often, over vocals, or for a crowd that doesn't care
(F [VDJ-141495]); "record your mix and listen back, you will probably scratch less" (F [DJTT-Q]).

## 2. Placement, as rules

| Rule | Source | Strength |
|---|---|---|
| The phrase ends on the switch's downbeat; its last frame is the frame before the one | 1.1; DJAI-058 | P, owner rule |
| Notes on the 16th grid (8th grid at 110 BPM and over); the hand moves 51 ms before its note | [H11] via knowledge doc 2 | M (4 DJs) |
| Length: 1 bar (3 beats of technique, a released forward on beat 4); 2 beats when a bar is over 2.7 s | [DS], [TS] p90 | P + M |
| The last beat is a released forward, shut on the one | knowledge doc 5, [H11] | M (1 DJ) |
| Material: the incoming song's word onset first (a tease of what's coming), else its drum hit, else the outgoing song's | [DS], [VCL] snippet, [RB] | P/F |
| Never a sample library: only the songs' own stems (scratch.choose_sample) | owner, licences [SND] | owner |
| Only from a stem clean enough to solo (stemcheck warn levels) | knowledge doc 3 | project |
| Not where the energy falls (the next song is quieter) | [DS] "a scratch announces" | P |
| Never on two joins running; at most 0.28 a minute | [DS], [DJTT-Q], [TS] | P + M |
| Never the same technique twice running | [DS] | P |
| Replaces the join's riser: one effect per join | [DS] "don't add one just because it feels empty" | P, D |

## 3. What happens underneath

Sources say the outgoing track is usually cut or echoed out around a scratch (F/P, section 4 of the placement notes) and that
the lows of the playing track come down. They give no number. What the build does:

* The bed's **mids (250 Hz-5 kHz) duck 6 dB** under the phrase, **10 dB** when the outgoing voice is still singing there
  (within 20 dB of its own loud moments). Chosen. The kick's low end and the hats stay: something for the hands to sit on.
* The duck eases in over 10 ms and holds to the one, back within 2 ms, so the incoming downbeat lands at full level.
  (A 10 ms ease-out came first. The beats critic read a flam at the downbeat both with it and without it, so the flam on
  those joins is not the duck's.)
* The scratch is **high-passed at 200 Hz** (2nd order). Chosen, as `transition_fx`'s old scratch finish.
* **Level: `fills.place_fill`, the leveller every join effect uses**: a floor 6 dB under the music, raised until it stands
  +5 dB over the groove the listener has been hearing (the same window one and two bars back) in its best band, capped
  under dominant. A drum hit is raised at most 6 dB (to the music's own level): the leveller judges the last beat, which on
  a hit is a short released forward, and without the limit it pushed two stabs up 8-19 dB until the critic said they burst
  out. The same limit on words left every word scratch inaudible to the critic, so words keep the leveller's own 20 dB.
  Three hand-set tries before it disagreed with the fx critic: matched to the bed in the full band
  (barely audible, +2 dB, 09 -> 36), in the duck band at 0 dB (barely audible, +3 dB) and at +3 dB (too loud on 20 -> 01,
  where the tempo cut's filter sweep thins the bed). "Not louder than the track" is the only practitioner guidance.
* The echo-out on the outgoing song's last bar stays where the chooser's shape has one; the riser goes.

## 4. Genres and tempo

| Family | Rule | Evidence |
|---|---|---|
| Hip-hop, rap, R&B, open format | Allowed; the natural home | I/P: A-Trak lists scratching transitions as club style ([DJC]); open-format teaching uses scratch-ins to bridge tempo and genre jumps ([DJR] snippet) |
| House, EDM, pop at 110+ BPM | Allowed, half time (8ths), short: chirp, baby or a stab of a hit | F only: much harder at fast tempos; cut kicks/snares in, echo-scratch a vocal, no solos ([DJTT-NH]) |
| Techno, trance, ballads | Not targeted. Nothing stops it except the falling-energy rule | none; one unverified forum view says EDM doesn't scratch |
| Reggaeton, Afro | Allowed as hip-hop-adjacent | **no source either way** |
| Arabic pop, rai, Khaleeji, mahraganat | Allowed, sparingly; the owner's ear decides | **no source**: a scratch scene exists in Dubai, Beirut, Morocco ([TN], [BRT], [DSK]) but nothing documents it in Arabic pop or wedding sets |

Technique by tempo (D: no source maps techniques to tempo):

| Sample | Under 110 BPM | 110 BPM and over |
|---|---|---|
| Word onset | chirp, transformer, 1-click flare, baby | chirp, baby, in 8ths |
| Drum hit | stab, chirp, forward | stab, chirp |

The first that isn't the last one used. `DJAI_SCRATCH_STYLE=<technique>` forces one, for demos.

## 5. Design (what `scratch_join.py` does)

1. **Plan, before the decks are mixed** (`plan`). Per join: skip bridges and songs with no track directory; read the
   join's energy rule (`transition_fx._join_rule`: rise, level, drop or cut); ask `scratch.scratch_decision` (drop, spacing,
   consecutive joins, sample availability); set the technique by tempo. `without_risers` takes a scratched join's riser off.
2. **The sample** (`song_choice`): `scratch.choose_sample` on the song's vocal stem (one onset, 20 dB attack, 0.1-0.8 s
   body, centre 500-4250 Hz, Whisper timings only), else its drum stem; refused if `stemcheck` says the stem leaks.
3. **The sound** (`phrase_audio`): the sample pressed into a groove with surface noise (2-6 kHz, the KTH wear band, 36 dB
   under the sample's loudest 100 ms, also a second either side so a stroke past the sample still hisses); read by
   `scratch.render`: minimum-jerk hand strokes, motor rise for released records (the platter's inertia), fader on the grid
   with silent turns, cartridge velocity and RIAA, 20 Hz-17 kHz. Then the 200 Hz low cut and a gentle tanh saturation
   (drive 1.6, peak-normalised): a hot mixer channel.
4. **Place, after every deck and riser is in** (`place`): the handover's downbeat (`handovers[].handover_s`) and the
   tempo of the global bar there, then `scratch_over`.
5. **`scratch_over(st, one, bar_n, bpm, technique, choice, riser_levels, between, *, beats=4, duck_db=6, seed=0)`**: the
   phrase's last frame on the frame before `one`, the bed ducked, the scratch levelled and added. It reads only the buffer,
   its rate and the event list, so a generated bridge can put a scratch over its own beat. It reports as `transition_fx`
   type `scratch` and an `echo_out_and_riser` event, so `ears.fxcheck` and the transition judge's `scratch_shape` find it
   where they find every join effect. Refusals are `scratch_refused` events.
6. **Flag off**: `mix.render.scratch_joins_on` is false, `scratch_join` is never imported, and a test makes every scratch
   function fail to prove none runs. The flag-off sound is pinned by `test_lean_golden`.

Chosen numbers, each the owner's ear can overrule: duck 6/10 dB and its band, the -6 dB floor under place_fill, low cut 200 Hz, noise -36 dB,
drive 1.6, the 110 BPM half-time line, the singing threshold -20 dB.

## 6. What only the owner can settle

1. Level: is "loudest 100 ms equal to the bed's" right, or should the scratch sit over or under the snare?
2. The duck: should the outgoing song drop out entirely under the scratch (the forum pattern), not only its mids?
3. Tease the incoming song's word, or hand over on the outgoing song's last word?
4. Arabic pop and wedding sets: does a scratch belong there at all?
5. The vinyl noise and saturation: audible, too much, or missing?
6. Half time at house tempo: right, or should it stay in 16ths?
7. How often: one every 3-4 minutes (our measured long-play rate), or more for his crowd?

## 7. Demo joins and the critic

Two-song `cli mix` renders on the local test songs (`work/tracks`, MVSEP stems), the flag on, a technique forced per join
with `DJAI_SCRATCH_STYLE` so that five styles are heard; plus one 3-song mix where the rule chose everything. Audio is not in
Git. "Join" is the transition judge's rating of the whole join (mostly the two songs); "fx" is `ears.fxcheck` on the last
beat before the one.

| Join | Genre | Style, BPM | Sample | Join | fx | scratch_shape (study range 3.8-10.9 strokes/s) |
|---|---|---|---|---|---|---|
| 09 -> 36 | hip-hop | chirp, 95 | 36's word | 9.0 pass (9.0 without the scratch) | barely audible, +3.0 dB | 4.6/s, 200 st/s |
| 20 -> 36 | rap, hip-hop | 1-click flare, 98 | 36's word | 6.7 revise (harmony 5.0) | +5.9 dB, fine | 3.0/s: under |
| 17 -> 39 | R&B | stab, 83, 2 beats | 39's drum hit | 8.0 pass | +6.9 dB, fine | not read |
| 13 -> 04 | pop/EDM, house | stab, 120 | 04's drum hit | 8.6 pass | inaudible (last beat silent) | not read |
| 20 -> 01 | Tunisian rap, rai | transformer, 98, tempo cut | 01's word | 5.0 revise (tempo cut, harmony 4.0) | too loud (0.31) | not read |
| 08 -> 19 | rai, Arabic pop | chirp in 8ths, 116 | 19's word | 6.6 revise (melody clash) | +7.6 dB, fine | not read |
| 21 -> 14 | Afrobeats | baby, 100, cut into 120 | 14's word | 6.7 revise (rhythm 2.8) | barely audible, +2.7 dB | 11.7/s: over |
| 19 -> 29 | Arabic pop, reggaeton | baby in 8ths, 118 | 29's word | 7.3 revise (balance, energy) | too loud (0.42) | 12.1/s: over |
| 20 -> 09 -> 36 mix, 5:12 | rap, hip-hop | rule: chirp on 20 -> 09; 09 -> 36 refused, too soon | 09's word | 5.6 revise; 8.8 pass | +9.0 dB | 6.1/s |

What the numbers say: the joins the critic marks down are marked down for the songs (harmony, the tempo cut), and the
no-scratch control of 09 -> 36 rates the same 9.0 with the same flam at the one, so the scratch costs that join nothing
measurable. The fx check disagrees with itself across styles because it hears only the released last beat. Open-fader
baby reads over the study's stroke rate, as the knowledge doc predicted. Of 40 test songs, 11 give a sample the stem gate
passes (8 words, 3 hits); every electronic song but one refuses (vocals or melody leaking into the drum stem). Two of the
first planned joins (36 -> 20, 39 -> 17) were refused because the energy falls there, which is the rule doing its job.
Nobody has listened.

## 8. Sources

Placement and timing:
- [NI] Native Instruments, DJ transitions: https://www.native-instruments.com/blogs/blog/dj-transitions
- [DDJT-H] Digital DJ Tips, drop-mix like a hip-hop DJ: https://www.digitaldjtips.com/dropmix-like-a-pro-hip-hop-dj/
- [DS] DJ.Studio, DJ scratching for beginners: https://dj.studio/blog/dj-scratching-for-beginners
- [DJTT-Q] DJ TechTools forum, scratching question: https://forum.djtechtools.com/t/scratching-question/61145
- [DJTT-HH] DJ TechTools forum, hip-hop without scratching: https://forum.djtechtools.com/t/hip-hop-without-scratching/60807
- [DJTT-NH] DJ TechTools forum, scratching in non-hip-hop genres: https://forum.djtechtools.com/t/scratching-in-non-hip-hop-genres/57931
- [VDJ-72494] VirtualDJ forum, scratching over the first drum beat: https://virtualdj.com/forums/72494/Music_discussion/Scratching_over_the_first_drum_beat.html
- [VDJ-141495] VirtualDJ forum, crossfader: https://virtualdj.com/forums/141495/Music_discussion/crossfader.html
- [SER-223763] Serato forum: https://serato.com/forum/discussion/223763
- [VCL] virtualclubbinglife (snippet only): https://www.virtualclubbinglife.com/?p=208527
- [RB] r/Beatmatch comment via snapshot, scratching a word from the outgoing last bar: https://reddit.sentinel-team.org/posts/1pniw20/snapshots/2025-12-16T06%3A11%3A26.356956Z
- [DJC] DJcity, A-Trak on club DJs: https://news.djcity.com/a-trak-pays-tribute-to-club-djs-while-at-coachella/

Sound, level and EQ:
- [SND] collected in the research notes: DJ TechTools forum (level), VirtualDJ forum (lows after release), Violet Recording on
  crossfader curves https://violetrecording.com/how-to-use-a-crossfader/, Serato Scratch Banks
  https://support.serato.com/hc/en-us/articles/360002234676-Using-Scratch-Banks-with-Serato-DJ-Pro, Engine DJ removing its
  scratch effects https://support.enginedj.com/support/solutions/articles/69000828904, the "Ahh/Fresh" sample's clearance
  history https://thehustle.co/why-nobody-got-paid-for-one-of-the-most-sampled-sounds-in-hip-hop. No source gives a dB or Hz.

Genre and region:
- [DJR] Digital DJ Tips open-format course page (snippet only): https://1.digitaldjtips.com/ofsm-sale
- [TN] The National, a Dubai scratch DJ who plays weddings: https://thenationalnews.com/uae/the-nine-year-old-dubai-dj-on-track-to-be-a-global-star-1.1220517
- [BRT] Beiruting, Lebanon's first Red Bull 3Style final: https://www.beiruting.com/news/8955/dj-beats-wins-lebanon’s-1st-red-bull-3-style-national-final
- [DSK] Dima Top Magazine, DJ Skull interview: https://dimatopmagazine.com/moexcellence-en/dj-skull-scratcher-interview/
- [MAH] Mahraganat: https://en.wikipedia.org/wiki/Mahraganat

Our own:
- [H11], [TS] and the rest: `docs/SCRATCH-KNOWLEDGE.md` section 11; `docs/TRANSITION-STUDY.md` section 6.

Research notes behind this (three researchers, about 120 pages tried, many 403s) stayed outside Git.
