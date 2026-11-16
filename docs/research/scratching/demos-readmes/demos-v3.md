# Scratch prototype v3: transitions on the owner's real songs (10 Nov 2026)

**Not for the owner.** The lead sends only clips that the scratch judge passes. Every clip here is implemented and measured
on two real songs; none has been listened to or judged. Code: branch `claude/scratch-prototype-20261110`.

## The clips (transitions, A into B, short)

- **Songs** (the owner's private playlist release; audio outside Git):
  - **A** = playlist #23. librosa fit: 99.966 BPM; Rubber Band time-stretch ×0.97972 to B's tempo, key kept (L01).
  - **B** = playlist #18: 97.939 BPM; first downbeat at 0.524 s, a clear kick (phase strengths [33.88, 6.63, 5.89, 6.04]).
  - The throw-fade clip uses A unstretched (99.966 BPM), so its echo runs at B's tempo across a real tempo change (L08).
- **Grids:**
  - The engine's Beat This! weights are unreachable here (cloud.cp.jku.at is blocked).
  - So beats come from librosa's tracker, fitted to a constant tempo with outlier rejection. Residuals: A median 3.1 ms (max 15.6); B median 4.5 ms (max 18.5).
  - The bar phase is taken from kick-band onsets.
  - **A's bar phase is ambiguous:** kick strength [23.27, 6.09, 22.77, 6.47] (kick on 1 and 3), so A's "beat 1" may be half a bar off.
- **Vocal activity:** not available (no vocal-stem or ASR model reachable), so the composer's "fill the gaps" rule is off in these clips.
- **Per clip:**
  - `<name>.mp3`: the clip.
  - `<name>_scratch.wav`: the scratch-only stem at the clip's master gain.
  - `<name>.json`: A and B grids, the final bar, B's first downbeat in the clip, the full report and A's per-16th drum curve.
  - `<name>.png`: spectrogram. The cyan line is B's beat 1.
- **Sources:**
  - B's own first 0.47 s from its downbeat (L15's 0.044-0.511 s selection).
  - A recorded CC0 voice: Bronxio "Scratch Own old uh! 1" (freesound 239467), its one 0.24 s stretch of steady pitch at 1.67 s. All seven Bronxio clips are pre-scratched loops; none holds a clean single "ah" (the longest stable-pitch run in the other six is 0.07 s). They served as reference only: 1.9-6 onsets/s at 90 BPM.
  - No synthetic sound is used in these clips (the voiced vowel remains only as a fallback in code).

