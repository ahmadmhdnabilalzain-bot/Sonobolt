# Stage 2: genre change, two expert agents, simulated mixer

22 December 2026. A plan to decide from, for DJAI-303, DJAI-474 and DJAI-475. Nothing here is built.

**How to read it.** `[n]` marks a fact from a source in section 8. Those pages were read by research helpers on
22 December 2026; no tool was installed, run or heard. "Code:" marks a fact read in this repository. "Judgement:" and
every number without a mark are our own proposal, to be measured. Order stays as recorded: intros, then mixes, then genre
change, streaming last (DJAI-465, DJAI-474).

## 0. The decision in short

| Question | Answer (judgement) |
|---|---|
| Can the engine turn a pop song into another genre by code? | Yes for some songs: clear vocal, steady tempo, 4/4, a tempo within reach. Not for every song or every genre, so the engine offers only what passes a gate. |
| How is it made? | The producer's way: keep the vocal, put it on a new tempo grid, write new drums, bass, chords and arrangement, mix, master. No text-to-music model makes the song. |
| Who decides? | Agents choose among options. Code does every time, level and sample, and every pass or fail. |
| First genre | Afro house (a preset exists and it is a four-on-the-floor kick), then Afrobeats. |
| Cost per finished version | About USD 0.40 to 0.90, unmeasured (section 5). |
| Not realistic at launch | Parity with rekordbox or FL Studio as tools, any song to any genre, live-sounding oud or log drum without new samples, scratching like a turntablist. |

## 1. Genre change

### 1.1 How producers do it

| Step | What the sources say | What the engine does |
|---|---|---|
| Stems | Split, then check tempo and key by ear; separation leaves bleed [1] | Existing separation, then quality gates |
| Tempo | Change as little as possible [2]; try half or double time before stretching [1] | Candidate list of ratio 1, ½ and 2 per target |
| Stretch limit | Sources disagree: up to 10 % usually fine [3], under about 20 BPM generally safe [2], about 30 % is bad [4] | Gate in 1.3; test by ear and judge |
| Direction | Speeding up usually sounds better than slowing down [2][3] | Scored as a preference |
| Pitch | A semitone or two usually survives [1][3] | Default 0: move the chords to the vocal [1] |
| Chords | Many progressions fit one melody; keep some continuity [3] | Three candidates, checked against the melody |
| Arrangement | Build the chorus first, strip back for verses, mute a bar before the chorus [4] | Section templates per genre |
| Vocal mix | Duck the beat around 250 Hz and 3 kHz, reverb on a send, ducked eighth delay [5] | Producer rulebook, levels measured |

No perceptual study behind any stretch or pitch limit was found.

### 1.2 Pipeline

| # | Stage | Reuses (in `src/djai/lean/`) | New |
|---|---|---|---|
| 1 | Separate vocals, drums, bass, rest; refuse a bad vocal stem | `stems_local`, `stem_gates` | Lead and backing vocal split, de-reverb |
| 2 | Beats, key, chords per beat, sections, vocal melody | `analyze`, `grid`, `music/`, `structure/` | Confidence on every item |
| 3 | Gate: which genres, at which tempo, with reasons | `mashup` limits as a starting point | `remix/feasibility.py` |
| 4 | Plan: tempo, progression, instruments, sections | `reason/` style rule tables | `remix/plan.py`, producer agent |
| 5 | Warp the vocal to the new grid, bar by bar, formants kept | `one_tempo`, `stretch.rubberband` (code: no formant option today) | Time map from source downbeats |
| 6 | Write drums, bass, percussion, chords, fills | `generative/compose/`, `leadsheet.from_music_analysis`, `gridlock`, `sounds`, `fills`, `fx` | Genre presets and kits |
| 7 | Mix: vocal chain, ducking, sends, transitions | `daw/` | Sidechain and pitch devices |
| 8 | Master, encode, check, judge, fix, report | `mastering`, `file_check`, `ears/`, `ear_audit` | `remix/checks.py`, `remix/judge.py` |

