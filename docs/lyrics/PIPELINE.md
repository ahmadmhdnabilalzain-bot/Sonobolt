# Lyrics and sections: how it runs (DJAI-569)

    python -m djai.lean.structure.folder SONG_DIR [--recording FILE | --title T --artist A] [--lyrics FILE]

writes `SONG_DIR/structure.json` from a booth song folder (`song.json`, `vocals`, `drums`, `bass`, `other`).

1. Text: `--lyrics`, else LRCLIB by title and artist (`DJAI_LYRICS_REF`), up to three candidates.
2. `structure/place.py`: two models each place the lines on the voice part by forced alignment
   (`structure/acoustic.py`, `structure/ctc_decode.py`); lines may be cut or sung again.
3. Gate: a text is used only if the two agree on enough of it in this recording. No second model for the
   language: the transcribed words decide and no line is called sure.
4. Words heard that no line accounts for stay as "heard" lines; no text at all: heard lines only.
5. `structure/parts.py`: blocks from the text's stanzas, repeats and rests; names from what comes back;
   start bars on the four-bar phrase read from drums, bass and harmony.
Borders and names (28 Dec 2026): borders come from the repository's music section finder (`structure/borders.py`,
`DJAI_LYRICS_BORDERS=words` turns it off), a change of name it missed gets a border of its own, and every part is
then named by `structure/naming.py` (how its lines return, level, singing, place). Both were fitted on 16 of the
owner's songs.

6. `lyrics_agent.py` (off; `DJAI_LYRICS_AGENT=dashscope`, never yet run against the service): the published order
   of parts and, when the tags lead nowhere, a title and artist to look up. The gate still decides.

Each section: label, index, start_bar, end_bar, start_s, end_s, first_word_s, certainty (sure / likely /
unsure), level, why, lines (text, times, words, certainty, from). Lyric text stays in the song folder.

First use downloads pinned weights: 350 MB, plus 1.2 GB for each language met.

## The examiner's command

    python -m djai.lean.structure.answer --fetch                        # once, online: every pinned weight
    python -m djai.lean.structure.answer --audio F.wav --reference REF.json --out A.json [--voice V.wav]

Offline, CPU. The voice is our splitter's vocal head (Mega53, about 5.5 times real time on four cores) or `--voice`.
Takes the beats, and the second model by the text's script (Arabic, Devanagari) or the language heard. Needs the engine's dependencies plus `transformers`, `onnxruntime`,
`faster-whisper` and `beat_this`. Expect several minutes a song on four cores: the transcription of words outside
the text is the slow part. Section labels: prechorus and bridge come out as `other`, instrumentals as `break`.


## Finding the text (DJAI-571)

Title and artist from the tags, else from the file name. `structure/find.py` asks LRCLIB for the title alone, the
artist alone and the common Arabic spellings; if nothing passes the gate, the hits are ranked again by the words
heard. A title filed only in another script than the tags use, by an artist filed likewise, is still not found.

## In song preparation (booth/deck.py)

`deck.make(..., sections=True)`, which `booth.intake` uses, ends with `structure/prepare.py`: the reader runs on the
folder's `vocals.npy` (the splitter's measuring vocals after the remake, so times are on the song's own grid) with the
transcription already made. When a published text passes the gate it replaces `structure.json` and `words.json`; else
the earlier ones stay and `song.json` gets one warning, as it does for a missing model or a refused network. A
`words.json` written as `{"approved": true, "words": [...]}` (or `"corrected"`) is never overwritten.
`DJAI_LYRICS_STRUCTURE=off` switches it off.

Cost, measured once (28 Dec 2026, one 147 s song, four CPU cores, weights already there): 88 s more, 4.7 GB peak
memory for the step's process (0.5 GB before it).

## In a customer's job (web app)

