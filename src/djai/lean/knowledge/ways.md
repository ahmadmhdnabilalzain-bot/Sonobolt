# A way across every gap

"There is no excuse for him not to give me the perfect mix." The two songs and their order are given, so "another song" is no answer. Each gap has a first
way and a second one. When a way does not hold, take the other one or join two of them; do not give up and do not hand in what does not hold.

**Status.** Nothing here has been played, rehearsed or accepted by ear. Every recipe is the DJ's own combination of pool entries (28 December 2026). A customer's first mixes
join by the regular transition where it can be played (DJAI-521); these recipes are for gaps it cannot cross. The pool itself says that no scratch has been accepted yet. The one part with an acceptance behind it is marked in 8A.

## How to read the recipes

- **Bars.** 0 is the change: beat 1 of the first bar where the new song leads. -4 is four bars before it. Old = the song that leaves, new = the song that comes.
- **Parts.** `voice`, `music`, `beat`. `beat` is drums and bass together. Taking `beat` down takes the music with it, so only the voice is left. Notes without drums come only from a shot or a scratch with part `music`.
- **Tails.** Every echo, riser and swell ends by the bar line it leads into (DJAI-058); cut its tail there.
- **Low swap.** Never one straight line from 0 to -60 on both sides: both would be near -30 half way, which is a hole. Write it over two bars: old `low` 0, -6, -14, then a jump to -60; new `low` -14, -6, 0.
- **Count-in bar (my idea, used often).** `tempo` jumps to the new song's BPM one bar *before* the change, and the old play ends there. That bar holds only shots and scratches. A shot keeps its own speed; its echo with `echo_beats` 1 should fall on the new beat. The floor hears the new tempo before the new song. Declare the bar in `stops`.
- **No loop rides a tempo change.** The owner refused that (`transitions.big-gap-effect`). Every loop here stays at one tempo or ends before the jump.
- **Check for every way.** Play it without scratch and word first. If it falls apart, the way is wrong, not the scratch (`transitions.preflight`, `scratching.rides-on-the-blend`).

## 1. Tempos far apart, same family of groove (92 into 104, 100 into 128)

### 1A. The voice crosses alone
- **When:** the old song has a sung line that ends at 0 and stands clean without its drums; the new one is strong on its first beat.
- **-8:** old whole, own tempo, all the low end. New silent.
- **-4:** the same. No thinning: the fall must be sudden and meant.
- **-2 to 0:** old `beat` to -60 on the 1. The voice finishes its line alone, with a little `voice.reverb`. No low end.
- **0:** the new song at once: own drums, all its low end, its first line or hook. Old gone, tail gone. **+4:** new song untouched.
- **Floor, tempo:** old drums to -2, new drums from 0. `tempo` jumps at 0. The voice fills the two bars; `reverse_swell` lands on 0.
- **Controls:** `moves` beat, `voice.reverb`; `effects` reverse_swell; `meant` beat_away from -2 to 0; `tempo` with two points on bar 0.
- **Rests on:** `transitions.big-gap-breath`, `transitions.big-gap-effect`, `expected.reference-beat-away`, `vocals.let-the-line-finish`.
- **Ruins it:** a voice with drum spill, or a line that ends a bar early. You notice: hiss of old hats, or a wait before the 1.
- **Missing:** nothing.

### 1B. Meet half way (only up to 10 BPM apart: 92 into 100)
- **When:** no line stands alone, both grids are sure, kicks and snares share their places. Over 10 BPM take 10B or 2A (DJAI-304).
- **-24 to -8:** old whole; `tempo` walks 92 to 96 under its voice.
- **-8:** new `beat` in clearly, new `music` at -12, new `low` at -60. Old holds voice, beat and low.
- **-4 to -2:** low swap. Old `music` goes down to -12, its voice sings on.
- **-1:** old last word into `echo`, dead before 0. `uplifter` lands on 0.
- **0:** new voice and music full, old gone. **+4 to +20:** `tempo` walks 96 to 100.
- **Floor, tempo:** both drums from -8, never a bar without beat. Old runs 4.3 percent fast, new 4 percent slow.
- **Controls:** `tempo`, `moves` low, music, echo; `nudge_ms` or `ride` for the kicks; `effects` uplifter.
- **Rests on:** `transitions.meet-in-the-middle`, `groove.usual-tempo-move`, `transitions.regular-first`, `sets.hide-the-tempo-journey`.
- **Ruins it:** a voice that sounds rushed or dragged. You notice it on long vowels, before you notice it on drums.

