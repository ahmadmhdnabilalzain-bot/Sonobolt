# How producers judge a song transition

This is the knowledge base behind the DJAI transition critic. For 13 principles it records what a senior producer or DJ judges where two songs meet, and what software can measure of it. Pros mostly judge pairing, structure, harmonic and bass conflict, vocal overlap, and whether a change lands after a setup. A critic can measure alignment, overlap, band energy, loudness steps and concurrent vocals, and can report structural evidence of intent. It cannot report whether the transition worked on a listener.

**The limit.** Almost all measured numbers here are EDM in 4/4. We found no study that relates measured transition features to listener ratings, though the searches were not exhaustive. Any threshold taken from this file into `src/djai/lean/ears/standards.json` is provisional until a new rating study calibrates it. Every score built on these numbers is a heuristic, never a probability. Where a grid or key model does not apply, the critic should say "unsupported". No measured transition data exists here for pop, Arabic or Latin sets ([Raveform](https://transactions.ismir.net/articles/288)).

**Evidence labels.**

- *measured*: counted or tested on real data or listeners, usually not on a DJ overlap. The context follows.
- *standard*: a published standard or recommended practice.
- *rule of thumb*: practitioner, engineer or vendor opinion, or a paper's design choice. *Ours* marks a band the research notes blended from cited data, which nobody published.
- *my arithmetic*: derived in the research notes from a cited number.

"Snippet" or "abstract" means the full text was not read. Practitioner pages came through a summarizing fetch tool, so re-check wording before relying on it.

## 1. Phrase alignment

**What a pro judges:** Whether both songs are at the same structural point, so elements arrive and leave together. The failure is the wrong event at the wrong moment even with matched beats: two full drops stacked, or a blend running past its phrase ([Violet Recording](https://violetrecording.com/how-to-phrase-mix/)). Selectors over drifting live drums treat phrase mixing as one option ([Pioneer DJ](https://blog.pioneerdj.com/?p=6295)).

**Measurable, and how:** Downbeat and bar grid per track, a phrase grid from novelty peaks, and the offset in beats between each major event (bass swap, drop, vocal entry) and a shared 4, 8, 16 or 32-bar line. Off by 1 to 2 beats is a timing fault; on the beat but off the phrase is a structure fault. Judge the alignment achieved, leaving the choice of cue alone. Change points stay unverified candidates, never chorus or verse labels.

**Typical range and evidence:**

- Transition lengths peak every 32 beats (measured; 1,557 mixes, 20,765 transitions, 127 BPM average, mostly House and Trance, weak on Techno; [Kim 2020](https://arxiv.org/pdf/2008.10267)).
- Same-track cue agreement between DJs: 23.6% identical, 40.4% within 4 beats, 73.6% within 32, 86.2% within 64 (measured; same data; [Kim 2020](https://arxiv.org/pdf/2008.10267)).
- Commonest gap between cues is 16 bars, then 8 (measured; 21,461 cues from 4 DJs, 4/4 at constant tempo; [CUE-DETR](https://arxiv.org/html/2407.06823v1)).
- Phrases of 8, 16 or 32 bars (rule of thumb; [Violet Recording](https://violetrecording.com/how-to-phrase-mix/)), or usually 4 or 8 (rule of thumb; [Digital DJ Tips](https://www.digitaldjtips.com/rock-the-dancefloor/five-basic-dj-transitions/)).
- Human boundary annotators differ by about 9 s SD (measured; cited by [Kim 2020](https://ar5iv.labs.arxiv.org/html/2008.10267)), so scoring a join against one timestamp under about 10 s exceeds human agreement (rule of thumb, ours).

**Can't be measured:** Whether an off-phrase entry was a deliberate surprise, or what the listener expected. No source measures a listener penalty for being off-phrase. Non-4/4, irregular or free-tempo material gets "phrase grid unsupported".

**Used in the judge as:** phrase; beat-level offsets also feed rhythm.

## 2. Harmonic fit and musical movement between songs

**What a pro judges:** How the music moves from one song into the next. Key matters only where melody, bassline or vocals are present at the mix point; a drum-only transition has no key to clash ([Digital DJ Tips](https://www.digitaldjtips.com/the-ultimate-guide-to-keymixing-for-djs/)). The Camelot wheel gives a shortlist, and phrasing, tempo, vocals and basslines decide ([Mixed In Key](https://mixedinkey.com/?p=7073)). A bass swap does not cure a clash, because harmonics still overlap ([DJ TechTools](https://djtechtools.com/2012/03/11/eq-critical-dj-techniques-theory/)). Register counts: two parts in a similar range at equal level fight, and engineers fix that with an octave or different notes ([Owsinski](https://bobbyowsinskiblog.com/arrangement-rules/), [Houghton](https://www.soundonsound.com/techniques/how-achieve-better-separation-your-mixes)). Feel counts too: Teki Latex pairs tracks sharing energy or intent across eras ([Attack](https://www.attackmagazine.com/features/long-read/gourmet-blends-teki-latexs-dj-manifesto/)).

**Measurable, and how:** Effective key after tempo and key-lock state, never file tags. Chroma or key estimate per bar inside the overlap, weighted by each deck's tonal energy after EQ. Duration of concurrent tonal material as the risk multiplier. Roughness from actual partials, reported separately for low-mids and mids so register shows. Camelot distance as a secondary descriptor with estimator uncertainty stated. Our proposal, untested: the per-bar chroma sequence across the join as a description of chord movement. Percussive or noisy material gives weak key estimates, so report that instead of forcing a label.

**Typical range and evidence:**

- Safe moves: same number, one up or down, or the other letter. Energy Boost is +2 and -5 is advanced (rule of thumb, vendor; [Mixed In Key](https://mixedinkey.com/workflows/change-energy-with-camelot-wheel/)).
- One Camelot step is 7 semitones, so +2 is +2 semitones, -5 and +7 are both +1 semitone, and -3 is +3. 8A to 3A is A minor to B-flat minor (my arithmetic; positions from [Mixed In Key](https://mixedinkey.com/?p=7073)).
- An unlocked speed change of 5.95% moves pitch one semitone, so matching labels can clash after a 6% change (my arithmetic; effect noted by [Mixed In Key](https://mixedinkey.com/?p=7073)).
- 2.5% of 24,202 played tracks were transposed, 94.3% of those by one semitone (measured; House and Trance, and the alignment filter probably understates this; [Kim 2020](https://arxiv.org/pdf/2008.10267)).
- Key steps between adjacent tracks were not significantly different from other orderings (measured; 114 EDM sets, 2-minute excerpts, so selection and not the overlap; [Kell](https://archives.ismir.net/ismir2013/paper/000210.pdf)).
- Key clash drew 0% of curator complaints (measured; 4 curators, 48 pairs; not a free test, because the system already optimized chroma distance; [Bittner](https://archives.ismir.net/ismir2017/paper/000086.pdf)).
- Across +/-6 semitone shifts in 1/8 semitone steps, roughness from a few partials predicted the shifts rated most consonant and pleasant (measured; DJ-style mixes, trained listeners only, abstract level, statistics not read; [Gebhardt](https://repositorio.inesctec.pt/handle/123456789/3896)). This is the most directly applicable study.
- Maximum dissonance sits at about a quarter of the critical band (measured; simple tones, abstract; [Plomp and Levelt](https://www.mpi.nl/publications/item66382/tonal-consonance-and-critical-bandwidth)). That is near 25 Hz separation below 500 Hz and 41 Hz at 1 kHz, so an interval is rougher low than high (my arithmetic). This supports filtered-low transitions in mechanism only.
- Over 250 subjects: only harmonic-spectrum preference tracked consonance preference (measured; abstract; [McDermott](https://pmc.ncbi.nlm.nih.gov/articles/PMC2885564)). Roughness alone is incomplete.

**Can't be measured:** Whether a clash reads as intended tension, how familiar a vocal is, and whether a change feels like a lift. There is no numeric dissonance threshold, no maximum overlap per Camelot distance, no controlled evidence that wheel-adjacent keys rate higher, and nothing in these notes on chord-by-chord movement across a join. That last gap sits on the owner's main concern. Key logic has also been questioned outside the major and minor framework ([Vande Veire](https://link.springer.com/content/pdf/10.1186/s13636-018-0134-8.pdf)). A key penalty should not be a hard failure.

**Used in the judge as:** harmony (`clash`, `stacked_clash`, `harmony_gap_db`); `notes_shared` is reported, not rated; sense (harmony thread).

## 3. Energy arc

**What a pro judges:** Small steps by default, large moves only with a reason, and tension and release in place of a flat plateau ([Digital DJ Tips](https://www.digitaldjtips.com/the-ultimate-guide-to-mixing-house-music/)). BPM does not set energy ([Digital DJ Tips](https://www.digitaldjtips.com/how-to-change-tempo-dj-sets/)).

**Measurable, and how:** A smoothed proxy from short-term loudness, spectral flux, onset density, low-band energy and vocal presence, compared before, during and after, to catch a sag in the overlap or a step at its end. Do not claim to compute Mixed In Key Energy Level. A large step is a finding; pair it with evidence of a setup before calling it a fault.

**Typical range and evidence:**

- Scale of 1 to 10 by an undisclosed method: 5 to 7 is called too abrupt, 5 to 6 acceptable, and a level 4 break then 6 an effective pause (rule of thumb, vendor; [Mixed In Key](https://mixedinkey.com/harmonic-mixing-guide/sorting-playlists-by-energy-level/)). Not computable from audio.
- Real mixes hold fairly constant energy through the transition, while synthesized crossfades dip in the middle (measured, qualitative; 5,040 mixes; untested on listeners; [Kim 2022](https://mac.kaist.ac.kr/pubs/KimYangNam-dafx2022.pdf)).

**Can't be measured:** Crowd response, time of night, lineup slot, or the brief. A whole-set arc needs the whole set. No source measures what a dip or jump does to dancers, and the 1 to 10 scale has no independent validation.

**Used in the judge as:** energy.

## 4. Frequency masking per band

**What a pro judges:** One bass at a time, the closest thing to a universal rule. A new bassline needs most of the outgoing low cut, while incoming mids and highs often need little change. A vocal against busy mids calls for some instrumental mid cut. Full-frequency house mixing with no swap is a legitimate style ([DJ TechTools](https://djtechtools.com/2012/03/11/eq-critical-dj-techniques-theory/)).

**Measurable, and how:** Short-term energy per band for each deck and the sum, time with both lows above a floor, the swap moment against a bar line, and partial-loudness loss of each track's main element (needs stems and inherits separation error). Score each direction separately, because masking spreads upward. From a finished mix alone, low-band doubling shows but deck attribution stays uncertain. The floor and band edges are calibration parameters. Judge the audible result, not whether a swap occurred.

**Typical range and evidence:**

- ERB is about 30 Hz at 50 Hz, 36 at 100, 133 at 1 kHz (my arithmetic; formula via [DAGA 2015](https://pub.dega-akustik.de/DAGA_2015/data/articles/000054.pdf), snippet). Two full bass lines at 40 to 100 Hz share about 1 to 2 ERBs (my arithmetic). This is the strongest case for a hard penalty, though no experiment tests two-bass overlap.
- Instruments at or below 10% masked-to-unmasked ratio were hard to identify (measured; abstract; [Aichinger](https://aes.org/publications/elibrary-page/?id=15811)).
- Problem masking was treated as outliers above the 95th percentile in experienced engineers' mixes, so zero masking is not the goal (measured; abstract; [Wichern](https://www.aes.org/e-lib/browse.cfm?elib=18450)).
- Multitrack habits, examples and not limits: bass depth 40 to 80 Hz, duck bass 2 to 3 dB per kick, cut mud at 200 to 400 Hz, presence or harshness at 3 to 6 kHz (rule of thumb; [Senior](https://www.soundonsound.com/techniques/mixing-bass)).
- Band edges: sub below 60, bass 60 to 200, low-mid 200 to 500, mid 500 to 3k, presence 3 to 6k, air above about 10k (rule of thumb, ours).

**Can't be measured:** What the listener attends to, whether overlap is intended texture, or how the room translates. DJ sources give no Hz or dB figures. Kim 2020 has no EQ findings, and nobody we read published how often or how deeply DJs cut bass.

**Used in the judge as:** balance.

## 5. Groove compatibility

**What a pro judges:** Whether two rhythmic feels sit together, whether kicks read as one event, and whether the grid drifts. Each song's own microtiming is not a fault.

**Measurable, and how:** A beat-offset trajectory across the overlap, not a BPM difference. Offset between the two tracks' kick and snare onsets, not deviation from a metronome. Strong-on-weak alignment, which lowered ratings in [Ishizaki](https://zenodo.org/records/1418231/files/IshizakiHT09.pdf). Slow sounds have wide perceived beats, so onset alignment differs from perceived alignment ([Danielsen 2019](https://jyx.jyu.fi/bitstream/handle/123456789/63979/where%20is%20the%20beataccepted.pdf?sequence=1)).

**Typical range and evidence:**

- Drift at 128 BPM, 469 ms beat (my arithmetic):

| BPM error | Drift per beat | Reaches 6 ms | Reaches 20 ms | Reaches 40 ms |
|---|---|---|---|---|
| 0.02 | 0.07 ms | 82 beats | 273 beats | 546 beats |
| 0.1 | 0.37 ms | 16 beats | 55 beats | 109 beats |
| 0.5 | 1.83 ms | 3 beats | 11 beats | 22 beats |

- Kick alignment: under about 10 ms one event; 10 to 25 ms thickened; 25 to 40 ms flam risk; 40 ms or more two events (rule of thumb, ours; validate by listening).
- Its inputs, all measured, none on two kicks at dance level: about 6 ms displacement JND (solo tones, snippet; [Friberg and Sundberg](https://www.speech.kth.se/music/publications/thesisaf/sammfa2nd.htm)); about 20 ms pure tones and 30 ms piano ([PMC review](https://pmc.ncbi.nlm.nih.gov/articles/PMC6561579)); fast-attack pairs at 40 ms or more segregating (abstract; [Danielsen 2026](https://ouci.dntb.gov.ua/works/4N2Q3JV4)).
- Quantised and original timing rated equal on groove, with irritation rising at +40% expansion for experts and +80% for others (measured; swing and funk; [Senn](https://pmc.ncbi.nlm.nih.gov/articles/PMC5050221)).
- Bass and kick asynchronies of about 20 to 30 ms or more occur in funk, so that range is style dependent (snippet; [Danielsen](https://jyx.jyu.fi/bitstreams/53a562c9-bfc9-45bd-8d30-9bfe30447ec3/download)).

**Can't be measured:** Groove as felt. Performance parameters explained only about 47% of rating variance for simple melodies ([Madison and Sioros](https://pmc.ncbi.nlm.nih.gov/articles/PMC4137755)). No study covers BPM mismatch detection in beatmatched music. A swung track over a straight one conflicting is an inference only.

**Used in the judge as:** rhythm (`groove_with`, `flam_ms`); sense (groove thread).

## 6. Instrumental-on-instrumental density and clutter

**What a pro judges:** One track clearly dominant at every moment ([Digital DJ Tips](https://www.digitaldjtips.com/the-ultimate-guide-to-mixing-house-music/)). Instrumental over instrumental is fine until melodies or basslines compete. Styles differ: progressive stacks layers for minutes, while dubstep stays uncluttered ([Pioneer DJ](https://blog.pioneerdj.com/?p=6295)).

**Measurable, and how:** Active stems above a floor, distinct rhythmic layers, onset density, per-band occupancy, and two sources doing one job (double bass, double lead; role labels are classifier estimates). Dominance as the level or salience gap over time, flagging long stretches of near-equal level with both tracks full.

**Typical range and evidence:**

- Usually at most four elements, three often works, five very rarely; parts sharing a rhythm count as one (rule of thumb; song arrangement; [Owsinski](https://bobbyowsinskiblog.com/arrangement-rules/)). Taken literally this fails every overlap of two full masters, so use it as a pressure signal that rewards bass swaps and dropped parts.
- Density can help: event density weights of 0.51 and 0.38 on groove (measured; 30 non-musicians, monophonic melody over a beat; [Madison and Sioros](https://pmc.ncbi.nlm.nih.gov/articles/PMC4137755)).
- No verified source gives a bar limit for instrumental over instrumental.

**Can't be measured:** Perceived clutter. We found no validated metric and no perceptual study of two complete masters playing together. Exciting or messy depends on genre and intent.

**Used in the judge as:** density.

## 7. Tempo-change perception

**What a pro judges:** Whether a track sounds off its own tempo, how fast the change happens, and whether pitch or key-lock quality suffers. Pros meet in the middle, move slowly, then return to true tempo ([Morse](https://www.digitaldjtips.com/7-insider-tips-making-exciting-tempo-changes-djing/)).

**Measurable, and how:** Tempo curve per deck, rate of change in BPM per second, each deck's offset from original tempo when the source is known, stretch ratio from the engine log, key-lock state, and smeared transients. Report tempo and pitch together, because they are coupled.

**Typical range and evidence:**

- Tracks moved from their own original tempo: 86.1% under 5%, 94.5% under 10%, 98.6% under 20% (measured; one track against its own original and not the next track; House and Trance; [Kim 2020](https://arxiv.org/pdf/2008.10267)). Prior: under 5% ordinary, 5 to 10% uncommon, over 10% needs a stated reason (rule of thumb, ours). Rare does not mean bad.
- Mean discomfort factor 1.227 speeding up and 0.852 slowing, with peaks at 1.10 and 0.90. Inside 0.90 to 1.10, 15.42% (SOLA) and 11.31% (SoundTouch) already reported discomfort (measured; 96 subjects, popular songs, a ramp on one song alone; [Ishizaki](https://zenodo.org/records/1418231/files/IshizakiHT09.pdf)).
- Tempo JND about 6% for one interval, 3% for six, best about 1.5% (measured; snippet; [Drake and Botte](https://link.springer.com/article/10.3758/BF03205262)).
- Within about 5%, or a tighter 2 to 3% (rule of thumb; [Digital DJ Tips](https://www.digitaldjtips.com/questions-far-deviate-original-bpm-mix/)). Drift about 1 BPM every 30 s, or 115 to 85 over about 10 s accepting quality loss (rule of thumb; [Digital DJ Tips](https://www.digitaldjtips.com/how-to-change-tempo-dj-sets/)).
- Half or double time above about 155 BPM ([Morse](https://www.digitaldjtips.com/7-insider-tips-making-exciting-tempo-changes-djing/)). Sources differ on whether it suits dancefloors ([tempo trap](https://www.digitaldjtips.com/how-to-change-tempo-dj-sets/), [half-time guide](https://www.digitaldjtips.com/how-to-mix-using-half-time-and-double-time-bpms/)).

**Can't be measured:** Noticing depends on familiarity with the track. No listener-tested threshold exists by genre, and whether 6% matters more at 175 than at 124 BPM remains an open forum dispute.

**Used in the judge as:** rhythm (`tempo_move_pct`, `tempo_per_bar_pct`); sense (tempo thread). Stretch quality is not judged.

## 8. Vocal treatment

**What a pro judges:** Vocal over vocal is the most commonly named fault, with tolerance set by duration and type. Melodic vocals in compatible keys can work briefly, rap and spoken word almost never blend, and chops are easiest. Let the outgoing vocal finish its phrase ([Mixgraph](https://www.mixgraph.io/learn/vocal-mixing-guide)).

**Measurable, and how:** Vocal activity per deck by separation or detector, concurrent duration in bars, split sung and rapped if a classifier supports it. Vocal onsets and offsets to approximate line ends and flag a mid-line cut. Separation errors can produce false overlap on dense mixes, so state that uncertainty.

**Typical range and evidence:**

- Both vocals audible for 4 or 8 bars is manageable, and for 32 is not. Two rap tracks for 16 bars almost always fail (rule of thumb; vendor, no named practitioner; [Mixgraph](https://www.mixgraph.io/learn/vocal-mixing-guide)).
- Clash defined as at least 2 overlapping vocal measures. The detector prevents 69.3% of clashes and falsely rejects 16.5% of clean crossfades (measured detector performance on a design rule; Drum and Bass; [Vande Veire](https://link.springer.com/content/pdf/10.1186/s13636-018-0134-8.pdf)).
- Vocals sit about 200 Hz to 4 kHz (rule of thumb; [Mixgraph](https://www.mixgraph.io/learn/vocal-mixing-guide)). No verified acapella level or EQ figures exist.

**Can't be measured:** Lyric meaning and whether two lines complement each other. A deliberate double vocal and an accident can look identical to a detector.

**Used in the judge as:** density (`two_vocal_s`, `no_voice_s`); sense (voice thread). Cut-off lines stay with the phrase critic.

## 9. How long

**What a pro judges:** Whether length suits the genre and the open space in the material. A short overlap in a busy arrangement can be right, and a long one over clashing vocals is the fault. Hip-hop, pop, rock and funk often lack long mixable sections, so fades and cuts work better ([Digital DJ Tips](https://www.digitaldjtips.com/the-only-five-dj-transitions-youll-ever-need/)).

**Measurable, and how:** Overlap in bars and seconds, with open space on each side as the input. Use genre figures as priors only when genre is known, and treat genre labels as uncertain.

**Typical range and evidence:**

- Kim 2020 states no median transition length, only the 32-beat peaks; Figure 6 was not read off. It treats 15, 30 and 60 s as about 32, 64 and 128 beats at 127 BPM (measured; [Kim 2020](https://arxiv.org/pdf/2008.10267)). Its 32-beat rule removes very short overlaps, so cuts are probably undercounted.
- Long blend 16 to 32 bars, breakdown swap at least 8 bars of open space (4 too short), echo tail 2 to 4 bars, cut one beat (rule of thumb, vendor; [Mixgraph](https://www.mixgraph.io/learn/dj-transition-techniques)).
- Fade about 10 to 15 s (rule of thumb; [Digital DJ Tips](https://www.digitaldjtips.com/rock-the-dancefloor/five-basic-dj-transitions/)). Bass swap in 8 bars, swapped at bar 4 (rule of thumb; [Digital DJ Tips](https://www.digitaldjtips.com/the-only-five-dj-transitions-youll-ever-need/)).
- House and Drum and Bass at 8 or 16 bars, progressive layers for minutes, no bar count for techno (rule of thumb; [Pioneer DJ](https://blog.pioneerdj.com/?p=6295)).

**Can't be measured:** Whether a length felt right. No listener data ties length to preference.

**Used in the judge as:** phrase (bar count of the join only). Length against genre is not rated.

## 10. Surprise and payoff

**What a pro judges:** Setup and payoff landing on structure, with effects used as events and not habits. Valid surprises include dropping a tune at its hook or cutting to an acapella ([Morse](https://www.digitaldjtips.com/7-insider-tips-making-exciting-tempo-changes-djing/)). Build length should match the payoff ([Mixgraph](https://www.mixgraph.io/learn/dj-transition-techniques)). Style is an input: Teki Latex prizes a handover that is hard to notice ([Attack](https://www.attackmagazine.com/features/long-read/gourmet-blends-teki-latexs-dj-manifesto/)), while EDM practice is showier.

**Measurable, and how:** Proxies only: a change on a phrase or downbeat, a setup before it (loop repetition, rising brightness, falling low band, echo tail), a payoff after it (bass or kick returning on the one), and repeated effect shapes across a mix. Separate "abrupt and landed" (cut on the one, into something recognizable) from "abrupt and unlanded" (off-grid, mid-vocal, no setup).

**Typical range and evidence:**

- Almost no numbers exist. A cut on a shared riff is used once or twice in an EDM set (rule of thumb; [Digital DJ Tips](https://www.digitaldjtips.com/how-to-change-tempo-dj-sets/)).
- Noise risers used every eight bars wear out (rule of thumb, vendor; [Mixgraph](https://www.mixgraph.io/glossary/noise-fx)).

**Can't be measured:** Surprise, meaning, or shared mood. A critic reports structural evidence of intent and must not assert intent. No study covers what makes a transition read as intentional.

**Used in the judge as:** not used. Surprise and payoff are listed as not judged.

## 11. What makes a transition feel random

**What a pro judges:** Mostly pairing and structure, ahead of the fade. Experienced listeners blamed unsuitable pairs and bad cue choice ([Chen](https://arxiv.org/pdf/2110.06525)). A big unprepared step can sound as if another DJ took over ([Mixed In Key](https://mixedinkey.com/harmonic-mixing-guide/sorting-playlists-by-energy-level/)).

**Measurable, and how:** Landing evidence from section 10, like-for-like section types on both sides, step sizes in energy, timbre and tempo, and off-grid or mid-vocal joins. Report pairing and execution separately, because a critic that scores only the fade misses the main complaints.

**Typical range and evidence:**

- Pairs marked abrupt averaged 4.2 in random playlists and 2.4 in sequenced ones (measured; curators, 6 playlists, split on all but 3; [Bittner](https://archives.ismir.net/ismir2017/paper/000086.pdf)).
- Curator marks: Good 64.13%, OK 28.26%, Bad 7.61%. Reasons: beats misaligned 15.22%, mid-vocal 6.52%, contrasting songs 4.34%, not on downbeat 2.17%, awkward points 2.17%, key clash 0% (measured; 48 dance pairs, 4 curators; [Bittner](https://archives.ismir.net/ismir2017/paper/000086.pdf)). Oddity: 15.22% marked for misalignment exceeds 7.61% rated Bad, and the paper does not reconcile them.
- Style selection rated 3.89 vs 2.39, p = 7.25e-5, against ODF match 3.76 vs 3.41, p = 0.151 (measured; 18 Drum and Bass fans, two mix pairs; [Vande Veire](https://link.springer.com/content/pdf/10.1186/s13636-018-0134-8.pdf)).
- Human ranked highest, with no significant gap among GAN, Linear and Rule. For inexperienced listeners, Human was not significantly better than Linear on Preference and Melodious (measured; 136 listeners kept of 188, 8 electronic pairs; the human baseline is one amateur DJ; [Chen](https://arxiv.org/pdf/2110.06525)). A plain linear fade is a strong baseline.

**Can't be measured:** Shared meaning between songs. Experts and novices rate differently, and some pairs failed under every method ([Ishizaki](https://zenodo.org/records/1418231/files/IshizakiHT09.pdf)).

**Used in the judge as:** sense (threads: voice, harmony, tempo, groove, tone colour, and how many break at once).

## 12. Loudness steps and quality loss at a join

**What a pro judges:** Trim set on the loudest usable section, headroom left for overlaps, and two tracks that turn muddy or harsh together even when neither clips alone ([VirtualDJ](https://virtualdj.com/articles/how-to-balance-dj-levels)). Also a thin or dull result, a filter left engaged, and stretch damage.

**Measurable, and how:** Short-term loudness (3 s) for steps and momentary (0.4 s) for spikes, comparing like section types. Peak excursion in the overlap against both neighbours, and true peak. A separate low-band check, because K-weighting reduces sub-bass influence and LUFS can read flat while sub-bass doubles. For quality, third-octave difference, high-frequency rolloff, transient sharpness against the unprocessed source, and stretch ratio from the log.

**Typical range and evidence:**

- A/85 Annex E, dB relative to comfortable: annoyingly loud +10.8, turn down +5.6, louder but acceptable +2.4, softer but acceptable -5.4, turn up -10.2, annoyingly soft -19.1 (measured; mono items, one loudspeaker, very quiet room; [ATSC A/85](https://www.atsc.org/wp-content/uploads/2021/04/A85-2013.pdf)). This pairing is a reconstruction: text extraction misaligned the labels. It agrees with the document's statement that "a gain increase of two to three dB in level is enough" to leave the comfort zone, and with a commentary excerpt for 5.6 dB whose page was not pinned.
- 50% would adjust at +3 LU or -6 LU, 95% at +5 or -8 (measured; abrupt programme changes; slides only; [Lund](https://film-mixing.com/wp-content/uploads/2016/05/tonmeistertagung_2010_ld02.pdf)).
- Annoyance climbs quickly beyond a 4 dB shift (measured; subject count not stated; secondary; [NPR via Radio World](https://www.radioworld.com/news-and-business/npr-labs-studies-streaming-loudness)).
- Comfort zone about 8 LU, for example +3/-5. Short form allows short-term up to +5 LU over target, the closest analogue for an overlap. Two compliant items can still jump (standard; broadcast; [EBU Tech 3343](https://tech.ebu.ch/docs/tech/tech3343.pdf)). Maximum -1 dBTP (standard; [EBU R128](https://tech.ebu.ch/docs/r/r128.pdf)).
- Sustained upward step: under about 1 LU likely unnoticed, 1 to 2.5 audible but fine, 2.5 to 5 rising objection, above 5 to 6 most would act. Scale about 2x for downward (rule of thumb, ours).
- Equal overlap sums about +3 dB if uncorrelated and +6 dB if identical and in phase (my arithmetic).
- Telephone band (313 to 3547 Hz) rated very poor and broadband music highest (measured; snippets; [Moore and Tan](https://labs.sonicfield.org/library/perceived-naturalness-of-spectrally-distorted-speech-and-music)). Centroid predicts brightness only at about r = 0.5 (measured; [Schubert and Wolfe](https://www.phys.unsw.edu.au/jw/reprints/SchubertWolfe06.pdf)).
- Stretch quality rises toward ratio 1, and slowed rates below sped-up. Between 0.8258 and 1.381 the set has only 0.9961, so it says nothing on +/-3% or +/-8% (measured; 42,529 ratings; [Roberts](https://arxiv.org/pdf/2006.00848)).

**Can't be measured:** Playback level, room, and mood; a build into a drop is a wanted rise. Every test above used abrupt changes, not gradual crossfades. Artefact audibility inside a dense overlap is untested. No dB/octave tilt JND or small-ratio stretch limit was found.

**Used in the judge as:** energy (`dip_lu`, `fall_lu`, `rise_lu`, `net_step_lu`, `bulge_lu`). Quality loss has no check: `quality` stays "not judged" and holds the mix under 9.

## 13. Sweeps and FX level

**What a pro judges:** Risers sit below the music, sweep up as the outgoing track ends and drop at the downbeat. Louder reads as a system fault, and heard on every transition they wear out ([Mixgraph](https://www.mixgraph.io/glossary/noise-fx)). Effects should not hide a poor mix ([Mixgraph](https://www.mixgraph.io/learn/dj-transition-techniques)).

**Measurable, and how:** Riser band energy against the mix over time, FX energy below 100 Hz, masking of the 2 to 4 kHz vocal region, whether the sweep ends on a bar or phrase line, tail length in bars, and repetition across a mix.

**Typical range and evidence:**

- No credible dB level exists in any source. Any dB value in the critic is an uncalibrated project choice; measure one from a reference set of professional mixes and label it so.
- Short risers one or two beats, longer builds four to eight bars, high-passed because full-range noise builds up below 100 Hz (rule of thumb; [Violet Recording](https://violetrecording.com/how-to-make-risers-and-sweeps/)). Most risers 4 to 16 bars (rule of thumb, vendor, snippet; [Unison](https://unison.audio/how-to-create-risers/)).

**Can't be measured:** Whether a riser is tasteful or a cliche, or whether it adds tension or covers a weak join.

**Used in the judge as:** not used. The FX critic owns FX level, and no dB evidence exists to rate it.

## Numbers usable as provisional thresholds

All are priors, and most come from outside DJ overlaps.

| Dimension | Check | Value | Label | Source and context |
|---|---|---|---|---|
| phrase | Length grid | Multiples of 32 beats | measured | [Kim 2020](https://arxiv.org/pdf/2008.10267); House, Trance |
| harmony | Unlocked speed | 5.95% = 1 semitone | my arithmetic | [Mixed In Key](https://mixedinkey.com/?p=7073) |
| balance | Double-bass region | 40 to 100 Hz, 1 to 2 ERBs | my arithmetic | [DAGA 2015](https://pub.dega-akustik.de/DAGA_2015/data/articles/000054.pdf) |
| balance | Upward step | 1 / 2.5 / 5 to 6 LU; about 2x downward | rule of thumb, ours | [A/85](https://www.atsc.org/wp-content/uploads/2021/04/A85-2013.pdf), [Lund](https://film-mixing.com/wp-content/uploads/2016/05/tonmeistertagung_2010_ld02.pdf); abrupt broadcast |
| balance | Short excursion | +5 LU short-term | standard | [Tech 3343](https://tech.ebu.ch/docs/tech/tech3343.pdf); analogy |
| rhythm | Kick offset | 10 / 25 / 40 ms | rule of thumb, ours | Section 5; listen first |
| rhythm | Tempo from original | 5% / 10% | measured behavior | [Kim 2020](https://arxiv.org/pdf/2008.10267); not quality |
| rhythm | Discomfort | 0.90 to 1.10 strict; 0.852 to 1.227 average | measured | [Ishizaki](https://zenodo.org/records/1418231/files/IshizakiHT09.pdf); pop, one song alone |
| density | Element pressure | 4 elements | rule of thumb | [Owsinski](https://bobbyowsinskiblog.com/arrangement-rules/); signal only |
| density | Concurrent vocals | 2 measures flag; 4 to 8 bars manageable; 32 fails | rule of thumb | [Vande Veire](https://link.springer.com/content/pdf/10.1186/s13636-018-0134-8.pdf), [Mixgraph](https://www.mixgraph.io/learn/vocal-mixing-guide) |
| sense | Breakdown open space | At least 8 bars | rule of thumb | [Mixgraph](https://www.mixgraph.io/learn/dj-transition-techniques) |

Do not use: Mixed In Key's levels as audio thresholds, any dissonance or riser dB value (none exists), or Dubspot's kick levels.

## Sources and how they were read

**Full text:** [Kim 2020](https://arxiv.org/pdf/2008.10267), [Kim 2022](https://mac.kaist.ac.kr/pubs/KimYangNam-dafx2022.pdf), [Bittner](https://archives.ismir.net/ismir2017/paper/000086.pdf), [Vande Veire](https://link.springer.com/content/pdf/10.1186/s13636-018-0134-8.pdf), [Ishizaki](https://zenodo.org/records/1418231/files/IshizakiHT09.pdf), [Kell](https://archives.ismir.net/ismir2013/paper/000210.pdf), [Zehren 2020](https://arxiv.org/pdf/2007.08411), [Roberts](https://arxiv.org/pdf/2006.00848), Pestana, A/85, R128, Tech 3343, the Senior and Houghton articles, and Owsinski's blog.

**Read, depth not tagged in the notes:** Chen, Raveform, Senn.

**Through a summarizing fetch:** CUE-DETR, Madison and Sioros, and all practitioner pages (Mixed In Key, Digital DJ Tips, DJ TechTools, Pioneer DJ, Mixgraph, Violet Recording, VirtualDJ, Attack). Mixed In Key, Mixgraph, Violet Recording and VirtualDJ sell products or services, and Mixgraph names no practitioner.

**Partial:** Danielsen 2019, Schubert and Wolfe, Lund (slides only, AES paper unread).

**Abstract or snippet only:** Aichinger, Wichern, Plomp and Levelt, McDermott, Gebhardt, Drake and Botte, Friberg and Sundberg, Danielsen 2026, Moore and Tan, [Kim NIME 2021](https://nime.org/proc/nime2021_87/).

**Secondary only:** NPR Labs (Radio World).

**Books not read:** Senior *Mixing Secrets for the Small Studio*, Izhaki *Mixing Audio*, Owsinski *Mixing Engineer's Handbook*, Katz *Mastering Audio*, Moore *Psychology of Hearing*, Zwicker and Fastl.

**Fetch failed:** [Point Blank techniques](https://www.pointblankmusicschool.com/blog/5-essential-dj-mixing-techniques-every-beginner-should-master/), [AlphaTheta TRIM](https://support.alphatheta.com/en-US/articles/4408734017305), [Gebhardt article](https://www.mdpi.com/2076-3417/6/5/123), [Zehren journal version](https://direct.mit.edu/comj/article/46/3/67/117159/Automatic-Detection-of-Cue-Points-for-the), and the Scarfe paper (403); [AutoMashUpper PDF](https://staff.aist.go.jp/m.goto/PAPER/IEEETASLP201412davies.pdf) (refused); [RA Jeff Mills](https://ra.co/features/3436) and [NIME PubPub](https://nime.pubpub.org/pub/g7avj1a7) (no text); [Raveform on Hugging Face](https://huggingface.co/datasets/mir-aidj/raveform) (401).

## Named items that could not be found

- **Mix-A-Lot:** two targeted searches found no paper, dataset or tool by this name. It may be a garbled "Mixotic", which is only a guess.
- **A "Beat-synchronous" DJ paper:** no such title. The phrase most likely comes from the [UnmixDB](https://zenodo.org/record/1422385) abstract.
- **Lin et al., "Automatic DJ":** no such paper. The likely match is [Music Paste](https://ir.webis.de/anthology/2009.ismir_conference-2009.33), not opened, so no numbers.
- **A Senior element-count rule:** not found. Owsinski is the only verified count.
- **Also missing:** AutoMashUpper listening-test numbers, a first-person quote from a named DJ breaking key rules, and any annotated public dataset of Arabic, Latin, hip-hop or mainstream pop sets.

## Corrections the notes record

- **Energy Boost "+2" vs "+7":** search results disagreed. +2 is the boost; "+7" and "-5" name one different move, +1 semitone.
- **A/85 Annex E labels:** reconstructed from misaligned text (section 12).
- **Kim 2020:** no EQ or gain measurement and no mean or median transition length. [Kim 2022](https://mac.kaist.ac.kr/pubs/KimYangNam-dafx2022.pdf) reports estimator accuracy and not DJ behavior.
- **Bittner:** 15.22% misalignment marks against 7.61% Bad is unreconciled in the paper.
- **Zehren's 96%:** not plain precision. It combines 86% precision with false positives that at least one expert accepted, 25 of 36 ([Zehren](https://arxiv.org/pdf/2007.08411)).
- **Schubert and Wolfe:** the snippet gives r = 0.513; Table II shows 0.502.
- **Friberg:** Friberg and Sundstrom 2002 concerns swing ratios and gives no flam threshold; Friberg and Sundberg 1995 is the closest. A 1993 report with a different design gave about 10 ms and 5% ([ASA 1993](https://auditory.org/asamtgs/asa93dnv/4pPP/4pPP2.html)).
- **Dubspot:** its URL names famous DJs, the body attributes nothing to them, and its kick levels of about -10, -7 and -5 dB have no stated basis ([Dubspot](https://blog.dubspot.com/tips-for-opening-djs-josh-wink-hector-romero-mike-huckaby-dj-dan-shiftee)).
- **Huron "about three voices":** remembered, not verified. No figure was found ([Huron listing](https://labs.sonicfield.org/library/voice-denumerability-in-polyphonic-music-of-homogeneous-timbres), snippet).