Every stage takes and returns the project file (section 3.2), so any stage can be rerun alone and inspected.
Songs with quarter-tone (maqam) melodies or free tempo: judgement is to offer percussion-led versions with a drone, or
nothing, because the composer and chord tools work in twelve equal semitones.

### 1.3 The gate

`ratio` is the new vocal speed divided by the old, after choosing 1, ½ or 2.

| Check | Offer | Audition (judge must pass it) | Do not offer |
|---|---|---|---|
| Stretch `abs(ratio - 1)` | up to 10 % | 10 to 15 % | over 15 % (policy already in `docs/REMIX-RESEARCH.md`) |
| Vocal pitch shift | 0 to 1 semitone | 2 | 3 or more |
| Meter and tempo | 4/4, steady after `one_tempo` | mild drift | 3/4, 6/8, rubato |
| Vocal stem | passes `stem_gates` | borderline | fails |
| Key and chords | two readers agree | disagree: simplest harmony | no key: drums and bass only |

Example: a 120 BPM pop song reaches Afro house (ratio 1.0) and Afrobeats at 110 (-8 %). A 90 BPM song reaches dembow at
90 to 100 but not Afro house at 118 (+31 %).

### 1.4 Genre presets: starting points, not canon

Sixteen steps of one 4/4 bar, counted 1 to 16.

| Genre | BPM | Kick | Snare, rim or clap | Hats, shaker, percussion | Bass | Instruments, habits |
|---|---|---|---|---|---|---|
| Afrobeats | 95–115 [6][7] | 1,8,11 [8] | rim 4,7,12,15 | shaker all 16, hat 3,7,11,15, conga 3,6,10,14 [8] | Round, bouncy, on chord roots [8] | Guitar, keys, shekere, talking drum; 8-bar blocks, short intro [7][8] |
| Amapiano | 108–115 [9][10] | 1,5,9,13 soft [11] | side stick 5,8,11,13 | shaker all 16, open hat 3,7,11,15 [11] | Tuned log drum, syncopated, with slides; e.g. 1,12,15 then 3,8,11,14 [9][11] | Rhodes, jazz chords, whistles [9]; add or remove every 4–8 bars [13] |
| Afro house | 118–122 usual, 110–125 [14] | 1,5,7,9,13 [15] | none in [15] | hat 3,4,7,11,12,15, tambourine 1,3,7,9,11,15, bongo 3,6,11,14 | Sub bass, long notes [14][15] | Deep chords, hand percussion [14] |
| Reggaeton (dembow) | 85–100 [16][17] | 1,5,9,13 [16] | 4,7,12,15 [16] | hat 1,5,9,13, shaker sixteenths [16] | Short tuned 808 with the kicks [17] | Verses stripped, full chorus [17] |
| Khaleeji | 90–115, ballads 70–85 [18, weak] | low drum (dum) 1,4,9,12 [19][20] | tak 7,15 [19][20] | claps and a busier mirwas part [18][20] | Judgement: follow the dum | Mirwas, tabl, duff, claps, oud, violin [18] |
| Maqsum (Arabic) | 70–140 (code: `genre_rules.json`) | dum 1,9 [21][22] | tak 3,7,13 [21][22] | darbuka, riq | Judgement: follow the dum | Baladi is dum 1,3,9, tak 7,13 [20][22] |

* Afrobeats sources disagree badly on the kick (`1,7,13`, `1,4,7,9,12,15`, `1,4,9,12`) [6][7][12]. Several drum sources are
  tool vendors.
* No reliable notation was found for bandari (a southern Iranian 6/8 style); the one for Adani is a single hobby page
  [20]. Both need a percussionist or reference recordings before they are offered.
* Code: the composer has `house`, `tech_house`, `boom_bap`, `pop_dance`, `amapiano`, `afro_house`, `arabic_pop`; no
  afrobeats, dembow or khaleeji. It maps "afro" to afro house while `genre.py` maps it to afrobeats: fix first.

## 2. Building blocks