## 2. Tempos very far apart (92 into 128; 128 into 174; 125 into 90)

### 2A. The count-in bar
- **When:** the old phrase ends on one clear word or hit.
- **-8 and -4:** old whole, own tempo, full low end, to the end of its phrase.
- **-1:** `tempo` jumps. Old play ends. Its last word or snare comes as a shot on beat 1, with echoes on 2, 3 and 4. The new song's own snare joins as a shot on 4.
- **0:** new song whole, on its strongest early line, all its low end. **+4:** untouched.
- **Length:** 1 bar into 128 (1.9 s) and into 90 (2.7 s); 2 bars into 174 (2.8 s), because one is too short to count.
- **Floor, tempo:** old drums to the jump, new drums from 0. The echo is the pulse between; no low end there.
- **Controls:** `tempo` jump; `shots` with hp 150, echo -4, echo_beats 1, echo_feedback 0.5; `effects` uplifter, landing on 0; `stops`.
- **Rests on:** `transitions.echo-out`, `effects.echo-time-by-tempo`, `transitions.cut-on-the-one`, `sets.tempo-islands`.
- **Ruins it:** the echo in the old tempo. You notice: the last repeat and the new kick make a double hit.
- **Missing:** the manual does not say how an echo behaves across a tempo jump. So the shot starts on the jump, never before it.

### 2B. The chord that learns the new beat
- **When:** the old song ends on a held chord or long note, not on a word.
- **-8 and -4:** old whole, to its phrase end at -2.
- **-2 to 0:** `tempo` jumps at -2. One held chord of the old song sounds as a shot (part `music`), chopped once per new beat in the first bar, twice per beat in the second.
- **0:** the chord stops dead; new song whole with drums and low end. **+4:** untouched.
- **Floor, tempo:** no drums and no low end for two bars, 2.8 s into 174 and 3.8 s into 128. Into 90 use one bar: two would last 5.3 s.
- **Controls:** `shots` with part music, hp 150, fade_out_ms; on it `fx` slice.gate, every 1 then 0.5; `effects` roll, landing on 0; `stops`.
- **Rests on:** `effects.gate-the-sustained`, `effects.riser-must-pay-off`, `transitions.big-gap-breath`, `harmony.fine-tuning`.
- **Ruins it:** a chord that rubs with the new song's first notes. You notice: the 1 sounds sour although nothing overlaps. Then take 2A with a snare.
- **Missing:** a piece of `music` at the end of a phrase may carry drum spill; the chord must be heard alone first.

## 3. Rhythms that do not belong together (Latin into pop or house; dabke into Gulf; four on the floor into hip hop)

### 3A. The voice stays, the drummer changes
- **When:** tempos within about 5 BPM, and a line of 1 or 2 bars that is complete, clean and fits the new song's notes.
- **-8:** old whole. **-4:** its line loops over its own drums, so the room learns it.
- **-1:** old `beat` off. The line sounds alone, once.
- **0:** new drums and low end at full weight under the same line. New `music` at -12, new voice silent.
- **+2 to +4:** last word of the line into `echo`, then new `music` to 0. New voice only after the old one is gone.
- **Floor, tempo:** old drums to -1, new drums from 0, never both. One tempo, half way. One bar without beat, held by the voice.
- **Controls:** `loop` 1 or 2 on a play of the old song; `moves` beat, music, voice, echo; `meant` beat_away from -1 to 0.
- **Rests on:** `transitions.rhythms-that-do-not-belong`, `transitions.kind-vocal-loop`, `vocals.voice-over-instrumental-fit`, `sets.arabic-dances-stay-together`.
- **Ruins it:** one bar with both drum patterns. You notice: you cannot clap one step through it. For dabke and Gulf also: a sung note that sits between the new song's notes; then 3B.
- **Missing:** the `kinds` tool refuses a vocal loop only by grid, tempo, metre and notes; whether the line makes sense alone is for the ear.

