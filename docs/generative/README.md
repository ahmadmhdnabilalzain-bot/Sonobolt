# `djai.lean.generative`: groundwork for generated layers

Built 16 November 2026 after reading four public generation projects as lessons (DJAI-299; notes and licences in
`docs/research/generative-LESSONS.md`). Three small modules. No model, no weights, no GPU, no network. The watermark is wired into the render path behind a setting that is OFF by default (below); the other two are not wired.

Distinguish: **implemented** (code and 66 tests pass), **measured** (on synthetic audio made inside the tests) and **listening accepted**
(nobody has listened to any of this).

## `watermark.py`: a keyed mark for the delivered mix

Puts a 24-bit job number (plus 8-bit CRC) into a mix so a file found elsewhere can be traced to the job that made it. Only the holder of
the secret key can mark or read. Our own method, no learned model.

```python
from djai.lean.generative import watermark as wm
marked, report = wm.embed(pcm, 44100, key=b"...secret...", job=123456)       # (frames, 2) float32; report has signal_to_mark_db, peak_change_db
found = wm.detect(audio, rate, key=b"...secret...")                          # found.present, found.job, found.score
```

How it works: Hann frames of 2048 samples (hop 1024). For each FFT bin between 1.5 and 11 kHz, the magnitude is multiplied by
`1 + 0.05 * pattern`, where the pattern is the sum of 32 keyed plus/minus-one chip sequences, one per payload bit, with each bit's sign
chosen by the bit. The pattern repeats every 32 frames. Detection works without the original: it takes each bin's log-magnitude, removes
the mean of the same bin two frames before and after (which cancels steady music), folds the result modulo 32 frames, and correlates with
every bit's chips at all 32 frame shifts and 8 sub-hop offsets. The score is the mean absolute z-value across bits (noise alone: 0.8).
Present means score at least 1.5 and a valid CRC. Blocks of about 95 s keep memory flat, so a long mix is fine; detection reads only the
first 240 s by default.

Measured on 30 s synthetic music (chords, kick, hats, noise floor), in `tests/test_lean_generative_watermark.py` and a scratch run:

| Test | Score (noise 0.8) | Read? |
|---|---|---|
| marked, untouched | 2.9 | yes |
| 320k MP3 / 128k MP3 | 2.9 / 2.4 | yes |
| gain -12 dB, polarity flip, mono mixdown | 2.9 | yes |
| cut at an odd sample (12345) | 2.9 | yes |
| white noise 35 dB below the mix | 2.2 | yes |
| 16 kHz low-pass; 44.1 to 48 to 44.1 kHz | 2.9 | yes |
| 10 s cut / 10 s cut of 128k MP3 / 5 s cut | 1.6 / 1.3 / 1.0 | yes / no / no |
| 1 % and 2 % speed change | 0.8 | **no** |
| unmarked (12 signals), wrong key (8) | max 0.9 | correctly absent |
| strength 0.03 / 0.08 (default 0.05) | 1.7 (CRC failed) / 4.7 | no / yes |

Signal-to-mark was 50 dB on this test mix (the test mix has little energy above 1.5 kHz; real mixes will be nearer 30-40 dB, which is
exactly why strength must be heard). Speed: 600 s of audio marked in 8 s (peak memory 1.3 GB including the test signal); first 240 s
read in 6 s.

**Limits.** Not tried on real mixes or by ears. Does not survive time-stretch, pitch shift, varispeed, a band cut through
1.5-11 kHz, heavy noise, or re-recording. It is provenance for a delivered file, not copy protection, and a determined person holding the
same mix with different job numbers can compare the copies and weaken the mark (collusion). It marks our output and says nothing about rights in the songs inside.

**Payload is the invoice number (DJAI-301).** The owner chose to keep the number already on the invoice, `DJAI-YYYY-NNNNNN`
(`invoices.py`, `_next_number`: per-year counter, six digits). `watermark.payload_for_invoice(number)` and `invoice_from_payload(p)` map it to the
24 payload bits: 4 bits of year (2026 to 2041) and 20 bits of sequence (1 to 1,048,575 a year; the six-digit pad stops at 999,999).
Lossless inside those limits, round-trip tested; a number outside them (another year, sequence 0, 1,048,576 and over, another shape) raises
`ValueError`, and the delivery then goes out unmarked with the reason logged. The payload was not widened, so the robustness numbers above are
unchanged. The limit that matters: after 2041, or past 1,048,575 invoices in one year, the mapping needs a wider payload and a re-measure.

**Wired in** (`marking.py`; `mix/render.py::_master_files`; `web/pipeline.py::JobRun.render`). After the master limiter and before the MP3 encode,
the render marks `mix.wav` in place in 95 s blocks (memory flat; marking equals a whole-file pass to 1e-3, tested), then runs the master's
own true-peak clamp so the WAV stays under the -3 dBTP ceiling; the MP3 encode's existing ceiling correction runs after that as before. The invoice
number comes from `job["invoice"]["number"]`. Every render round of the revise loop is marked the same way. A failure to mark (bad key,
unusable invoice number, disk, anything) is logged and the mix is delivered unmarked; the limiter row of `mix_report.json` gains a `watermark`
entry (`marked`, `strength`, or `marked: false` and the error type) only when marking was asked for. Cost: about 1.3 s of CPU per minute of audio, in the render.