All run on Linux without a screen unless said. "Yes" means the stated licence permits commercial use; training-data
exposure of learned models is a lawyer's point. GPL lets us run a tool on our own servers; shipping it to others brings
source duties. AGPL reaches hosted services.

### 2.1 Analysis

| Tool | Does | Code licence | Weights | Commercial | Last activity | Compute | Verdict |
|---|---|---|---|---|---|---|---|
| own `music/chords.py` | chords, key | ours | none | yes | in repo | CPU | Baseline |
| lv-chordia [23] | large-vocabulary chords | MIT | in MIT package, data unstated | yes | 2026-07 | CPU | Benchmark first |
| BTC [24] | transformer chords | MIT | in repo; audio from online services | yes, data risk | 2020-05 | CPU | Second opinion |
| libkeyfinder [25] | key | GPL-3 | none | yes | 2024-07 | CPU | Second key reader |
| beat_this [26] | beats, downbeats | MIT | MIT | yes, data risk | 2026-05 | CPU | Already used |
| allin1 [27] | labelled sections | MIT | MIT | yes, data not verified | 2023-10 | GPU helps | Try against `structure/`; stale install |
| basic-pitch [28] | notes | Apache-2.0 | in repo | yes | 2025-11 | CPU, Python ≤3.11 | For note transcription |
| torchcrepe [29] | single-voice pitch | MIT | in repo | yes, data risk | 2025-05 | CPU | Compare with current pYIN |

### 2.2 Instruments, effects, stretching, mastering

| Tool | Does | Licence | Commercial | Last release | Verdict |
|---|---|---|---|---|---|
| own `compose/synth`, `kit`, `daw/`, `mastering` | synths, one-shots, mixer, limiter | ours | yes | in repo | Base |
| sfizz [30] | SFZ sampler | BSD-2 | yes | date not verified | Use for multisamples |
| FluidSynth [31] | SoundFont player | LGPL-2.1, fonts separate | yes | 2.6.4 | Use if needed |
| Surge XT [32] | full synthesiser | GPL-3, patch terms not verified | yes | 1.4.0 | Trial headless |
| Pedalboard [33] | plugin host, effects | GPL-3 | yes, server side | 2026-10 | Use |
| DawDreamer [34] | plugin graph, automation | GPL-3 | yes, server side | 2026-08 | Only if Pedalboard falls short |
| FFmpeg filters [35] | effects, encode | LGPL-2.1+ (GPL parts optional) | yes | 2026-11 | Already used |
| Matchering [36] | match a reference master | GPL-3 | yes, rights to references needed | 2022-10 | Not now |
| Rubber Band [37] | stretch, pitch, formants | GPL-2+ or paid (£590 to £9,320 once, ex VAT) | yes | 4.0.0 | Keep; decide on paid licence before shipping binaries |
| python-stretch (Signalsmith) [38] | stretch, pitch | MIT | yes | 2025-02 | Compare on our vocals |

All CPU. All can run headless by design; none was tried here.

**Samples.** VSCO 2 CE, VCSL and FreePats world percussion are CC0 [39][40][41]; darbuka and frame drum in them are
reported second-hand. Freesound is licensed per file (take CC0 only) and its API needs an agreement for commercial use
[42]. Our library holds 1,222 CC0 files (code). **No CC0 oud set and no amapiano log drum pack was found**: synthesise the
log drum, and record or commission the Gulf and Arabic sounds.

### 2.3 Generative audio (optional texture only)

| Model | Code | Weights | Commercial | Last activity | Compute | Verdict |
|---|---|---|---|---|---|---|
| ACE-Step 1.5 [43] | MIT | MIT | yes; data claim unaudited | 2026 | GPU, under 4 GB claimed for base | Trial for percussion beds |
| Stable Audio 3 [44] | MIT | Stability Community | yes under USD 1M a year, with registration | 2026-10 | GPU | Trial for loops and effects |
| Google Lyria [45] | hosted | hosted | music terms not verified | current | USD 0.04 to 0.10 a clip or song | Not needed |