### 3B. End the dance, start the dance
- **When:** no line fits, or the tempos are apart too (four on the floor into hip hop mostly is: then the count-in bar runs in the new tempo).
- **-8 and -4:** old whole, to a finished phrase at -1.
- **-1:** old last hit on beat 1 as a shot with echo. On beats 3 and 4 the new song's own drum fill, as a shot at full level.
- **0:** new song with its own pattern, all parts, all the low end. **+4:** leave it alone for 8 bars, so the body learns the step.
- **Floor, tempo:** old drums to -1, new fill from beat 3, new drums from 0. Two beats without drums. `tempo` jumps at -1 if needed.
- **Controls:** `shots` with part beat; `echo`, `echo_beats`; `stops`; `tempo`.
- **Rests on:** `phrasing.fill-from-the-song`, `transitions.cut-on-the-one`, `genres.khaleeji-three-three-two`, `floors.salsa-is-cut-not-blended`, `genres.dabke-opening`.
- **Ruins it:** a fill in the old song's rhythm, or a dabke or Gulf song that opens on a free solo. You notice: people start the new step a bar late.
- **Missing:** nothing.

## 4. Keys that rub, tempo and groove fine

### 4A. Drums on drums, one tune at a time
- **When:** the rub is between the melodies, and the old voice ends before 0.
- **-8:** old whole. New `beat` in, new `low` at -60, new `music` at -12 (a trace, as the owner wants it).
- **-4:** old `music` down to -60. Old voice, drums and bass go on.
- **-1:** old voice has finished. Only drums, with the old low end.
- **0:** old out. New low, music and voice all on the 1: here the low end jumps, because two basses in rubbing keys may not cross slowly.
- **+4:** untouched. **Floor, tempo:** both drums from -8, one tempo, no gap.
- **Controls:** `moves` music, low, mid, voice; `effects` uplifter (noise, so no key).
- **Rests on:** `harmony.dip-the-melody`, `harmony.bass-swap-does-not-cure`, `harmony.bass-note-against-chord`, `harmony.drums-have-no-key`.
- **Ruins it:** the old bass note under the new trace of melody. You notice: it growls and stops when you mute one side. Then take another bar of it, or use 4B.
- **Missing:** drums without bass. `beat` holds both.

### 4B. One bar of drums, then the lift
- **When:** long sung notes rub, or 4A still growls. Best when the new song lies one or two semitones higher.
- **-8 and -4:** old whole; no note of the new song.
- **-1:** old voice and `music` off; old `beat` alone with `hp` at 150, so its bass note is gone.
- **0:** new song whole, with all the low end. **+4:** untouched.
- **Floor, tempo:** old drums to 0, new drums from 0. One tempo. One bar without low end, never more.
- **Controls:** `moves` voice, music, hp; `effects` uplifter. If the fit is one semitone away and the voice bears it: `key` 1 or -1 on the new play, and then 4A.
- **Rests on:** `harmony.short-hides-clash`, `harmony.key-lift`, `harmony.shift-limit`, `groove.no-hole-in-the-bottom`.
- **Ruins it:** an echo with a pitch that rings over the 1. You notice: the new song sounds out of tune for its first beat only.
- **Missing:** `key` is one value for a whole play; it cannot glide back later.

## 5. Another metre (six-eight into 4/4)

