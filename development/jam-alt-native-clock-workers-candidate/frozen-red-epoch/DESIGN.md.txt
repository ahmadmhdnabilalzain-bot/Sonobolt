# Shared native decoded clock worker adoption — causal RED only

Actual repaired pair passed voice then failed lyrics canonical timeline (outer8af2c61b...,41.626s607.39MiB, zero predictions/scores). Native9550086/44100 is216.555238 rounded, container216.607347 contains52ms padding. AUDIT.json classifies all remaining worker/probe comparisons and consumers with exact source identities.

The minimum batch owns only four private copies: shared lyrics (all3backends), sound, forced Turbo probe, voice probe. They are currently byte-exact production; no fixes or tolerance changes made. Shared native helper is owned separately under .runtime/staged-native-clock-contract/audio_candidate.py. Tests may import its literal source and inject only its new function into real djai.audio; old RED workers do not call it, so its stub cannot mask their feature failures. After its earned repair, the same injection is the actual shared implementation, never a fake timeline oracle. Root must freeze that external source epoch with each remote gate.

## Cases

16 total: three lyric gapless features, three unchanged20ms-shortfall negatives, three WAV-backed source-mutation controls (native clock equality isolates source identity from the padding defect), one small canonical-shortfall/unknown-tail feature, sound native-clock feature and genuine after-classifier source mutation, forced Turbo native-clock feature and20ms negative, voice-probe native-clock feature and20ms negative. Static expected7feature failures9controls; actual RED is authoritative. Real libmp3lame gapless encoding and FFmpeg native/canonical decoding plus baseline are used on44,117 samples at44.1k.440Hz synthetic tone ensures actual original vocal/rms gates reach the explicitly substituted learned decoder. Learned transcription outputs empty candidates: uncertainty remains, no accepted invented text. No acquired media/model/annotation, no processor quality assertion.

## Adoption contract after actual RED only

Call audio.native_decoded_timeline(path, expected_sha256=original) once per worker. Use returned six-decimal source_duration_seconds for source artifact/lyrics-vocal associations; use exact source_timeline.duration_seconds for existing20ms canonical check. Retain nested original frame/rate/channels/method/container evidence. Keep actual canonical frames/duration as their own geometry, not rebaseline source to them. Lyrics final window must expose any short tail by uncovered region. Preserve all source/canonical/model/vocal SHA checks, bounds, ASR policies and thresholds; generic downstream validators unchanged. No production/default family changes or extra lifecycle layer.

Root command: PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest --import-mode=importlib -q .runtime/staged-native-clock-workers/test_native_clock_workers.py

No local tests, target imports, model/decoder execution, cloud jobs, downloads or Git changes were performed while building this packet.