| Setting | Meaning |
|---|---|
| `DJAI_WATERMARK=1` | switch on (default off: nothing is imported, the render is unchanged) |
| `DJAI_WATERMARK_STRENGTH` | default 0.05; accepted 0.01 to 0.2 (outside it, marking is skipped and logged) |
| `DJAI_WATERMARK_KEY_FILE` | path of a file holding the secret key (preferred) |
| `DJAI_WATERMARK_KEY` | the key itself, only if a file is not possible |

**Reader.** `DJAI_WATERMARK_KEY_FILE=/path/to/key python -m djai.lean.generative.watermark read FILE` prints `DJAI-2026-000123 (score 2.63, noise alone
about 0.8)` or `no mark (score ...)`. It reads any file ffmpeg can decode. With no key it exits 2 and prints no secret.

**Needs the owner.**
1. Strength, by ear, on real mixes, before switching on in production (try 0.03, 0.05, 0.08 with `DJAI_WATERMARK_STRENGTH`; 0.03 is too weak on
   30 s, 0.08 is stronger proof). Nobody has listened yet (DJAI-089).
2. The key. Make it once on the server and keep a copy where the backups are, not in Git or chat, for example
   `python -c "import secrets; print(secrets.token_hex(32))" > /etc/djai/watermark.key && chmod 600 /etc/djai/watermark.key`, then set
   `DJAI_WATERMARK_KEY_FILE=/etc/djai/watermark.key`. Lose the key and every earlier mark is unreadable; change it and older files read as "no mark".
3. Privacy: the invoice number names the order, so a file found elsewhere leads to a customer through the invoice record. DJAI-157 deletes customer
   data when the mix is ready; keeping invoices (tax records) keeps that link. That is the owner's decision; this change follows DJAI-301.

**Limits of the wiring.** Tested on synthetic audio only: the invoice number read back from a 320k MP3 encoded from the marked WAV (score 2.6 on 30 s).
A very short mix reads less surely (see the clip table). Not run end to end through a real render with real songs.

## `leadsheet.py`: melody, chords, drums on a tempo-free grid

One step is one sixteenth note of the song's own beat grid. A `LeadSheet` holds melody notes `(onset, midi, length)`, chords
`(onset, length, name)` and drum hits `(onset, kind)`, with `bpm` as a label only. Views: `chord_chroma()` (steps x 12), `melody_roll()`
(steps x 128 x onset/sustain), `melody_contour()`, `drum_grid()`. Edits: `only("chords")` (a partial condition), `transposed(n)`,
`cropped(start_bar, end_bar)`. Files: `to_midi()` and `from_midi()` (our own small reader and writer; tracks named melody, chords,
drums, so it round-trips exactly; any other file is read by channel, drums on channel 10), `dumps()` and `from_dict()` (JSON, no lyrics).
`render()` plays it as plain tones for checking only.

Builders: `from_text_chords("Am F C,G | N Em7")` (bars split by space or `|`, chords in one bar by commas); `from_music_analysis(result)`
from `music.analyze_track`'s saved result; `drums_from_stem(pcm, rate, beats)` for kick, snare and hat from a drum stem.

```python
from djai.lean.music import analyze_track
from djai.lean.generative import leadsheet as ls
sheet = ls.from_music_analysis(analyze_track("tracks/05"), bpm=124)
sheet.drums = ls.drums_from_stem(drum_pcm, rate, beats)
open("05.mid", "wb").write(sheet.to_midi())            # open in FL Studio, fix it, read it back with LeadSheet.from_midi
```

Measured (synthetic): the engine's own chord and melody finders gave Am-F-C-G for 8 bars of synthetic harmony and the exact lead notes,
which landed on the right steps and survived a MIDI round trip. Drum stem of kick, snare and hat on the 16th grid: 63 of 64 hits found
on the right step with the right kind (the miss was a hit at sample 0, which the onset detector cannot see), 4 extra detections.
Hostile MIDI bytes (truncated, wrong header, oversized, running-status misuse) raise `ValueError`.

Limits: melody is the lead vocal contour (octave errors, rap is rough); chord quality beyond root and major or minor is weak (see
`music/chords.py`); drum kinds are three crude frequency bands (under 150 Hz kick, 150 Hz to 2 kHz snare, over 5 kHz hat); chords with the same
notes (Csus4 and Fsus2) are told apart only by the lowest note.

## `gridlock.py`: put a layer on our bars, or say it cannot be done

`plan(gen_downbeats, ref_downbeats)` pairs each generated downbeat with the nearest reference downbeat inside a tolerance (default a
quarter of a bar), keeps the nearer when two want one, drops (does not pin) crossing pairs, and reports matched share, the least and
most stretch any piece needs, and `ok` (at least 70 % matched, every piece between 1/1.15 and 1.15) with plain reasons when not.
`lock(pcm, rate, plan)` warps with `stretch.warp`: resampling for ratios within 2 % of 1, Rubber Band beyond. `alignment_error_ms` measures
the result.

Measured (synthetic click tracks, 12 bars): a layer 1 % fast and 120 ms late landed within 0.02 ms of the reference (it was up to 120 ms
off); a layer 5 % fast through Rubber Band landed within 3 ms. Limits: needs correct downbeats on both sides, cannot fix a wrong bar
count, more than about 10 % stretch damages audio. Tested only on clicks.

## Tests

```
python -m pytest tests/test_lean_generative_watermark.py tests/test_lean_generative_leadsheet.py tests/test_lean_generative_gridlock.py -q
```

About 30 s. Needs `ffmpeg` for the MP3 and Rubber Band tests (they skip without it). Existing tests of what these import
(`test_lean_music.py`, `test_lean_grid.py`, `test_lean_architecture.py`) pass alongside.