### 5A. One beat of the new song, four times
- **When:** the new song has one beat with a clean kick and no voice.
- **-8 and -4:** old whole, to the end of its phrase at -1. Nothing laid over it.
- **-1:** that one beat of the new song, looped four times, at the new tempo, full low end: four even steps.
- **0:** new song whole, voice or hook on the 1. **+4:** untouched.
- **Floor, tempo:** old drums to -1, new kick from -1: no bar without a beat. `tempo` jumps at -1. If two big beats of the six already match the new beat within a few percent, keep that pulse and the step survives.
- **Controls:** `loop` 0.25 on a short play of the new song, `moves` voice; `shots` for a last old word on beat 1; `tempo`.
- **Rests on:** `groove.six-eight-and-waltz-do-not-blend`, `genres.maghreb-six-eight`, `sets.odd-metre-corner`.
- **Ruins it:** an old tail in triplets over the four steps. You notice: the steps seem to limp although they are even.
- **Missing:** the score counts four beats in a bar and has no field for metre. How a six-eight song's bars lie on mix bars must be tried first.

### 5B. The last word hangs
- **When:** no clean beat to loop, or the old song ends on a strong held word.
- **-8 and -4:** old whole.
- **-1 to 0:** old `beat` off, the held word alone in a hall; no pulse at all, so no metre.
- **0:** new song whole, on a clear kick. **+4:** untouched.
- **Floor, tempo:** old drums to -1, new drums from 0. One bar without beat, two at most. `tempo` jumps at 0.
- **Controls:** `moves` beat; `fx` reverb.hall with "part" voice; `effects` reverse_swell; `meant` beat_away.
- **Rests on:** `transitions.big-gap-breath`, `effects.mute-only-with-something-in-it`, `transitions.slam-needs-setup`.
- **Ruins it:** a new first bar without a clear 1. You notice: you need a second bar to find the count.
- **Missing:** as in 5A.

## 6. No intro to mix over, or no way out

### 6A. Build the door from the new song's own groove
- **When:** the new song has 4 or 8 clean bars somewhere without voice, in the sound of its first verse; tempo and rhythm fit.
- **-8:** old sings on, with music and low end. New: its own groove, 4 bars twice, voice off, `low` at -60, `music` at -12.
- **-4 to -2:** low swap. Old `music` steps back, its voice stays in front.
- **-1:** old last word ends and goes into `echo`; a new pickup keeps its place in this bar, after that word.
- **0:** the new song's real first bar, with voice, all the low end. **+4:** untouched.
- **Floor, tempo:** both drums from -8; one tempo; no gap.
- **Controls:** a play with `loop` 4 and `moves` voice at -60, then a second play from the real start; `low`, `music`, `echo`.
- **Rests on:** `intros.every-song-gets-one`, `genres.pop-voice-at-the-start`, `intros.same-sound-world`, `harmony.align-chord-cycle`, `vocals.never-two-voices`.
- **Ruins it:** a ghost of the new voice in the loop. You notice: a syllable that comes back every four bars.
- **Missing:** nothing.

### 6B. Take turns: last word, then first word on the four
- **When:** no clean bars, both sides sing, or the grooves do not fit.
- **-8 and -4:** old whole; no new sound.
- **-1:** old voice ends its line by beat 3, wherever that line really ends: move 0 to it. Its last word may bounce once.
- **Beat 4 of -1:** new song starts one beat early, snare and pickup whole; old out during that beat.
- **0:** new voice, drums and low end. **+4:** untouched.
- **Floor, tempo:** old drums to beat 4, new drums from beat 4. No gap. With a tempo difference `tempo` jumps on that beat and nothing overlaps.
- **Controls:** new play with "at" a quarter bar early; `fade_out_ms` on the old; `moves` echo or `fx` pitch.rollout on the last word.
- **Rests on:** `transitions.drop-on-the-four`, `vocals.pickup-and-breath-stay`, `transitions.place-before-technique`, `genres.hiphop-rnb-short-overlap`.
- **Ruins it:** a cut word. You notice: you finish the line in your head after it is gone.
- **Missing:** nothing.

## 7. A beat grid that is not sure, or drifts

No way across: the grid is repaired first. A change that is built on a wrong beat hides a fault under a trick, and it comes back in every bar after it.

## 8. Energy

