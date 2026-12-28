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
6. `lyrics_agent.py` (off; `DJAI_LYRICS_AGENT=dashscope`, never yet run against the service): the published order
   of parts and, when the tags lead nowhere, a title and artist to look up. The gate still decides.

Each section: label, index, start_bar, end_bar, start_s, end_s, first_word_s, certainty (sure / likely /
unsure), level, why, lines (text, times, words, certainty, from). Lyric text stays in the song folder.

First use downloads pinned weights: 350 MB, plus 1.2 GB for each language met.