**Excluded as non-commercial:** madmom's model files, S-KEY weights, Essentia's MTG models, SongFormer (needs MuQ
weights), MusicGen weights, DeepAFx. **Also set aside:** Essentia code (AGPL unless licensed), RMVPE (weights' origin
unclear), ElevenLabs Music (use restrictions). DJAI-302 (our own music model) stays on hold.

## 3. The two agents

| | DJ agent (mixes) | Producer and engineer agent (intros, genre change, sound) |
|---|---|---|
| Decides | Order, pairs, where and how to join, which technique, when to scratch or loop | Genre tempo, progression, groove variant, instruments, arrangement, which fix to try |
| Never does | Set a time in seconds, a gain in dB or write audio | The same |
| Model | Anthropic API (DJAI-474); cheap tier for lookups, strong tier for planning | The same |

### 3.1 Split between model and code

| Model (chooses from a list, with a reason) | Code (computes and can veto) |
|---|---|
| Which offered genre version and tempo | Grid, stretch map, pitch, gate |
| One of N progressions, grooves, kits | Every note time, swing, velocity range |
| Energy per section, drops, breaks, fills | Gain staging, EQ cuts, ducking depth, loudness, peaks |
| Which failed check to fix first, and how | Synthesis, rendering, mastering, pass or fail |

Every song must still get a result: if the agent fails, times out or hits its cost cap, the rule-based plan renders
(as in DJAI-437, with the reason in the report).

### 3.2 Project format (`djai.project/1`)

One JSON file per version, the engine's DAW session. Positions are `bar.beat.tick` (code: `TICKS_PER_BEAT` exists); only
the engine turns them into seconds. Code: `daw.Arrangement` has no save or load today, so this is new.

```json
{"schema": "djai.project/1", "id": "…", "engine": "<commit>", "seed": 7,
 "source": {"sha256": "…", "stems": {"vocals": "sha256:…"}},
 "analysis": {"bpm": 118.0, "key": "A minor", "chords": [{"bar": 1, "chord": "Am", "confidence": 0.8}],
              "sections": [{"name": "chorus", "from": 17, "to": 25}]},
 "target": {"genre": "afro_house", "bpm": 120.0, "tempo_relation": 1, "stretch": 1.017, "semitones": 0},
 "tracks": [{"id": "vox", "role": "lead_vocal", "source": "stem:vocals",
             "chain": [{"device": "eq", "low_cut_hz": 100}], "sends": {"verb": -18}},
            {"id": "kick", "role": "kick", "instrument": {"type": "sample", "ref": "lib:kick/…"}}],
 "patterns": {"ah_kick": {"steps": "x...x.x.x...x...", "velocity": [0.9, 1.0]}},
 "sections": [{"name": "drop", "from": 17, "bars": 8, "energy": 0.9, "play": {"kick": "ah_kick"}}],
 "clips": [{"track": "vox", "at": "17.1.0", "source_bars": [17, 25], "warp": "downbeats"}],
 "automation": [{"target": "kick.filter.cutoff_hz", "points": [["15.1.0", 200], ["17.1.0", 20000]]}],
 "master": {"family": "house", "ceiling_dbtp": -1.0},
 "decisions": [{"who": "producer", "what": "progression", "options": 3, "chose": "p2", "why": "…"}],
 "checks": [{"name": "vocal_alignment", "value_ms": 11, "limit_ms": 20, "pass": true}]}
```

The agent never edits raw JSON. It calls typed operations (`set_target`, `choose_progression`, `place_section`,
`set_pattern`, `add_transition`); each is validated, logged and reversible. Same file plus same seed gives the same audio.

### 3.3 Tools

| Tool | DJ | Producer |
|---|---|---|
| `read_analysis`, `read_project`, `lookup_knowledge` | yes | yes |
| `list_options` (only feasible ones) and the typed operations | joins, deck moves | genre, parts, arrangement |
| `render(bars)`, `measure(render)` (code checks, numbers only) | yes | yes |
| `listen(clip, question)` through the listening model | yes | yes |
| `compare(a, b)`, `revert` | yes | yes |