### 8A. Peak into a quiet song: the drummer stays
- **When:** tempos fit, straight or at half time, and the metre is the same.
- **-8 and -4:** old at its peak, whole, to a finished line at 0.
- **0:** new voice and music. The old drums stay as a one or two bar loop without voice and music, one step softer.
- **0 to +8:** the loop gets softer and duller (-3, then -8 dB). It leaves when the new drums come. If the new song has none, it stays to the first chorus.
- **Low end:** the old loop holds it until the new bass is there; if its bass note rubs, `hp` 150 and let the new bass lead.
- **Floor, tempo:** no bar without beat. One tempo.
- **Controls:** `loop`; `moves` beat, music, voice, level, lp, hp; "time" 2 or 0.5; `trim_db` on the quiet song; `meant` level_jump only if the fall is wanted.
- **Rests on:** `sets.no-calm-after-a-peak`, `genres.drumless-or-ballad`, `transitions.keep-the-level`, `sets.next-verse-holds-the-floor`.
- **Status:** a beat under a quiet song up to its first chorus was accepted by ear, with that song's own music and a made beat, as an intro. With another song's drums it is my idea.
- **Ruins it:** drums that are too big for the voice. You notice: the singer sounds small.

### 8B. Peak into a quiet song: the meant breath
- **When:** the tempos do not fit, or the old drums sound wrong under it.
- **-8 and -4:** old at full force. No early fade.
- **-2 to 0:** old `beat` off on the 1; its voice alone, in a growing room. This is the moment, so make it big.
- **0:** new song from its most known line, with drums if it has them. If not, soft drums from the workshop, in its tempo.
- **+4:** level settles; do not push the song to the peak's loudness.
- **Floor, tempo:** two bars without beat, held by the voice. `tempo` jumps at 0.
- **Controls:** `moves` beat, `voice.reverb`; `trim_db`; `meant` beat_away and level_jump; workshop `drums`.
- **Rests on:** `expected.reference-beat-away`, `sets.waves-in-a-long-set`, `groove.added-kick-is-heard`, `mix.quiet-arrival`.
- **Ruins it:** a slow fade before it. You notice: it feels like the end of the night, not like a breath.
- **Missing:** nothing.

### 8C. Quiet song into the peak: the new drums arrive under the old voice
- **When:** tempos and notes fit; the quiet song leaves room at the bottom.
- **-8:** old voice and music. New `beat` from 1, soft (-10 dB), with its low end if the old song has none.
- **-4:** new drums up to -4 dB. **-1:** new drums off for one bar; the old voice alone ends its line; `roll` rises.
- **0:** new song on its hook, full, all low end at once. **+4:** untouched.
- **Floor, tempo:** new drums from -8; one bar without beat before the landing. One tempo.
- **Controls:** `moves` level, beat, low, music; `effects` roll or uplifter; `meant` beat_away and level_jump.
- **Rests on:** `groove.build-then-bass-returns`, `expected.reference-beat-away`, `effects.riser-must-pay-off`, `sets.one-level-at-a-time`.
- **Ruins it:** full drums already at -4. You notice: the 1 brings nothing new.
- **Missing:** nothing.

### 8D. Quiet song into the peak: the slam with a warning
- **When:** the tempos do not fit.
- **-8 and -4:** old whole, to its last line at -1. Leave it as it is; no beat added.
- **-1:** count-in bar in the new tempo: the new song's snare on 1, 2, 3 and 4, then eighths in the last beat; `uplifter` lands on 0.
- **0:** new song on its strongest early line. **+4:** untouched.
- **Floor, tempo:** the snare is the beat of bar -1; only the low end is missing. `tempo` jumps at -1.
- **Controls:** `shots` with part beat, hp 150 and several places in "at"; `effects` uplifter; `stops`; `meant` level_jump.
- **Rests on:** `transitions.slam-needs-setup`, `effects.roll-short-then-release`, `sets.tempo-islands`.
- **Ruins it:** a new song that starts small. You notice: the build was bigger than what came.
- **Missing:** nothing.

## 9. Two or more at once (tempo, rhythm and key)