| Clip | What happens | From the lessons | Scratch level vs the music (same span) | New clicks | Gap before B ms | B beat 1 error ms | True peak dBFS |
|---|---|---|---|---|---|---|---|
| `v3_stutter_intro.mp3` | A plays to beat 4 of its final bar and cuts; song B's own first hit stutters on the last four 16ths, hard-gated, unpitched, at B's level; silent 60 ms before B's downbeat; B plays. | L15 (chopped intro), L01/L08/L10 (drop on the one) | hits [-12.6, -12.1, -13.1, -12.4] dBFS RMS vs B's first beat -17.8 dBFS (B's own audio) | 0 | 76.7 | 0.004 | -2.78 |
| `v3_power_in_b_first_hit.mp3` | A's last two bars with a composed phrase on song B's first hit: technique blocks, irregular strokes, cut-type hits that start high and fall, answering A's drums, building over the last bar; silent 60 ms before B's downbeat. | L13 (pattern switching, irregular strokes), L12/L14 (pitch-dive hits), L15 (B's own first hit as the source) | 1-4 kHz -21.76 dB; K -10.0 dB; broadband -9.89 dB; Zwicker +3.2 % (bound: K-weighted cap) | 0 | 172.7 | -0.005 | -2.78 |
| `v3_throw_fade_echo_at_b.mp3` | Chirps on A's beat 4 on a recorded voice; A's last beat echoed out at B's tempo with a lot of reverb, a rising high-pass and the fader down; the echo of the last chirp at B's tempo too; B on the one. A is NOT stretched here (about 100 BPM into B at about 98), so the echo at B's tempo is the L08 case. | L08 (echo at the new tempo), L10 (echo + reverb, filter, volume down) | 1-4 kHz -13.6 dB; K -10.89 dB; broadband -10.58 dB; Zwicker +3.3 % (bound: K-weighted cap) | 0 | 133.4 | -0.007 | -2.24 |
| `v3_handoff_phrase.mp3` | A two-bar composed phrase on a recorded voice over A's last two bars, handing off into B: blocks switch technique, hits answer A's drums, density and depth rise over the last bar, cut before B's downbeat. | L13, L12/L14; build and call-and-response are inference | 1-4 kHz -12.32 dB; K -10.0 dB; broadband -10.43 dB; Zwicker +5.3 % (bound: K-weighted cap) | 0 | 186.0 | -0.005 | -2.78 |

## What changed in v3, and where each change comes from

1. **Real sources** (lessons summary, comparison 1: no lesson uses a synthetic sound). The power-in scratches B's own first hit (L15). The stutter chops B's first 0.47 s (L15). The throw-fade and the hand-off use a recorded voice (L12/L13/L14 use recorded scratch samples or a spoken or rapped vocal).
2. **Stutter intro** (`scratch_transitions.stutter_intro`, L15). B's first chunk becomes hard-gated hits (4 ms edges, the L12/L14 hold-only envelope) on the last four 16ths of A's final bar, as in the lesson's audio (four hits about 60 ms long, one 16th apart, the last one a 16th before the song). Lengths are varied (0.4-0.7 of a 16th); no pitch, no processing, B's level. A cuts at beat 4, so the hits fill the gap (drop on the one: L01, L08, L10).
3. **Phrase composer** (`scratch_phrase.compose`):
   - Technique blocks switch every 1-2 bars (L13's time-slot automation).
   - Stroke spans vary ±20 % (L13's irregular Scrt Patt; the amount is a choice).
   - Occasional jumps and wiggles (L13 Scrt Patt 5 and 11).
   - Cut-type hits start at full speed and slow, with the depth varied per hit (L12/L14).
   - Units avoid the 16ths where A's drums hit and prefer the 16th after a snare (inference).
   - No units under a vocal (inference, after L04/L10; off here, no vocal curve).
   - The last bar builds: density doubles and the hits get deeper (inference; L15's last chop sits right before the downbeat).
   - Onsets stay on the grid.
4. **Dive strokes** (`scratch_ttm`, shape `dive`). The record is at full speed on the grid line, then slows as (1-u)^2: each hit starts high and falls, like L12/L14's pitch-decay envelope with tension decreased.
5. **Echo-out at B's tempo** (`scratch_transitions.echo_out` / `throw_fade3`; L08, L10). A's last beat is high-passed with a rising corner (40 Hz to 1.5 kHz) and faded out. The delay is synced to **B's** tempo (feedback 45 %, 300 Hz-6 kHz in the loop), with a lot of reverb (RT60 1.8 s, send 0.35). The last chirp's throw is also at B's tempo.
6. **Level rule** (v3). The scratch's 1-4 kHz power is at most -6 dB against the music, AND its K-weighted loudness at most -10 dB against the music, whichever is quieter. The music is what plays under the scratch, never taken lower than its normal level minus 6 dB. These are choices; the lesson measurements below point the other way (see that section). In these clips the K-weighted cap was the binding bound in every case: real songs are full at 1-4 kHz, and a kick slice has little there.
7. **No ducking and no space effects on the scratch** (owner, 10 Nov; no lesson processes the scratch). Saturation, parallel compression, Haas, reverb, ducking and crackle are off for v3 scratches (`LESSON_BUS`). The EQ pocket (150 Hz high-pass, 3.2 kHz dip) and the -1 dBFS limiter stay. The only space effects are the lesson ones: the echo-out's delay and reverb on A, and the throw on the last chirp.
8. **Kept from v2:** no crackle, click detector at 0 new clicks on every clip, the golden rule (silent 60 ms or more before B's beat 1), B's beat 1 placed to the sample.

## Known weaknesses (honest)

- Nobody has listened; the judge has not run. These numbers say the clips are clean and quiet, not that they are good.
- The level rule is my choice. The only lesson with a scratch over a beat (L12) puts it much louder, so the -6 / -10 dB defaults follow the owner's ear, not a lesson. Through the K cap, the scratch sits 10-11 dB K-weighted under the music; it may now be too quiet to do anything.
- A's bar phase is uncertain (kick on 1 and 3). If it is half a bar off, every "final bar" here ends on A's beat 3, and the drum curve is shifted.
- No vocal curve, so the composer may place scratches over A's vocal. "Call and response" uses only A's kick and snare onsets.
- Call-and-response and the build are inference; no lesson states them.
- The recorded voice is a 0.24 s "uh" cut from a pre-scratched loop, not a clean studio sample. B's first hit is a full-mix slice: scratching a full mix is closer to L15 than to L12.
- The composer's 2-bar phrases have one technique block and a build. The "switch every 1-2 bars" rule shows only in longer phrases (tested on 5 bars).

## Scratch-to-beat level in the lessons (measured 10 Nov 2026)

I downloaded lessons L11-L15 again from release `djai-private-scratch-lessons-20261110`. Their sha256 match MANIFEST-lessons.md. I deleted the MP4s after measuring.

Which lessons have a scratch over a beat:
- **L12** (Mix Elite, a sample-pack demo): yes. It has two music-only passages: a trap beat (808, hats, claps) with scratch hits, at 5.1-12.0 s and 118.4-136.0 s. Some frames in them are beat only (fader gaps). This is the only case I could measure.
- **L11:** text-to-speech narration over a vocal; no clean beat bed.
- **L13:** a dry rapped vocal and narration; no beat audible.
- **L14:** a spoken tag; no beat.
- **L15:** no scratch over a beat. The chops ARE the song (copies of its first hit), so their level is the song's level by construction (measured below).

### Method (L12, no stems available)
- **Frames:** 2048 samples, hop 1024.
- **Classifying frames:** each frame is marked scratch or beat-only by its 1-4 kHz energy, after a 5-frame (about 120 ms) median filter so hats and claps drop out, then 2-cluster k-means.
- **Scratch-only power:** per 1/3-octave band, the mean of the scratch frames minus the mean of the beat-only frames. Each relation below is scratch-only against beat-only.
- **K-weighting:** applied band by band, using pyloudnorm's filter response at each band centre.
- **Zwicker:** ISO 532-1 time-varying loudness (mosqito 1.2.1, `loudness_zwtv`, free field, resampled to 48 kHz), averaged over each frame class.
- **Limits:**
  - One lesson and one beat.
  - A classifier instead of stems. Beat-only frames may hold scratch tails, which would make the scratch look quieter than it is.
  - A sample-pack demo, where the scratch is the product, not a DJ transition.

| Passage | Scratch over beat, 1-4 kHz | broadband | K-weighted (band-wise) | Zwicker: scratch frames / beat-only frames |
|---|---|---|---|---|
| L12 5.1-12.0 s | **+11.6 dB** | -5.3 dB | -2.5 dB | 34.5 / 23.3 sone (+48 %) |
| L12 118.4-136.0 s | **+9.1 dB** | -7.5 dB | -5.0 dB | 35.2 / 26.8 sone (+31 %) |

Our v2 clips, with the same relations taken from the exact stems (scratch alone against beat alone, over the same span):

| v2 clip | 1-4 kHz | broadband | K-weighted (band-wise) |
|---|---|---|---|
| transform | -0.5 dB | -9.0 dB | -7.6 dB |
| flare_2click | -2.4 dB | -8.4 dB | -7.1 dB |
| baby | -1.6 dB | -8.4 dB | -7.0 dB |

**What this shows:**
- By these measures, v2's scratch was already **quieter** against its beat than L12's producer set his scratches: about 10 dB less in 1-4 kHz, and 2-5 dB less K-weighted.
- So the lessons do not explain the owner's "way too loud"; his ear does.
- Likely reasons (my inference, not measured):
  - v2's beat was a sparse synthetic drum loop with almost nothing at 1-4 kHz, so the scratch was alone in the band the ear is most sensitive to.
  - The synthetic vowel is a steady, bright tone.
  - The scratch played without a musical role (his second point).
- L12 is a sample-pack demo, where the scratch is the feature.

**The v3 default is my choice, not a lesson value:**
- The level is set in the 1-4 kHz band against the MUSIC in the same band, over the scratch's span (`band_vs_music_db`, default **-6 dB**), on real songs with full mids.
- Each clip also reports its K-weighted and Zwicker relations.
- The L12 relation (+10 dB in band) is available as a parameter for comparison. It is not the default, because the owner rejected a level that was already below it.

**L15 (song chops, no pitch):**
- Each chop hit is about 60 ms long, one per 16th: onsets 150, 150 and 160 ms apart at 98 BPM.
- The last chop sounds 150 ms (one 16th) before the song's downbeat.
- Their RMS (-14.5 to -16.4 dBFS) equals the song's own first 60 ms (-15.2 dBFS): the same level as the song, unprocessed.

(Raw numbers: `lesson_levels.json`, `lesson_levels2.json` in this folder.)
