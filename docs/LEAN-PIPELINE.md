# Lean mixing pipeline (`djai.lean`)

Started 3 November 2026 under DJAI-049/050/051: one direct path from ordinary
recordings to a beat-aligned DJ mix, replacing the receipt-heavy development
adapters for new work.

## Run

```sh
python -m venv .venv && . .venv/bin/activate      # Python 3.11–3.12
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install demucs beat-this faster-whisper librosa soundfile soxr scipy numpy matplotlib
# FFmpeg with librubberband must be on PATH

python -m djai.lean.cli mix SONG1.mp3 SONG2.mp3 SONG3.mp3 --work WORK_DIR --out OUT_DIR
```

Outputs: `mix.wav` (float), `mix.mp3` (320 kbps), `prepared_N_*.wav` (each
song with its generated intro), `mix_report.json`. Per-track analysis is cached
in `WORK_DIR/<song stem>/` (stems, beats, ASR, `analysis.json`).

## What each stage does

| Stage | Method | Requirement IDs |
| --- | --- | --- |
| Stems | HTDemucs (drums/bass/other/vocals), local CPU | DJAI-027 |
| Grid | Beat This! `final0`; constant-tempo fit when residual < 25 ms, else raw beats; bar phase = modal downbeat position | DJAI-006/011 |
| Lyrics | faster-whisper `large-v3-turbo` on the vocal stem, no VAD (VAD drops sung passages); language voted over the five loudest 30 s windows | DJAI-018/043 |
| Choruses | 8-bar windows scored by beat-synchronous chroma similarity + repeated-word overlap + loudness + vocal activity; adjacent windows merged; boundaries refined to bars whose words repeat, snapped to the 4-bar phrase grid from the first vocal bar, rounded to 8/16 bars while still sung | DJAI-047 |
| Exit | End of chorus 2; moved one bar later when a held note crosses the bar line and dies inside the next bar | DJAI-003 |
| Intro | Best 4-bar same-song donor (steady drums, bar-to-bar rhythmic repetition, low vocal bleed), repeated twice, drums + bass + restrained OTHER, final-bar roll/lift from the song's own drums (`intro_audio.make_intro`); joins the original at its first sustained vocal bar; vocal pickup carried from the vocal stem | DJAI-011..016 |
| Overlap | Incoming intro covers the final 8 bars of the outgoing chorus 2, audible from bar 1 (−4.4 dB) and full by bar 4; 150 Hz crossover moves the bass gradually (equal power) from the outgoing to the incoming song over bars 1–6, so bar 7 onward is incoming bass only; the outgoing song fades out completely over bars 7–8; outgoing vocal faded before an incoming pickup if they would collide. `--style outro` instead puts the incoming intro under the outgoing song's 8-bar outro | DJAI-002/003/004/052 |
| Tempo | Midpoint BPM, pairs at most 10 BPM apart. Outgoing ramps slowly (16 bars) and is exactly at the midpoint when its chorus 2 starts, holding through the overlap; incoming plays the overlap at the midpoint and returns slowly (16 bars) afterwards. Changes ≤ 2 % use libsoxr resampling (pitch follows, ≤ 35 cents); larger ones use Rubber Band (pitch kept) | DJAI-005/053 |
| Ending | Last song: after chorus 3 (when detected) an 8-bar outro from its intro bed; otherwise plays to its end | DJAI-022/023 |
| Level | Per-song channel trim to the median integrated loudness (±6 dB), then one uniform master gain to −3 dBTP, re-checked on the MP3. No compression or limiting | DJAI-026 |

## First real result — 3 November 2026

Say It Right (117 BPM) → 3 Daqat (118) → Sapés comme jamais (120), from the
playlist #24 private inputs. 7:58 mix.

* Choruses found: Say It Right bars 32–48 and 64–80 (1:06, 2:12); 3 Daqat
  31–47, 63–79, 103–119 (ASR language Arabic); Sapés 19–35, 51–75. Say It
  Right's exit was checked against word timings (last chorus word ends
  2:42.5, the bridge starts 0.4 s after the 2:44.5 downbeat).
* 3 Daqat's last chorus word is held 0.8 s across the bar line; the sustain
  rule moved its exit one bar later.
* Independent checks on the rendered file (fresh Beat This! pass): no
  irregular beats through either overlap; detected downbeats within 5.6 ms and
  3.5 ms of the planned handovers. Vocal-stem overlap between decks: 0.0 s.
  WAV/MP3 true peak −3.1 dBTP.
* Master gain −7.55 dB, set by 3 Daqat's own +2.6 dBTP master (after its
  +1.9 dB loudness trim), not by the transitions. Without a limiter the whole
  mix is therefore about −17 LUFS.
* Each handover drops 3–4 dB RMS because the incoming song enters at its first
  verse, which is quieter than the outgoing chorus.

Not established: listening acceptance, chorus accuracy beyond these three
songs, behaviour on irregular-meter or tempo-changing recordings, and
residual-vocal absence in the intro beds.

## Tests

`tests/test_lean.py` — synthetic checks of grid maths, crossover reconstruction,
plan timing/meet tempo/refusal, vocal-overlap measure, token handling, chorus
search on a synthetic verse/chorus song, and exact copying/lengths in `warp`.