### 9A. The new floor first
- **When:** the new song has drums that can stand alone for 4 bars.
- **-8 to -4:** old whole, to a finished phrase at -4. Bar -5: riser, landing on -4.
- **-4:** `tempo` jumps. Old play ends. New `beat` alone, full weight and low end. On its 1 the old last word as a shot, with echoes on the new beats.
- **-2:** a scratch of the new song's first word, or that word as a shot; long rests. New `music` still off.
- **0:** new music and voice on the 1. **+4:** untouched.
- **Floor, tempo:** old drums to -4, new drums from -4: no gap at all. Rhythm and tempo change there, the tune at 0: one thing at a time.
- **Controls:** new play with `moves` music and voice at -60, then 0; `shots` with echo and hp 150; `scratches`; `tempo`; `effects` uplifter.
- **Rests on:** `transitions.rhythms-that-do-not-belong`, `harmony.drums-have-no-key`, `transitions.big-gap-effect`, `scratching.into-the-transition`.
- **Ruins it:** thin new drums. That is the kind of change the owner refused: thin for two bars, then a jump. You notice: `carry` names a valley at -4, or the arms go down there.
- **Missing:** drums without bass; the old word must not rub with the new bass, else use a snare.

### 9B. Stop, sign, start
- **When:** the new song has no drums that stand alone.
- **-8 and -4:** old whole, to a hard, finished end at -1.
- **-1:** count-in bar in the new tempo, only sounds without pitch: old snare on 1 with echo, new snare on 4, a noise riser.
- **0:** new song whole, on its best early line. **+4:** untouched, 8 bars at least.
- **Floor, tempo:** one bar without a full beat. `tempo` jumps at -1.
- **Controls:** `shots`, `echo_beats` 1, `effects` whoosh or uplifter, `stops`, `tempo`.
- **Rests on:** `transitions.cut-on-the-one`, `mix.wide-gap-no-line`, `showcase.silence-is-a-tool`, `sets.known-songs-hold-the-weak-places`.
- **Ruins it:** a second trick on top. You notice: you listen to the DJ and miss the new song's first word.
- **Missing:** nothing.

## 10. The owner's example: a loop, a scratch on top, a smooth change

### 10A. Tempos within a few percent (100 into 103, both at 101.5)
- **When:** grids sure, rhythms share their strong places, notes go together, the new song has one clean word or snare.
- **-16 to -8:** `tempo` walks to 101.5. **-8:** old whole with the low end; new `beat` in, `music` at -12, `low` at -60.
- **-4:** the old voice has finished. Old: one bar loops, no voice. Low swap until -2.
- **-2:** loop shortens to half a bar. Scratch, first phrase: chirps, then the word. New drums and low end carry it.
- **-1:** loop is one beat, thinner and quieter. Second phrase: faster, then the word at its own speed. Fader shut on the second half of beat 4.
- **0:** new voice, music, drums, low end. Loop, scratch and echo gone. **+4 to +12:** `tempo` walks to 103.
- **Floor:** old drums and low to -4, both to -2, then the new ones. Never a bar without beat.
- **Controls:** three plays with `loop` 1, 0.5 and 0.25; `moves` low, voice, music, hp, level; `scratches` with chirp_out, two_beat_tease and one written release; `duck`.
- **Rests on:** `transitions.kind-scratched-change`, `scratching.short-build-into-the-one`, `scratching.forward-drop`, `scratching.level`, `transitions.loop-to-make-room`.
- **Ruins it:** a scratch that does not change, or lies over the drums. You notice: you wait for it to end. Muted, the change must stand.