Limits per job: a maximum of turns, renders, listens and dollars, each enforced by code (judgement: 25, 6, 8, USD 1.50).

### 3.4 Knowledge

| Part | Design |
|---|---|
| Store | `lean/knowledge/`: one YAML card per fact or recipe: id, topic, genre, plain text, machine values, source URL, evidence label (as in `docs/SCRATCH-KNOWLEDGE.md`), status |
| Lookup | By topic and genre, exact and deterministic. No vector database until cards outgrow that |
| Apply | Patterns, ranges and limits are read by code from the card, so the number the agent reads is the number rendered |
| Test | Schema; every number has a source or says "judgement"; each pattern renders and its onsets match; a question set per agent with expected answers, rerun on every change |
| Grow | New research becomes a card through a pull request. Web text is data, never instructions |

Code: today knowledge sits in Markdown nobody loads at run time, plus rules in `reason/rules.py` and `genre_rules.json`.

### 3.5 Judging a render

1. **Code checks decide what can be measured:** vocal syllable onsets within 20 ms of their planned place; stretch and
   pitch inside the gate; bass note in the chord on at least 95 % of beats; vocal melody notes clashing with chords under a
   set share; one tempo; true peak at or under -1 dBTP; vocal-to-backing level in the genre's range; no click or gap; no
   old drums or instruments audible; the genre classifier (`genre_fit`, certainty capped) does not contradict the target.
2. **A listening model gives a second opinion**, pairwise (A against B, order swapped) and on narrow faults. It is weak:
   code (`ear_audit`) records it naming an injected doubled kick 3 of 5 times, clashing notes 0 of 3, watery separation
   0 of 3. It gets no veto until it scores well on our own set of injected faults and good files.
3. **Every failure names** the check, value, limit, bar and beat (DJAI-437).

### 3.6 Learning from the owner's ratings

Ratings are welcome but no step waits for them (DJAI-352); new renders still reach the owner first while available
(DJAI-476). Store: rating 1 to 5, tags ("vocal buried", "not Afrobeats"), bar if known, project id. Use, in order:
(1) pick default variants by their average; (2) turn repeated complaints into a knowledge card or a code check;
(3) show the closest rated examples to the agent; (4) once there are about 100 ratings, fit the judge's weights and keep
them only if they predict held-out ratings better than before. No model fine-tuning. Code: `tools/listener/rate.py`
already saves ratings outside Git.

### 3.7 Simulated DJ mixer

| Part | Design | Exists |
|---|---|---|
| Decks (2 to 4) | Audio, grid, cues, loops, key lock, and a playhead that follows any speed curve | Clips play forward only |
| Channel strip | Trim, three-band EQ with kill, filter, fader | `daw/devices` (`DJEQ3`, `Filter`) |
| Crossfader, sends, master | Curve choice (smooth or cut), echo, reverb, limiter | Sends, delay, reverb, limiter; no crossfader |
| Moves | Automation lanes in the project file, all on the beat grid | `daw/automation`, `daw/engineer` |

**Scratching needs:** reading the record at any speed and direction with a resampler that follows the speed, sound that
fades as the record stops, a fader that opens in about a millisecond, start and brake times of a real motor, the record
starting before the fader opens (about 51 ms in one small study), and a sample chosen from the song's own stem. Code:
`scratch.py` already does most of this signal work from `docs/SCRATCH-KNOWLEDGE.md`; missing are the deck around it and a
way to place it in a mix. Scratching stays off (DJAI-438, DJAI-155) until its own tests pass.

## 4. Order of work

New code goes in `lean/remix/`, `lean/agents/`, `lean/knowledge/` and `lean/daw/deck.py`: one job per module, data in
and data out as typed records, a JSON report and log per stage, a command line that reruns any one stage from the project
file, tests with synthetic audio.

