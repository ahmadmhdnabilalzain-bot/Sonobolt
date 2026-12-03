# Mashup scorer (`src/djai/lean/mashup.py`)

Built in on the owner's word of 3 Dec 2026: "keep the mashup built in, we might use it later" (to be logged in the ledger and checklist by the coordinator). No product uses `rank_pairs` yet. Mix may use `transition_clash` as a check; it is **not** wired into `mix/`.

Source idea: ClubCraft `analysis/src/mashup.rs`, study item M14 (`docs/research/OWNER-REPOS-STUDY-2-DJTOOLS.md`). Read as data; the code here is our own and every number is our own starting value.

## What it measures

Everything is a **hand-set heuristic on a 0..1 scale, not a probability**, checked on synthetic stems only. Nobody has listened to a pairing it ranked. Per-bar inputs come from the stems (`analyse(...)`): chroma of vocals, bass and melody (`ears.common.chroma`), and levels in dB, including the melody in 300-3400 Hz.

| Component | Method |
|---|---|
| harmony | Vocal chroma against the instrumental's bass (45 %) and melody (55 %) chroma through a directional interval table (how far above an instrumental note the vocal sits), then a linear map to 0..1. Weighted by how clearly the vocal sings in each bar. |
| harmony_min | The weakest four-bar stretch of the same bar scores. |
| masking | Melody louder than the vocal in 300-3400 Hz, per bar, clamped 0..1, vocal-weighted. |
| residual_vocals | The instrumental track's own vocal stem still audible (bleed), vocal-weighted. |
| fit | `0.65 harmony + 0.35 harmony_min - 0.20 masking - 0.05 residual` |
| placement | How full the instrumental is under the phrase (bass + melody + drums level against its loudest bar). |
| phrase | How strongly the vocal sings across the phrase. |
| heuristic | `fit x (0.15 + 0.85 placement) x (0.4 + 0.6 phrase) - cost`. Scaling, not adding, is what stops a near-empty intro winning: almost any vocal is "consonant" over one held note. |
| cost | `((abs(ratio - 1) / 0.06)^2) x 0.08 + 0.05 x abs(key shift)`; tempo within 6 % of 1x, 2x or 0.5x, key shift within +-2 semitones. |

Limits: one chroma per bar (two chords in a bar are averaged); no tuning estimate; bass below about 100 Hz leaves little chroma; speech and rap have little pitch; separation bleed is only partly captured by `residual_vocals`; the weights and table are unfitted.

## Calling it

```python
from djai.lean import mashup

vox = mashup.analyse("songA", stems_a, rate, bpm_a, downbeat_s=d_a)   # stems: vocals, bass, other|melody, drums (optional)
inst = [mashup.analyse(n, s, rate, b, downbeat_s=d) for n, s, b, d in others]
ranked = mashup.rank_pairs(vox, inst)          # best first; each MashupCandidate has every component
ranked[0].components()
```

### Transition clash (for Mix)

```python
rep = mashup.transition_clash(outgoing_track, incoming_track, overlap_bars=8)
# optional: out_start_bar=, in_start_bar=, fade="none"|"linear"
rep.flagged, rep.vocal_on_vocal, rep.vocal_masking, rep.worst_bar, rep.reasons
```

- `vocal_on_vocal`: both songs sing in the same bars (0 never, 1 both full strength throughout). Flagged at 0.25.
- `vocal_masking`: one song's melody louder than the other's vocal in 300-3400 Hz. Flagged at 0.35.
- Defaults to the outgoing song's last bars against the incoming song's first bars. `fade="none"` is the worst case (both at full gain); `"linear"` fades them against each other. It ignores pitch, so two vocals a fifth apart are still flagged. Mix decides what to do with a flag; build `MashupTrack`s from the same stems and beat grid Mix already has.

## Learned re-rank hook

`rank_pairs(..., reranker=...)` takes anything with `rescore(vocal, instrumental, candidate) -> float | None` (the `Reranker` protocol). The default `NoopReranker` does nothing. For the best `rerank_top` (20) candidates a returned 0..1 value is blended: `(1 - blend) x heuristic + blend x learned`; `None` means no opinion.

**COCOLA** is the intended model: "Coherence-Oriented Contrastive Learning of Musical Audio Representations" (Ciranni et al., ICASSP 2025). It embeds a 5 s mono clip at 16 kHz, built as a harmonic and a percussive 64-band mel spectrogram (60 Hz - 7.8 kHz, dB scaled); a pair of clips scores high when they belong together (a bilinear `x . W y` of the two 512-number embeddings). Weights are the authors' public checkpoint, which ClubCraft converts to ONNX; none is downloaded or stored here, and when someone adds them the address goes in `docs/SETUP.md`. Its code is MIT, but per ClubCraft's README the training data partly includes MoisesDB, licensed for non-commercial research: whether that is acceptable for a paid product is the owner's decision, so the default stays off.

## Tests

`tests/test_lean_mashup.py`, synthetic stems built in the test, no audio files: C melody over C-major beats F#-major; a loud 300-3400 Hz melody raises masking (and 6 kHz energy does not); a sparse intro never ranks first even when its chords fit best; tempo limit; reranker hook; clash flags two vocals and a masking melody and passes vocal + instrumental. They check ordering and direction, not calibrated values.