```
{"bars": 60, "tempo": [[1,100],[17,100],[25,101.5],[37,101.5],[45,103]],
 "plays": [
  {"id":"a1","song":"01","from":25,"at":1,"bars":28},
  {"id":"a2","song":"01","from":53,"at":29,"bars":2,"loop":1,
   "moves":{"voice":[[29,-60]],"low":[[29,0],[30,-6],[31,-14]]}},
  {"id":"a3","song":"01","from":53,"at":31,"bars":1,"loop":0.5,
   "duck":{"under":"scratch 1","depth_db":2,"release_ms":120},
   "moves":{"voice":[[31,-60]],"low":[[31,-60]],"music":[[31,-3]]}},
  {"id":"a4","song":"01","from":53,"at":32,"bars":1,"loop":0.25,
   "moves":{"voice":[[32,-60]],"hp":[[32,200],[33,1500]],"level":[[32,-3],[33,-12]]}},
  {"id":"b","song":"02","from":1,"at":25,"bars":36,
   "moves":{"low":[[25,-60],[29,-60],[29,-14],[30,-6],[31,0]],"music":[[25,-12],[33,-12],[33,0]]}}],
 "scratches": [
  {"at":31,"song":"02","part":"voice","cue_bar":9,"level":0,"spec":{"pattern":"chirp_out","beats":4}},
  {"at":32,"song":"02","part":"voice","cue_bar":9,"level":0,"spec":{"pattern":"two_beat_tease","beats":2}},
  {"at":32.5,"song":"02","part":"voice","cue_bar":9,"level":0,"spec":{"beats":2,"cue_s":0.5,
   "moves":[{"at":1,"beats":1.5,"from_ms":0,"to_ms":887,"shape":"motor"}],"fader":[[1,2.5]]}}]}
```

### 10B. 100 into 128
- **When:** as 10A, but the tempos cannot meet. The loop belongs to the old tempo, the last scratch to the new one: the same word on both sides leads the ear over.
- **-8:** old whole, 100 BPM, ends its line at -4. New silent.
- **-4:** old: one bar loops, no voice, full drums and low end. **-3:** first scratch over it, slow and plain: chirps, then the word.
- **-2:** no scratch. Loop is half a bar, then rolls in eighths; the low end thins only in the last two beats.
- **-1:** `tempo` jumps to 128, loop gone. Old snare on 1, its echoes on 2, 3 and 4. Second scratch in the new tempo: two beats of tease, then the word, shut on the second half of beat 4.
- **0:** new song whole on that word, all its low end. **+4:** untouched.
- **Floor, tempo:** the loop to -1, then one bar (1.9 s) without a full beat, held by echo and scratch; new drums from 0. No tempo ride.
- **Controls:** `loop` 1 and 0.5, `roll`, `moves` hp, voice; `shots` with echo; `scratches`; `effects` uplifter; `stops`; `duck`.
- **Rests on:** `transitions.big-gap-effect`, `scratching.into-the-transition`, `transitions.echo-out`, `expected.scratch-belongs`, `scratching.where-it-fits`.
- **Ruins it:** the last scratch still in the old tempo, or the loop dragged up to 128. You notice: you cannot nod along in bar -1. The owner's own red light: no scratch *over* four on the floor at 120 to 145, so it ends before the 1.

```
{"bars": 56, "tempo": [[1,100],[32,100],[32,128]],
 "plays": [
  {"id":"a1","song":"01","from":25,"at":1,"bars":28},
  {"id":"a2","song":"01","from":53,"at":29,"bars":2,"loop":1,
   "duck":{"under":"scratch 1","depth_db":2,"release_ms":120},"moves":{"voice":[[29,-60]]}},
  {"id":"a3","song":"01","from":53,"at":31,"bars":1,"loop":0.5,
   "roll":{"at":31.5,"beats":2,"slice":0.5},
   "moves":{"voice":[[31,-60]],"hp":[[31,20],[31.5,20],[32,250]]}},
  {"id":"b","song":"02","from":9,"at":33,"bars":24}],
 "shots": [{"song":"01","part":"beat","from":53.25,"beats":0.5,"at":[32],"level":0,
   "hp":150,"echo":-4,"echo_beats":1,"echo_feedback":0.5}],
 "scratches": [
  {"at":30,"song":"02","part":"voice","cue_bar":9,"level":0,"spec":{"pattern":"chirp_out","beats":4}},
  {"at":32,"song":"02","part":"voice","cue_bar":9,"level":0,"spec":{"pattern":"two_beat_tease","beats":2}},
  {"at":32.5,"song":"02","part":"voice","cue_bar":9,"level":0,"spec":{"beats":2,"cue_s":0.5,
   "moves":[{"at":1,"beats":1.5,"from_ms":0,"to_ms":703,"shape":"motor"}],"fader":[[1,2.5]]}}],
 "effects": [{"at":33,"kind":"uplifter","beats":4,"level":-8}],
 "stops": [[32,33]]}
```