| M | Milestone | Passes when (measured) | The owner can hear |
|---|---|---|---|
| 0 | Project format and knowledge cards | Save, load, render twice: identical audio; pattern onsets within 5 ms of the card | 8-bar grooves of each genre preset |
| 1 | Simulated mixer and DJ agent (belongs to mixes) | Joins: beats within 10 ms, never two full basslines, agent never worse than the rule chooser on code checks, preferred in 60 % of 20 judged pairs | Same pairs mixed by rules and by the agent |
| 2 | Chord, key and section bench | On 30 test songs with known truth (our own composed songs plus openly annotated sets whose terms allow testing): key 85 %, major or minor chords 70 % of time | Song with a click and a plain pad playing the detected chords |
| 3 | Gate and vocal warp | 30 song and genre cases give the expected offer and reason; onsets within 20 ms | The vocal alone at each offered tempo |
| 4 | First full genre change, rules only (Afro house) | All section 3.5 code checks pass on at least 8 of 10 songs; the rest name why | Ten whole songs |
| 5 | Producer agent | 100 % valid projects, within cost cap, no new check failures, preferred over M4 in 65 % of 20 judged pairs (only once the judge is calibrated) | Rules version against agent version |
| 6 | Afrobeats, dembow, amapiano, then khaleeji and maqsum with new samples | M4 checks per genre; classifier agrees; sample licences on file | Same song in each genre |
| 7 | Product: offers with reasons, progress, report, price cap, privacy and rights text | End to end on 20 uploads; no silent failure; cost measured | The web flow |
| 8 | Scratching | Own tests; judged against plain versions | Scratch demos |

### Risks

| Risk | Effect | Answer |
|---|---|---|
| Vocal stem bleeds or sounds watery | Old band audible under the new one | Gate, lead-vocal split, de-reverb, offer fewer genres |
| Wrong chords or key | Sour bass | Two readers, confidence, simple harmony, melody clash check |
| Stretch and formants | Unnatural voice | Gate, formant option, compare two stretchers |
| Thin or "library" sound | Not release quality | Better samples, commissioned percussion, reference measurements per genre |
| Weak listening model | Bad render passes | Code checks carry the verdict; calibrate on faults |
| Model or price change | Behaviour or margin shifts | Pinned versions, knowledge and checks outside the model, rule fallback |
| Licences | A block at launch | A licence file per tool and sample; stem weights are already flagged in `stems_local.py` |

### Today and not today

* **Realistic:** automatic, good-sounding club versions of well-behaved songs in four-on-the-floor and dembow styles;
  honest refusals; repeatable renders; agents that plan and correct against measurements.
* **Not realistic yet:** matching a skilled human producer's taste; live-sounding solo instruments; log drum slides and
  Gulf percussion without new material; ballads and free-time singing; judging fine faults by model; rekordbox or FL
  Studio breadth. We build the functions our automation uses, not their interfaces.

## 5. Running cost per finished version (estimate, unmeasured)

Method: published prices times assumed use, for a 4-minute song. Not a quote.

| Item | Assumption | USD |
|---|---|---|
| Stems on a rented GPU | 90 to 180 s at 0.27 to 0.89 an hour [46] (code: 87 s measured for an older recipe) | 0.01–0.05 |
| Analysis, renders, mastering | CPU minutes | 0.02–0.05 |
| Agent | 60k tokens in, 10k out, mid tier at 2 and 10 per million to top tier at 4 and 20 [47] | 0.22–0.44 |
| Listening | 6 listens, each about 10k in and 2k out; audio is 32 tokens a second [48]; 1.5 and 7.5 per million [45] to 3 and 15 (`ear_audit.py`); audio assumed billed as input | 0.18–0.36 |
| **Total** | | **about 0.45–0.90** |

Retries or several genres multiply the model lines; stems and analysis are reused. Not counted: idle GPU time, storage,
failed jobs, sample purchases. Separation on CPU is far too slow (code: about 30 min per audio minute).

## 6. Questions for the owner

