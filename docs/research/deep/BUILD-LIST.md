# Ranked build list from the repo deep dives (3 Dec 2026)

**Source:** 284 findings from 12 study PRs (#347, #349, #350, #353–#361), merged into 50 duplicate groups. The table is in each study doc. Four more studies are still running (web-spectrum, analysers, dsp-misc, virtualdj); their items are added when they land.

**Ranking:** customer impact first. Then whether an automated test can prove the item without the owner listening (DJAI-352). Then effort.

**Status:** every item is *proposed* until its PR merges with tests. Nothing here has been measured on our songs.

Each item gives its sources as `PR finding`, a short description, and in brackets where it is built.

## Package A — Analysis timing (grid placement), stacked on PR-2/PR-3

1. **Attack-rise beat placement.**
   - Sources: 360 F12, 349 G1, 358 9, 347 8.5.
   - Beats move to the 10 % rise of the kick within ±15 ms. The new estimate is kept only if its per-beat spread is no worse. [`analysis/attack.py`]
2. **Encoder-delay / playback-lead contract.**
   - Sources: 360 F13, 356 F18, 359 F11.
   - Records `timeline.playback_lead_ms` per decode path. Test: ffmpeg-encoded click track. [`analysis/timeline.py`]
3. **Hot-start silence padding** so beat 1 survives a cut at full level.
   - Sources: 360 F7, 349 G8. [`grid` wrapper]
4. **Half-beat / off-beat phase check**, with clap and hat terms.
   - Sources: 349 G6, 356 F8, 360 F9.
5. **Grid audit `grid_qa`.**
   - Sources: 356 F7, 347 8.1.
   - Per section: on-beat, half-beat, even/odd and best-shift, plus half-tempo and double-tempo flags. [`analysis/gridaudit.py`]
6. **Click-track render of the analysed grid**, with site clicks scheduled in WebAudio.
   - Sources: 356 F6, 361 18. [`analysis/gridclick.py`]
7. **Downbeat evidence from section novelty** over 1, 2, 4 and 8 bars.
   - Sources: 349 S1, 360 F15. [downbeat vote]
8. **Start-of-music prior for beat 1.**
   - Sources: 349 S2, 360 F11.
   - A prior only, never the decider. ClubCraft's rule is rejected.

## Package B — Analysis tempo, stacked on PR-3

9. **Prior-weighted tempo choice.**
   - Sources: 360 F4, 349 G4, 358 10.
   - Score = ACF × √Fourier × log-normal prior, used as a soft tie-break inside `fold_to_window`.
10. **Windowed-phasor tempo coherence and side-lobe mirror test** for label-free stability.
    - Sources: 360 F1/F3. [`analysis/coherence.py`]
11. **Whole-BPM snap as a flag only.**
    - Sources: 349 G3, 360 F2, 356 F9, 347 8.3.
    - Accepted only if the snapped grid keeps at least 85 % of the hit support.
12. **Piecewise tempo map with an error bound**, plus headline BPM (average, min and max) for dynamic tracks.
    - Sources: 359 F2/F3, 361 1/2, 358 15.
13. **Tempo-change / phase-jump flag** from local windows.
    - Sources: 349 G7, 360 F3.
14. **Second independent tempo/beat estimator** as a disagreement flag.
    - Sources: 349 G5, 360 F6, 347 8.9; the VirtualDJ / music-tempo study is pending.
15. **Loop-length BPM cross-check.**
    - Sources: 355 20, 358 11, 361 16.

## Package C — Mastering (the running mastering session)

16. **Smooth look-ahead true-peak limiter.**
    - Sources: 358 1–3, 350 M1/L1, 355 4, 349 X9.
    - Sliding max with a 4× true-peak detector, attack smoothed forwards and backwards, hold, slow release.
17. **Crest-adaptive / cascaded-pole attack and release.**
    - Sources: 350 M3/L2, 355 2, 358 4.
18. **True-peak QC gate with standard test vectors.**
    - Sources: 350 M2/L3, 361 14.
19. **Seeded TPDF dither** on 16-bit export.
    - Sources: 350 M5, 355 18, 361 15.
20. **Loudness / peak / suggested-gain block in the record.**
    - Sources: 359 F16, 358 5, 350 M4.
    - Test against an ffmpeg ebur128 reference.
21. **Mono-fold and polarity report.**
    - Sources: 361 10, 358 6.
22. **Stage guards** for NaN, Inf and DC (5 Hz blocker).
    - Sources: 355 17/18, 361 12.

## Package D — Stretch and render (Mix and Intros)

23. **Single-pass keyframe stretch from the tempo map**, replacing per-bar chunks joined by 256-frame crossfades.
    - Sources: 361 3/4. [`stretch.warp_keyframes`, `build_anchors`]
24. **Stem-specific stretch profiles**: crisp drums, formant-preserved vocals.
    - Sources: 361 7, 358 17/18.
25. **Two-frame "copy as native" rule.**
    - Source: 361 6.
26. **Warp-anchor validator.**
    - Sources: 350 R5, 358 14, 361 5.
27. **Equal-power / correlation-aware crossfade law**, with a 5 ms clip-edge declick.
    - Sources: 350 R1/R2/L5, 358 16, 361 9.
28. **Automation curve family**: PCHIP, updated every 64 frames.
    - Sources: 350 R3/R4/L6, 355 16, 361 8.

## Package E — Sections and cues (PR-6 session, then Mix)

29. **Bar-aligned sections, energy 1–8, drop and build rules.**
    - Sources: 356 F11, 349 S4–S6, 347 8.6, 360 F18.
30. **Content start/end bounds.**
    - Source: 359 F6.
31. **Fill-in detection at phrase end.**
    - Sources: 354 F16, 359 F5.
32. **Auto-cue table** with role-pinned slots, stable cue ids and cues on the bar.
    - Sources: 349 X1, 353 F17, 354 F14/F19, 360 F21.
33. **Phrase mood vocabulary.**
    - Sources: 354 F10, 359 F4.

## Package F — Lyrics and clean version (PR-9)

34. **Non-destructive censor-span list** as the clean-edit record.
    - Source: 359 F14.
35. **Audio-to-audio offset finder** for clean/explicit alignment and stem-sum QA.
    - Sources: 356 F16, 349 X7.
36. **Vocal activity and vocal-stem leakage check.**
    - Sources: 349 S7, 359 F18, 360 F17.

## Package G — Key

37. **Key notation normaliser**: Camelot, Open Key and traditional names.
    - Sources: 353 F5, 359 F15.
38. **Second key method** (tuning estimate, EDM profiles). It reports agreement; the two are not voted together.
    - Source: 349 K1.

## Package H — Customer player (site-v3, stream-only)

39. **Stream-safe player core.**
    - Sources: 357 F1/F10/F11, 358 20.
    - `<audio>` with peaks from the record, start-generation guard, one rAF loop with a fallback for hidden tabs, Media Session.
40. **Binary waveform plus pyramid**: one file, zoom merged client-side, about 25 % smaller.
    - Sources: 357 F2/F3, 358 12, 350 W1/W2.
41. **Canvas chunking at 1000 px**, DPR-safe painter, per-pixel 3-band aggregation.
    - Sources: 357 F5–F7, 358 13.
42. **Ruler and smart grid density**, section lookup, bar-aware snap.
    - Sources: 357 F13/F14/F16, 358 22.
43. **Latency-compensated playhead**: the picture never trails the sound.
    - Sources: 356 F15, 357 F9.
44. **Range probe, plus a fix to the download counter.**
    - Sources: 357 F20, 350 C3.
    - Bug on main, `web/routes/mixes.py` `download()`: any request starting `bytes=0-` counts as a download, so probes and normal first fetches are counted.
45. **Stem-driven reactive preview visuals.**
    - Sources: 356 F1/F2/F4, 347 8.8.

## Later or owner decision

- **Rekordbox XML export** (359 F12/F22, 360 F20): only if the owner allows an analysis download. The spec says nothing is downloadable.
- **Rekordbox compare harness** (359 F23): it needs the owner to export XML, so it conflicts with DJAI-352 and is parked.
- **Reference-match mastering** (358 7, 347 8.7): a product option.
- **COCOLA mashup re-ranker**: partly trained on non-commercial data, so it needs a decision.
- Swing estimate, cue colours, related tracks, tag writing.