Both scores are sketches: the booth takes them as written (checked on made-up songs of 100, 102 to 104 and 128 BPM), and neither has been played. The change is mix bar 33. Song numbers, song bars, `cue_bar` and `cue_s` are placeholders. In 10A the new song has an 8-bar intro; in both its first line starts at song bar 9 and the word lasts about 0.7 to 0.9 s. Cue the scratch where the word really starts.

**Missing for the scratch:**
- A scratch has no written low cut. Take a word or snare without low end.
- `duck` takes one scratch, not two.
- The manual does not say whether one scratch may cross a tempo jump, so each stays on one side.

## The table

| Gap | First way | Second way | What decides |
|---|---|---|---|
| 1. Tempo far, same groove | 1A voice crosses alone | up to 10 BPM: 1B meet half way. Over 10 BPM: 10B, or 2A without a scratch | A sung line that stands alone; then the size of the gap |
| 2. Tempo very far | 2A count-in bar | 2B chopped chord | Old song ends on a word or hit, or on a held chord |
| 3. Rhythms do not belong | 3A voice stays, drummer changes | 3B end one dance, start the next | Tempos near and a line that fits |
| 4. Keys rub | 4A drums on drums, one tune | 4B one bar of drums, then the lift | Melody rubs, or long sung notes and bass rub |
| 5. Other metre | 5A one new beat, four times | 5B the last word hangs | A clean beat to loop |
| 6. No intro, or no way out | 6A door from its own groove | 6B first word on the four | Clean bars without voice |
| 7. Grid unsure | repair the grid | | |
| 8. Peak into quiet | 8A the drummer stays | 8B the meant breath | Tempos fit or not |
| 8. Quiet into peak | 8C new drums under the old voice | 8D slam with a warning | Tempos fit or not |
| 9. Several at once | 9A the new floor first | 9B stop, sign, start | New drums that can stand alone |
| 10. Loop and scratch | 10A over a blend | 10B loop, then count-in bar | Tempos within a few percent or not |

## Five questions, in this order

1. **Can I trust both beats, and do they count the same?** Grid unsure: repair it, then ask again. Other metre: 5. Until this is a yes, nothing overlaps.
2. **Can one tempo hold both?** Up to 10 BPM, straight or at half time: yes. More than 10 BPM: a jump, so 1A, 2 or 10B.
3. **Can one body dance both rhythms?** Lay kicks and snares side by side. No: never both drums at once, so 3. If question 2 was a no as well: 9.
4. **What can sound across the change without a fight?** A finished line, a held chord, a clear hit, or only drums. This picks the first or the second way. Notes rub: 4. No free bars: 6.
5. **Where must the floor be after the 1?** Higher, level or lower: 8 sets the size of the landing. Only then ask whether a scratch adds something (10). If the change does not stand without it, go back to question 4.

## What working DJs say (pages read on 28 December 2026)

- **A loop as the carrier.** Two DJs loop the playing song and ride its tempo up or down until the next beat fits (blog.pioneerdj.com, how DJs think about tempo and
  genre). The owner refused this for our mixes (DJAI-304): here a loop stays at its own tempo.
- **Slide, then jump.** One DJ slides the tempo over about eight bars, then jumps fast the other way (same page). Another uses mixer effects on
  the last moments, so that the new song's beatless intro grows out of them: 5B, 1A.
- **The echo in the new tempo.** Tap the new tempo first, then echo the old song's last beat and enter (digitaldjtips.com, echo out any BPM): 2A.
- **No intro.** Loop 4 to 16 beats of drums from a part that does not sound abrupt, or snap over on a first beat (djtechtools.com, mixing songs that don't have a DJ intro): 6A, 6B.
- **Not found:** a scratch DJ who explains how a loop with a scratch on top is built, and anything on Arabic or Latin rhythms into pop or house. 10A, 10B and 3 are ours alone.