`web/engine.py structure` runs the old reader first, then `structure/prepare.read_track` on the splitter's vocals and
the analysis's bar lines. `structure.json` is replaced only when a published text passes the gate and the mix planner
can plan an edit from the result. Weights live in `DJAI_ALIGN_WEIGHTS` (`/data/models/align` in the image).

## The DJ names the parts (off)

`structure/dj_names.py`, switched on with `DJAI_LYRICS_DJ_NAMES=on` and `DJAI_DJ_MODEL`: one closed-book call a song
(`structure/dj_doors.py`): `DJAI_DJ_VIA=client`, the default, uses the signed-in `claude` command; `api` uses the key in
`ANTHROPIC_API_KEY` (no key, no call). Each song's record keeps what its call cost under `dj`. **Switched on, the first words of every
sung line leave the machine**, to that model. No answer, or one out of form: the classifier's names. Figures and price:
`MEASURED.md`.

Songs already read are renamed without hearing them again (writes `structure-dj.json` beside `structure.json`, Arabic
songs too, with the brief's extra Arabic rules):

    DJAI_LYRICS_DJ_NAMES=on DJAI_DJ_MODEL=... python -m djai.lean.structure.dj_again SONG_FOLDER...

## Open before launch: settings chosen on research sets (DJAI-240), listed 28 Dec 2026

The rule: research data compares and scores; it does not set what ships. Found by reading the code's own notes and
measurement docs; a setting with no recorded source may be missing. **JamendoLyrics:** annotations MIT (the set's own
licence file); the songs carry their own Creative Commons licences, most of the 79 with NC (non-commercial).

In order of expected effect on what a customer sees:

| Setting | Where | Chosen on | What a re-choice on the owner's songs needs |
|---|---|---|---|
| Decoder: jump 3, skip 2, blank bias 4 | `structure/ctc_decode.py` | 14 JamendoLyrics songs, tune half (4 of them later found to be the exam's) | line starts of known time on the owner's songs: none exist, someone has to mark some |
| Second look over unconfirmed stretches, stretch of 4 s | `structure/place.py` | 34 JamendoLyrics songs, tune half, with moved parts | marked line starts, as for the decoder |
| Filler margin 2; voice gate -35 dB, cost 10 | `ctc_decode.py`, `acoustic.py` | not recorded apart; in use since the first 14 songs | as for the decoder |
| "sure" within 0.1 s, "likely" within 0.5 s | `structure/place.py` | no choice recorded; 0.5 s is the pass mark's tolerance | marked line starts, to read how often each grade is right |
| `calibrated_onset` numbers | `structure/onsets.py` (the older heard-words reader) | 495 line starts of JamendoLyrics songs 31-40, no held-out set | word starts marked on the owner's songs |
| Line-start cue weights (`line_starts_dp`) | `structure/asr_lines.py` (same reader) | 40 songs: 01-30 with LRCLIB lines, 31-40 JamendoLyrics | line breaks of the owner's songs from their published texts; can be done now for those with text |
| Key finder's weights | `analysis/key_model.py` | tuning halves of Freesound Loop Dataset (CC0 / CC BY 3.0) and AAM and others, `docs/analysis/measurements/key.md`: free for commercial use, but research sets | key labels for the owner's songs from somebody who can tell |

Chosen on the owner's songs, so not open: the wrong-song gate (re-chosen 28 Dec, 4 lines and 20 %), the border finder's and the name classifier's weights, the line-end settings.
`HEARD_MIN` (`structure/find.py`, 0.25) has no recorded source. The stem-quality gates (`stem_gates.py`) name a
"tune half" of true stems; which set, I did not check.

## A published text with part labels (DJAI-668)

`structure/labelled.py`: plain text with a label line per part (`[Verse]`, `Pre-Chorus:`, `المذهب`), an optional line of
who sings, then the words; from any source. `python -m djai.lean.structure.folder SONG --lyrics FILE` uses the labels:
each sung line is matched to one published line in order (repeats and cuts allowed), and the label names the part. Parts
with no matched line keep the reader's name and say so. Tested on made-up songs only.