1. **Who may use genre change at launch:** anyone, or only people who declare they hold or have cleared the rights?
2. **First genres:** is Afro house then Afrobeats right, or must a Gulf or Arabic style be in the first release?
3. **Sounds:** may we pay a percussionist and an oud player to record sets we own, and up to what amount?
4. **Money and data:** what is the highest running cost per version, and may customer audio go to the Anthropic and
   Google APIs (named in the privacy text)?
5. **Timing:** may milestones 0 and 2 run alongside intros and mixes, or does all of genre change wait?

## 7. For a lawyer (not legal advice)

A genre change keeps the recorded voice, the melody and the words and adds new material. Judgement: treat it as a
derivative work that can need permission from both the song's owners and the recording's owners, and a user's upload does
not give us that permission. Ask: what the service may do under UAE law and in buyers' countries; private DJ use against
publishing; terms, warranties and takedown; platform matching and claims; sending audio and lyrics to outside models;
training-data exposure of the learned tools; GPL duties if software is ever handed to customers; sample licence records.

## 8. Sources

Opened by the research helpers unless marked (s) for seen in a search result or a listing only.

1. https://mubert.com/blog/ai-remix-stems-tempo-key-what-you-can-post
2. https://online.berklee.edu/takenote/so-you-want-to-remix/
3. https://www.soundonsound.com/techniques/remix-business-part-3
4. https://www.soundonsound.com/techniques/remix-business-part-2
5. https://www.sageaudio.com/articles/how-to-mix-vocals-into-a-beat
6. https://veena.studio/make/afrobeats-drum-pattern
7. https://tiger-sounds.com/how-to-make-an-afrobeat-beat/
8. https://www.trackslab.com/how-to-make-an-afrobeats-beat/
9. https://articles.roland.com/?p=67237
10. https://splice.com/blog/?p=34710
11. https://veena.studio/make/amapiano-log-drum
12. https://www.makebeat.ai/afrobeat-maker (s)
13. https://www.native-instruments.com/blogs/blog/amapiano-music
14. https://www.native-instruments.com/blogs/blog/afro-house-production-101
15. https://www.attackmagazine.com/technique/beat-dissected/deep-afro-house/
16. https://www.musicradar.com/news/beat-building-how-to-produce-a-reggaeton-beat
17. https://violetrecording.com/how-to-make-reggaeton-beats/
18. https://www.melodigging.com/genre/khaleeji
19. https://sites.ualberta.ca/~michaelf/Theory/Durub%20chart%20rev%202009.pdf
20. https://www.babayagamusic.com/Music/oriental-dance-rhythm-diagrams-and-descriptions.htm
21. https://ftp.maqamworld.com/en/iqaa/maqsum.php
22. https://en.wikipedia.org/wiki/Maqsoum
23. https://pypi.org/project/lv-chordia/
24. https://github.com/jayg996/BTC-ISMIR19
25. https://github.com/mixxxdj/libkeyfinder
26. https://github.com/CPJKU/beat_this
27. https://github.com/mir-aidj/all-in-one
28. https://github.com/spotify/basic-pitch
29. https://github.com/maxrmorrison/torchcrepe
30. https://github.com/sfztools/sfizz
31. https://github.com/FluidSynth/fluidsynth
32. https://surge-synth-team.org/surge-xt/changelog/
33. https://pypi.org/project/pedalboard/
34. https://pypi.org/project/dawdreamer/
35. https://ffmpeg.org/legal.html
36. https://pypi.org/project/matchering/
37. https://breakfastquay.com/technology/license.html
38. https://pypi.org/project/python-stretch/
39. https://github.com/sgossner/VSCO-2-CE
40. https://github.com/sgossner/VCSL
41. https://github.com/freepats/world-percussion
42. https://freesound.org/help/tos_api/
43. https://huggingface.co/ACE-Music/Ace-Step1.5
44. https://huggingface.co/stabilityai/stable-audio-3-medium and https://stability.ai/community-license-agreement
45. https://aistudio.google.com/docs/pricing
46. https://www.runpod.io/pricing
47. https://platform.claude.com/docs/en/about-claude/pricing
48. https://ai.google.dev/gemini-api/docs/audio
