# Genre Remix Engine: Research Report

Date: 2026-11-04. Scope: web research only. No models were installed or run. Facts that come from a source are linked. Anything marked *(eng. judgement)* or *(unverified)* is our own estimate or comes from background knowledge we could not re-check this session. **We are not lawyers. Section 4 is a factual summary, not legal advice.**

---

## 0. Executive summary

- **Recommended MVP path: symbolic/rule-based instrumental + original acapella.** The current stack already does about 70 % of the work: it separates stems, builds the beat grid, finds sections and key, and handles time-stretch, FX and rendering. The missing parts are (a) a remix planner (tempo choice, an arrangement template mapped onto the original's sections), (b) harmony extraction and re-voicing, (c) MIDI-pattern drum, bass and chord generators rendered with sounds we own or that are CC0, and (d) a mix/master stage with sidechain and LUFS targets. All of it runs on CPU and stays deterministic and controllable. Licensing is clean if we pick our dependencies carefully.
- **Generative models are a phase-2 add-on, not the MVP core.** The only open model that does what we need ("build a backing track around this vocal") and allows commercial use is **ACE-Step 1.5 "Complete Track"**. It is MIT-licensed, but it needs a GPU in practice and its training data is undisclosed. Meta's MusicGen, JASCO and MelodyFlow have exactly the right conditioning (melody, chords, drums), but their weights are **CC-BY-NC**, so we cannot use them commercially. Commercial APIs (Suno, Udio, ElevenLabs, Lyria) either block uploads of copyrighted recordings or don't accept audio conditioning at all.
- **The biggest risk is legal, not technical.** Distributing a remix of "Beat It" needs permission from both the master owner and the publisher. A product that produces remixes of commercial songs on request has to be positioned and engineered as private/personal use, with user warranties, no public sharing, and fingerprint-based gating.

---

## 1. How professional remixers make a genre remix (e.g. pop → house)

### 1.1 Workflow (consensus across sources)
1. **Get the cleanest acapella possible.** Use official stems or an official acapella first. AI separation is the fallback, and its quality depends on minimising bleed from the original production ([Producer School](https://theproducerschool.com/blogs/featured-blogs/how-to-remix-any-song-2024), [Beatportal](https://www.beatportal.com/articles/667591-how-to-make-a-great-remix-a-step-by-step-guide-for-beginners)).
2. **Find the original tempo and grid, then pick a target genre whose BPM range is close to it.** Changes up to about ±20 BPM are usually OK. Speeding up produces fewer artifacts than slowing down, and slowing legato vocals is the hardest case. Some remixers slow the original slightly and then double-time it ([Berklee Online](https://online.berklee.edu/takenote/so-you-want-to-remix/)).
3. **Identify the key and chords.** Remixers then either keep the chords or reharmonise. Typical tools are Chordify and Scaler. Chords are built in a piano roll and auditioned against the vocal, with inversions keeping voicings tight. Melodies can be converted to MIDI and re-voiced ([Producer School](https://theproducerschool.com/blogs/featured-blogs/how-to-remix-any-song-2024), [Beatportal](https://www.beatportal.com/articles/667591-how-to-make-a-great-remix-a-step-by-step-guide-for-beginners)).
4. **Decide what to keep.** The vocal is usually the centrepiece. The hook melody is kept or replayed on a new instrument. The rhythm section is rebuilt for the genre: rolling bass for house/DnB, 808 for trap ([Beatportal](https://www.beatportal.com/articles/667591-how-to-make-a-great-remix-a-step-by-step-guide-for-beginners)).
5. **Arrange.** Don't feel bound to the original's structure. Use a DJ-friendly intro and outro and 8/16-bar phrasing. Build contrast by removing an element (bass, a percussion layer, part of the hook) before a riser. The return of a familiar element often hits harder than a new effect ([Mixed In Key](https://mixedinkey.com/captain-plugins/wiki/how-to-arrange-a-dance-music-track/)). The vocal hook usually comes in over the drop, often filtered for the first bars ([Producer School](https://theproducerschool.com/blogs/featured-blogs/how-to-remix-any-song-2024)).
6. **Mix and master.** High-pass non-bass elements, compress drums and bass, sidechain the bass to the kick, and use reverb and delay without mud ([Beatportal](https://www.beatportal.com/articles/667591-how-to-make-a-great-remix-a-step-by-step-guide-for-beginners), [EDMProd](https://www.edmprod.com/how-to-make-tech-house/)).

**Worked example *(eng. judgement; values approximate, confirm with our analyzer)*.** "Beat It" is roughly 138–139 BPM in E♭ minor.
- House at 124 BPM means slowing the vocal by about 11 %. Tech house at 126–128 BPM means about 7–9 %, which is safer.
- Trance or EDM at 138 BPM needs no stretch at all.
- DnB at 174 BPM would need +26 %, which is too much. Reggaeton at about 95 BPM would need −31 %, which is far too much. The planner should steer the user toward the closest-BPM sub-genre and warn when the stretch exceeds about 12–15 %.
- The vocal stays in E♭ minor. New chords are written in that key: for deep or afro house, extended i–VI–III–VII-type voicings (min7/min9).

### 1.2 Genre templates (for the planner's YAML)

| Genre | BPM (typical) | Drums (16-step, 1 = bar start) | Bass | Harmony | Arrangement (bars) |
|---|---|---|---|---|---|
| **House / deep house** | 118–125 *(deep ~120–124)* | 4/4 kick on 1-5-9-13; clap on 5-13; open hat on offbeats 3-7-11-15; 16th shaker with velocity variation and slight swing | offbeat or root-fifth groove, sidechained | min7/min9 stabs or pads, slow harmonic rhythm (1 chord per 1–2 bars) | 32 intro (DJ) / 16 groove / 8 break + 8 build / 32 drop / 16–32 break / 32 drop / 32 outro *(eng. judgement, consistent with the tech-house source)* |
| **Tech house** | 125–128 | 4/4 kick with boomy tail, clap on 2 and 4, offbeat hats nudged with swing, filtered percussion loops | syncopated, rolling, low-passed to about 150 Hz, minor/Phrygian, legato glides | minimal; vocal chops pitched down and compressed | 16+16 intro, 8 breakdown/build, 32 drop in four 8-bar blocks (A–D), second breakdown and build ([EDMProd](https://www.edmprod.com/how-to-make-tech-house/)) |
| **Afro house** | 110–125, sweet spot 118–122 | deep-house kit plus shuffled tops plus layered afro percussion (congas, shakers) | sub bass with simple root movement | single-chord or two-chord extended voicings (e.g. Gm9), arps, soulful vocals ([Native Instruments](https://www.native-instruments.com/blogs/blog/afro-house-production-101)) | long percussive intro; same 16/32 grid as house |
| **Amapiano** | 108–115 (112 start) | soft rounded kick; rolling, swung, velocity-varied shakers; dry clap/rim; conversational congas | **log drum** tuned to key, 2-bar call/answer phrases, gaps; shorten kick or log decay instead of heavy sidechain | 7th/9th/11th Rhodes or pads, repetitive, short stabs | intro 8–16 / foundation 16 / development 16–32 / main log section 16–32 / break 8–16 / final 16–32 / outro 8–16 ([BeatsToRapOn](https://beatstorapon.com/blog/how-to-make-amapiano-beat/)) |
| **EDM / big room / future house** | 126–130 *(eng. judgement)* | 4/4, big clap/snare roll-ups in builds | pumping, heavy sidechain | I–V–vi–IV / vi–IV–I–V pop progressions, supersaw leads | 16 intro / 16 verse / 8–16 build / 16–32 drop / break / build / drop / outro *(eng. judgement)* |
| **Reggaeton** | 85–100 (some 110+) | 4/4 kick; dembow snare on 16th positions 4, 7, 12, 15 (+10 optional), clap doubled on 4, closed hat on quarters, 16th shaker swung about 50 %, fill every 4 bars ([MusicRadar](https://www.musicradar.com/news/beat-building-how-to-produce-a-reggaeton-beat)) | 808/sub following the dembow | minor-key loops, Spanish guitar/piano | 4/8-bar loops, verse/hook song form *(eng. judgement)* |
| **Drum & bass** | 170–176, 174 sweet spot | two-step: kick on 1 and "and of 3", snare on 2 and 4 (half-time feel), ghost snares and hats | mono sine sub LPF at 80 Hz sidechained, distorted mid bass, Reese (detuned saws) | minor; liquid uses lush 7ths | intro ~32 / build ~8–16 / drop ~32–48 / break ~16–32 / drop 2 / outro ~16–32 ([Beatportal DnB](https://www.beatportal.com/articles/818379-step-by-step-guide-to-producing-drum-and-bass-like-sub-focus-a-m-c-and-delta-heavy)) |

Note: the older [Berklee chart](https://online.berklee.edu/takenote/so-you-want-to-remix/) lists House 100–130 and DnB 150–170. Use the ranges above for modern styles.

### 1.3 Mix and master targets
- **Streaming:** about −14 LUFS integrated (Apple −16), true peak below −1 dBTP ([Mastering The Mix](https://masteringthemix.com/blogs/learn/mastering-for-different-mediums-streaming-club-cd-and-vinyl)).
- **Club:** louder. Commercial examples measure about −6 to −12 LUFS. Use −1 dBTP as a safety ceiling. An LRA of 3–4 LU is normal for loop-based dance music ([ask.audio](https://ask.audio/articles/how-loudness-standards-relate-to-edm-and-club-music-production)).
- *Our proposal:* a "club" preset at −8 to −9 LUFS and a "stream" preset at −14 LUFS, both with a −1 dBTP ceiling.
- **Sidechain:** duck the bass (and pads) against the kick. Classic tools are a compressor, LFO tools or ShaperBox ([EDMProd](https://www.edmprod.com/how-to-make-tech-house/)). Because we know the kick grid exactly, we can apply a deterministic gain envelope instead of a compressor.
- Keep the kick and bass centred and mono-compatible ([Mastering The Mix](https://masteringthemix.com/blogs/learn/mastering-for-different-mediums-streaming-club-cd-and-vinyl), [BeatsToRapOn](https://beatstorapon.com/blog/how-to-make-amapiano-beat/)).

---

## 2. Automatic and AI approaches for the new instrumental

### 2a. Generative models

| Model / service | Conditioning relevant to us | Length / quality | License / terms | Compute |
|---|---|---|---|---|
| **MusicGen** (melody, stereo, style variants) | text + melody via chroma (`generate_with_chroma`); continuation | short clips (8 s example), 32 kHz | code MIT, **weights CC-BY-NC 4.0 (non-commercial)** ([audiocraft](https://github.com/cleardry/audiocraft)) | GPU ≥16 GB for medium |
| **MusicGen-Chord** (community, Replicate) | `text_chords` per bar, `bpm`, `time_sig`, `audio_chords`, continuation ([Replicate](https://replicate.com/sakemin/musicgen-chord/versions/64da4f831b3c86d4f37ad8e8fea71234c32f5381fb246b4c31fb9b30ff00a712/api)) | default 8 s | inherits MusicGen NC weights | GPU / Replicate |
| **JASCO** (Meta) | text + **chords + drums** (+ melody variant); exactly our use case | 10 s clips, 400M/1B | **CC-BY-NC-4.0** ([OSAI index](https://osai-index.eu/model/jasco), [docs](https://facebookresearch.github.io/audiocraft/docs/JASCO.html)) | GPU |
| **Stable Audio Open 1.0** | text (BPM in prompt), timing | ≤47 s, 44.1 kHz stereo; no realistic vocals; better at SFX than music | Stability Community License; trained on CC0/CC-BY/CC-Sampling+ Freesound and FMA ([HF card](https://huggingface.co/stabilityai/stable-audio-open-1.0)) | GPU; CPU slow |
| **Stable Audio Open Small** | text | ~10 s generated in ~7 s on Arm phone CPU ([Arm](https://developer.arm.com/community/arm-community-blogs/b/ai-blog/posts/audio-generation-arm-cpus-stable-audio-open-small-kleidiai)) | Community License | **CPU-viable** for loops and one-shots |
| **Stable Audio 3.0** (May 2026) | text, **inpainting**, causal continuation, LoRA | Small/Medium open weights; Medium up to 6:20; Large API-only | Community License: commercial use OK, **organisations over US$1M revenue need an enterprise licence**; trained on licensed data ([The Decoder](https://the-decoder.com/stability-ai-launches-stable-audio-3-0-with-up-to-six-minute-tracks-and-open-weights/)) | GPU (fast); Small targets laptops |
| **ACE-Step 1.5 (+XL)** | BPM, key/scale, time signature, reference audio; **Cover** (strength 0–1), **Repaint**, and **Complete Track** ("takes a bare vocal… and builds a full backing arrangement"), Add Layer/Lego, Extract ([Scenario docs](https://help.scenario.com/articles/8442039029-ace-step-1-5-edit-the-essentials)). Complete/Lego/Extract only on `base`/`xl-base` ([GitHub](https://github.com/ace-step/ACE-Step-1.5)) | 10 s–10 min; quality "between Suno v4.5 and v5" (self-reported); review: polish gap vs Suno, high seed variance, repaint seams ([okmiku review](https://okmiku.com/blog/ace-step-v1-5-review)) | **MIT**; training data not disclosed ([GitHub](https://github.com/ace-step/ACE-Step-1.5)) | <4 GB VRAM claim for turbo; ≥24 GB recommended for xl-base tasks; <10 s/song on RTX 3090; CPU supported but slow |
| **YuE / YuE2** | lyrics + style; ABC score | full songs | code Apache-2.0, **weights CC BY-NC 4.0** with creator permission; **companies must license** ([README](https://cdn.jsdelivr.net/gh/multimodal-art-projection/yue@main/README.md)) | 24 GB GPU |
| **Riffusion → ProducerAI** | – | – | acquired by Google in Feb 2026; runs on Lyria 3; no API mentioned ([We Rave You](https://weraveyou.com/2026/03/the-chainsmokers-backed-producerai-acquired-by-google/)) | – |
| **Suno** | covers/remixes of songs in its library | – | uploads screened by Audible Magic (recordings) and lyric matching; commercial recordings blocked ([sunowatermark blog](https://sunowatermark.com/blog/suno-cover-upload-blocked/), third-party source). From 3 Sep 2026: Pro 20 / Premier 60 downloads per month; **remixes personal and non-commercial on every tier**; stream-ripping banned; watermarking ([MBW](https://www.musicbusinessworldwide.com/suno-limits-pro-subscribers-to-20-song-downloads-per-month)). No official public API *(unverified)* | – |
| **Udio** | – | – | after the UMG and WMG settlements, a "walled garden" with no downloads ([AI Law Wiki](https://ailawwiki.com/News_Major_Labels_Settle_Suno_Udio_2026), secondary source) | – |
| **ElevenLabs Eleven Music API** | prompt, composition plan, section editing/inpainting, instrumental-only; audio reference ≤30 s for style only. The reference does **not** copy or remix, is "not reliable for genre transformation", and is copyright-screened. No BPM/key parameter documented | 3 s–5 min, MP3/WAV 44.1 kHz | "cleared for nearly all commercial uses" (paid plans) ([ElevenLabs](https://elevenlabs.io/docs/overview/capabilities/music)) | API |
| **Google Lyria 3 / 3 Pro / 3.5** | text + up to 10 images; no audio input; tempo only via prompt | Clip 30 s ($0.04), Pro ≤184 s ($0.08); SynthID watermark; artist-voice prompts blocked; Preview status ([invideo](https://invideo.io/blog/lyria-ai-music-generator/)) | Google terms; indemnity unclear | API |
| **Lyria RealTime / MusicFX DJ** | streaming instrumental; controls for BPM, scale, density, brightness, mute bass/drums *(unverified, docs page blocked to our fetcher)* | live stream | experimental | API |

**What this means for us.** No commercially usable model takes "this acapella + target BPM + key + chords" and returns a grid-locked instrumental, except ACE-Step "Complete Track", which accepts the vocal and BPM/key metadata. Even then its timing and key adherence must be verified and corrected afterwards. Text-only APIs (ElevenLabs, Lyria) would need post-hoc beat alignment and key correction of a track that was never written around the vocal, so they are poor fits for the main instrumental. They are fine for textures and stingers.

### 2b. Symbolic / rule-based generation
- **Chord detection:**
  - **BTC** (MIT; maj/min or large vocabulary; outputs .lab and MIDI) ([GitHub](https://github.com/jayg996/BTC-ISMIR19)). 2026 work on pseudo-labelling and distillation improves BTC students beyond the teacher ([ChordMini](https://chord-mini-app.vercel.app/about), [paper](https://huggingface.co/papers/2602.19778.md)).
  - **Licence traps** *(from background knowledge; verify each)*: madmom's code is BSD but its **model files are CC BY-NC-SA**. **Essentia is AGPL-3.0**, which matters for a SaaS. Chordino (NNLS-Chroma VAMP) is GPL.
  - **Best accuracy trick *(eng. judgement)*:** run chord recognition on the *instrumental minus drums* (bass + piano + guitar + other stems), not on the full mix. Then snap chord changes to our Beat This! downbeats, one or two chords per bar.
- **Melody/bass to MIDI:** Spotify **Basic Pitch** (Apache-2.0) for hook replays and vocal-melody pitch classes ([GitHub](https://github.com/spotify/basic-pitch)). librosa `pyin` is an alternative for vocal F0.
- **Rendering:**
  - **DawDreamer 0.9.0** (Aug 2026): VST hosting, MIDI, Faust instruments, Rubber Band warping, Linux wheels, **GPLv3** ([PyPI](https://pypi.org/project/dawdreamer)).
  - **Pedalboard:** VST3 instruments with MIDI on Linux, built-in Compressor/Reverb/Limiter/Filters, Rubber Band `time_stretch`, **GPLv3** ([GitHub](https://github.com/spotify/pedalboard)).
  - **Surge XT** synth: GPL-3, Linux VST3/LV2, plus **`surgepy` Python bindings** for direct rendering without a plugin host ([GitHub](https://github.com/surge-synthesizer/surge)).
  - **FluidSynth** with **GeneralUser GS**, whose licence allows use "for your own music creation, private or commercial" ([licence](https://scancode-licensedb.aboutcode.org/generaluser-gs-2.0.html)). General MIDI sounds are not club-grade, so treat this as a fallback.
  - **pretty_midi / music21** for MIDI construction.
  - GPL note: running GPL code server-side (SaaS) is generally not "distribution". AGPL is the exception. Confirm with counsel.
- **Sounds:**
  - Synthesise drums ourselves (808/909-style DSP; we already have an FX synth library), or use CC0-only samples (Freesound CC0 filter ([Soundly FAQ](https://getsoundly.com/faq/how-can-i-use-the-freesound-library/index.html.md))).
  - **Avoid Splice in the product:** no redistribution of sounds, no sublicensing in isolation, no AI training, no competing sample packs ([Splice FAQ](https://intercom.help/splice-b7a2d5b83f2e/en/articles/8652642-splice-sounds-licensing-faq)). An automated service rendering many user tracks from a fixed sample set is a grey zone under most "royalty-free" EULAs, so get written permission or commission or own the sounds.

### 2c. Hybrid
Rule-based skeleton (tempo, grid, arrangement, chords, drums, bass) plus **selected generated layers**: pads, percussion textures, risers and fills.
- Sources: Stable Audio Open Small/3.0 (CPU-viable for short loops; licence OK under US$1M revenue), or ACE-Step "Add Layer"/"Complete" (GPU).
- Every generated layer goes through: BPM check (Beat This!), key check (chroma), and stretch or pitch fixing to the grid. Anything that fails is rejected.

### 2d. Comparison for a CPU-first Python app

| | Rule-based (2b) | Generative (2a, ACE-Step) | Hybrid (2c) |
|---|---|---|---|
| Timing/key correctness | **exact by construction** | must verify; seed variance | exact skeleton |
| Sound "production polish" | limited by our sound library and mix | higher, can sound "produced" | medium–high |
| Controllability | **full** (bars, sections, patterns) | prompt + strength dials | full skeleton, partial layers |
| Licensing | **cleanest** (MIT/Apache/GPL tools, own/CC0 sounds) | MIT code, unknown training data | depends on layer source |
| Compute | CPU, minutes per track | GPU (≥8–24 GB) for good speed | CPU + optional GPU |
| Effort to MVP | 3–5 days | 2–4 days to integrate, weeks to make reliable | after MVP |

---

## 3. Vocal processing

- **Time-stretch:**
  - **Rubber Band R3** (`-3/--fine`) "almost always produces better results than R2" but uses much more CPU. Use `-F/--formant` when pitch-shifting ([man page](https://manpages.ubuntu.com/manpages/noble/man1/rubberband-r3.1.html)). R3 is especially good on vocals, soft onsets and bass ([README](https://github.com/breakfastquay/rubberband/blob/default/README.md)).
  - Licence: GPL-2+, or commercial from Breakfast Quay; v4.0.0 released Oct 2024 ([site](https://breakfastquay.com/rubberband/)).
  - **Warp per bar, not with one global ratio *(eng. judgement)*:** use Rubber Band `--timemap` (or DawDreamer warp markers), with our Beat This! downbeats on the source mapped to the new grid. That way any tempo drift in the original vocal also lands on the grid.
- **Signalsmith Stretch:** MIT, C++ header-only, with a "tonality limit" for timbre ([site](https://signalsmith-audio.co.uk/code/stretch/)). The **`python-stretch`** wrapper is MIT, NumPy-native, v0.3.1 ([PyPI](https://pypi.org/project/python-stretch)). It's a good permissive fallback; A/B it against R3 on our test set. élastique (zplane) is commercial and needs an SDK licence.
- **Practical limits:**
  - Speeding up is safer than slowing down. About ±20 BPM is the usual ceiling ([Berklee](https://online.berklee.edu/takenote/so-you-want-to-remix/)).
  - Pitch shifts of 1–2 semitones are much safer than larger ones. Always preserve formants to avoid the chipmunk or monster effect ([Sonarworks](https://www.sonarworks.com/blog/learn/can-you-stretch-or-shift-vocals-without-artifacts-using-plugins)).
  - *Policy (eng. judgement):* auto-accept a stretch of ≤10 %, warn at 10–15 %, refuse or suggest another genre above 15 %. Default to **no pitch shift**: keep the vocal's key and write the chords around it.
- **Cleaning (MVSEP API):**
  - Karaoke lead/back-vocal split: sep_type 49 (BS-RoFormer).
  - De-reverb: sep_type 22.
  - De-noise: sep_type 47.
  - UVR De-Echo models: sep_type 9.
  - Crowd removal: sep_type 34 ([MVSEP API](https://mvsep.com/en/full_api)).
  - Removing the original reverb before stretching avoids smeared tails, and we add fresh reverb in the new mix.
- **Vocal chops *(eng. judgement)*:** slice the hook at Whisper word and onset boundaries. Quantise to 1/8 or 1/16, optionally re-pitch each slice to the chord root with formant preservation, and add gate/filter/delay. In tech house, chops are pitched down, compressed and sometimes layered an octave lower ([EDMProd](https://www.edmprod.com/how-to-make-tech-house/)).

---

## 4. Legal and licensing (factual summary; not legal advice)

- **Remix rights:**
  - Releasing a remix needs permission from the **master owner** (recording) and the **publisher/songwriters** (composition). Remixes are typically work-for-hire or a royalty split.
  - DSP fingerprinting makes takedowns of unofficial remixes likely, and earnings go to the original rights holders.
  - Private, non-public remixing is commonly described as tolerated ([Ditto](https://dittomusic.com/en/blog/how-to-release-a-remix-of-a-song-legally)). Remixers commonly distribute unofficial bootlegs as free DJ downloads, and swap the vocal for a licensed one to release commercially ([Producer School](https://theproducerschool.com/blogs/featured-blogs/how-to-remix-any-song-2024)).
- **UAE:** Federal Law No. 38 of 2021 allows a single copy "for purely personal use", with exceptions. Penalties are up to AED 100,000 for infringing moral or financial rights ([Mondaq](https://www.mondaq.com/copyright/1175570/the-new-uae-copyright-law-2021-key-takeaways)). Under Berne-based law, adaptation is generally an exclusive author right *(background, verify with counsel)*. A *service* that creates derivatives of commercial recordings for users carries its own exposure beyond the user's personal-use position.
- **Product guardrails we recommend:**
  - User warranty of rights, with outputs labelled "private/personal use".
  - No public sharing or distribution features for remixes of fingerprinted commercial songs. Use ACRCloud or Audible Magic-style recognition to detect them.
  - An audible or inaudible watermark, a takedown process, and a legal review before launch.
  - A "licensed mode" for stems the user owns (their own songs, label-provided remix packs).
- **AI output licensing:**
  - MusicGen, JASCO and YuE weights are **non-commercial**, so they are off-limits for the product.
  - Stable Audio Open/3.0: commercial use allowed under the Community License, with an enterprise licence needed above US$1M revenue.
  - ACE-Step: MIT, training data undisclosed.
  - ElevenLabs: commercially cleared on paid plans.
  - Suno: remixes non-commercial on every tier.
  - Udio: no downloads.
  - Sources: see §2a.
- **Copyrightability:** the US Copyright Office says purely AI-generated music is not protectable without sufficient human control over its expressive elements ([Rimon Law](https://www.rimonlaw.com/how-copyright-office-guidance-applies-to-music-that-includes-ai-generated-material/)). This mostly matters if we ever sell "original" instrumentals.
- **Samples:** see §2b (CC0/own/synth only; Splice prohibits redistribution and AI training). GeneralUser GS allows commercial use.

---

## 5. Evaluation

**Objective checks (automated gate before delivery). All proposals are eng. judgement built on the tools listed.**
1. **Beat alignment.** Run Beat This! on the final mix and on the stretched vocal. Measure the median absolute offset of vocal onsets and downbeats from the instrumental grid; target under 10–15 ms. Also check that the grid tempo is stable within ±0.1 BPM.
2. **Key/harmony agreement.**
   - Per bar, take the vocal pitch-class histogram (Basic Pitch or pyin). Compute the percentage of sustained vocal notes (>1/8 note) that are chord tones or in-scale; target ≥85–90 % in-scale and flag bars below that.
   - Run a global key estimate on the instrumental vs the vocal: same tonic or relative key.
   - Measure chroma (CQT) cosine similarity between vocal and instrumental per bar.
3. **Loudness:** check integrated LUFS and true peak with pyloudnorm (MIT) against the preset (−8/−9 club or −14 stream, ≤ −1 dBTP), plus LRA.
4. **Spectral balance:** compare the 1/3-octave long-term average spectrum against a per-genre reference curve built from 20–50 reference tracks. Also check low-end mono below ~120 Hz.
5. **Vocal intelligibility:**
   - Re-separate the vocal from the final mix with BS-RoFormer and run Whisper. Compute WER against the original acapella transcript; target a WER increase of no more than ~10 points.
   - Measure the vocal-to-instrumental energy ratio in the 1–4 kHz band during vocal bars.
6. **Distributional quality (optional):** **fadtk** (MIT) per-song FAD with CLAP/MERT embeddings against a genre reference set ([fadtk](https://github.com/microsoft/fadtk)).
7. **Identity:**
   - Hook presence: does the chorus vocal phrase (from our chorus detector plus Whisper) appear in at least one drop?
   - Melodic similarity of the replayed hook vs the original (DTW on pitch).
   - Optionally, a cover-song-identification embedding similarity. CoverHunter and ByteCover are in the literature; Discogs-VINet-MIREX (Sony AI) has no confirmed code or weights release ([Sony AI](https://ai.sony/publications/discogs-vinet-mirex), [CoverHunter](https://arxiv.org/pdf/2306.09025)).

**How professionals judge "keeps the identity":**
- The recognisable vocal hook lands in the drop or main section.
- The key and the emotional colour (minor/major) are respected, or deliberately changed.
- The signature riff or melodic motif is quoted. For "Beat It", that is the guitar riff, which could be replayed by a synth.
- The tempo change keeps the "feel" and audio quality ([Berklee](https://online.berklee.edu/takenote/so-you-want-to-remix/)).
- At the same time, it sounds like the target genre: groove, bass, sounds and arrangement conventions (§1.2).
- *Process:* a blind A/B panel of 3–5 DJs/producers scoring 1–5 on genre authenticity, identity, vocal quality and mix quality, plus a "would you play it?" yes/no.

---

## 6. Prioritised implementation plan

### MVP (3–5 days, CPU only, deterministic)
1. **Remix planner (day 1).**
   - Genre YAML templates from §1.2: BPM range and default, swing, 16-step drum grids per element, bass rhythm rules, chord rhythm, section template in bars.
   - Tempo choice: the BPM inside the genre range that minimises |ratio − 1|. Enforce the ≤10/15 % policy and suggest alternative genres.
   - Map original sections (chorus/verse from our detector) to remix slots: chorus → drops, verse → groove/break, intro and outro instrumental for 32 bars.
2. **Vocal prep (day 1–2).**
   - MVSEP vocals → karaoke lead (49) → de-reverb (22), optional.
   - **Rubber Band R3 with formant preservation and timemap warping** to the new grid (CLI or pyrubberband; GPL / commercial licence available). `python-stretch` (MIT) as fallback.
   - Default 0 semitones of pitch shift.
3. **Harmony (day 2).**
   - **BTC (MIT)** on the summed non-drum stems, snapped to downbeats.
   - Vocal pitch classes from **Basic Pitch (Apache-2.0)** or librosa pyin.
   - Re-voice per genre (min7/9 for deep/afro/amapiano, triads/power chords for EDM), checked against the vocal notes. Fall back to a scale-safe progression in the detected key.
   - Avoid Essentia (AGPL) and madmom models (NC).
4. **Instrument generation and rendering (day 3).**
   - pretty_midi patterns for drums, bass and chords.
   - Drums: our own DSP-synthesised 808/909-style kit plus CC0 one-shots.
   - Bass and chords: **Surge XT via surgepy or Pedalboard/DawDreamer (GPLv3, server-side)**, or a NumPy subtractive synth for v0.
   - Transitions: risers, impacts and filter sweeps from our FX library at builds and drops.
   - Deterministic sidechain envelope from the kick grid.
5. **Mix/master (day 4).**
   - Pedalboard: HPF non-bass, bus compression, vocal EQ/comp plus fresh reverb/delay send, limiter.
   - **pyloudnorm** targets: club −9 LUFS / stream −14 LUFS, −1 dBTP.
6. **Evaluation harness (day 5).** Checks 1–5 and 7 from §5 on a 10-song test set (varied BPM and key), with automatic reject/retry with alternative patterns.

*Expected quality:* a clean, on-grid, in-key "DJ bootleg/edit" level remix. The sound is somewhat generic until the sound library and patterns mature. Render time *(eng. judgement)* is a few CPU-minutes per track, with R3 and the synth rendering dominating.

### Phase 2 (weeks 2–4)
- Richer pattern banks with variation per 8 bars, fills and ghost notes, plus genre-specific basslines (rolling tech-house, log drum, Reese).
- Hook-riff replay: Basic Pitch on guitar/piano stems → synth lead.
- Vocal-chop generator.
- Reference-curve EQ matching per genre.
- DJ A/B panel.

### Phase 3 (GPU, if justified by the panel)
- **ACE-Step 1.5 base/xl-base "Complete Track" or "Add Layer"** (MIT), prompted with genre, BPM, key and "no added vocals". Then re-separate, verify BPM and key, and keep only the layers that pass (pads/percussion/texture) on top of the rule-based skeleton.
- Alternatively, **Stable Audio Open Small/3.0** for BPM-prompted loops (Community Licence, < US$1M revenue).
- Needs an 8–24 GB GPU. Legal review of the training-data risk comes first.
- Do **not** ship MusicGen, JASCO or YuE (non-commercial weights), or Suno/Udio (ToS).

### Biggest risks
1. **Copyright exposure** of remixing commercial songs as a service (see §4).
2. **Acapella quality:** bleed and reverb artifacts, amplified by stretching.
3. **Stretch artifacts** on slowed legato vocals beyond ~10–12 %.
4. **Chord and vocal clashes** from detection errors, blue notes or modal melodies.
5. **"Generic" sound** from limited pattern and sound libraries.
6. **Licence hygiene:** GPL/AGPL/NC components, and sample EULAs.
7. **Generative-model drift:** tempo, key, seams and seed variance, if adopted.
