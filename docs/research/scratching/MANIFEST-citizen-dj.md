# MANIFEST: Citizen DJ scratch sounds (Tony Schwartz Collection, Library of Congress)

Fetched 10 Nov 2026 by the cloud session for DJAI-256 (owner: "if it's fine to [use] it commercially ... just get it there"). Audio stays out of Git (DJAI-037); these files live in the private draft release `djai-private-scratch-sounds-20261110`.

## Source and licence

- Pack: `https://s3.amazonaws.com/citizen-dj-assets.labs.loc.gov/samplepacks/loc.gov_tony-schwartz_wav.zip` (one ZIP, 628,595,820 bytes, sha256 `db7124eb05d23517088f8f30570c2671a67b30f8d0101b43651450b564906142`), linked from https://citizen-dj.labs.loc.gov/loc-tony-schwartz/use/. The bucket refuses listing and per-clip URLs (403), so each clip is identified by its path inside the ZIP and its own sha256.
- Rights statement, word for word, in the pack's README.txt and in every item's `attributions/<item>.txt` (checked for each clip below):

  > This sound recording is free to use and reuse. You can copy, modify, distribute and perform the work, even for commercial purposes, all without asking permission. Attribution is recommended but not required.

  It does not use the words "public domain"; the judge's licence key for it is `loc-free-reuse` (R11).
- Suggested credit (recommended, not required): "Citizen DJ, Tony Schwartz Collection at the Library of Congress, Motion Picture, Broadcasting and Recorded Sound Division." Per-clip credit lines are in MANIFEST-citizen-dj.json.
- Not stated anywhere read: anything about AI or machine-learning use (no grant, no reservation; research note SAMPLE-SOURCES.md). These clips are scratch sources played in mixes, not training data.
- Voices are ordinary people recorded by Tony Schwartz (1950s-1980s), some of them children (`up`, `down`). The grant has no privacy clause for this collection (the American English Dialect collection has one); short single words were chosen.

## How the clips were chosen (method and limits)

- All 4,096 one-shots scanned (librosa pYIN voicing and pitch, frame levels, 5-8 kHz hiss in the quietest frames against the speech band, attack, 30 dB decay as a dryness proxy); 671 candidates transcribed by Whisper base.en (sherpa-onnx int8, machine transcript, unverified); LPC formants for the sustained vowels (an /a/-like vowel has F1 about 550-1000 Hz, F2 about 900-1600 Hz).
- **Nobody has listened to these clips.** Transcripts are a machine's guess on a one-word clip; levels are measured, not heard. Archive recordings: some tape hiss and room are present (numbers below). There is no clean studio "ahh" in the pack; the two vowels below are the longest steady voiced vowels whose formants sit near /a/ or /o/.

| Handle | File (inside `one_shots/`) | Item | Machine transcript | Length ms | Steady voiced s | F1/F2 Hz | Quiet frames dB | Hiss dB | Decay ms | sha256 |
|---|---|---|---|---|---|---|---|---|---|---|
| `ahh-uh` | `Attitudes--the-subways_123112_016_00-00-42.wav` | Attitudes & the subways (id 123112), at 42.04 s | "Uh" | 650 | 0.51 | 762/1538 | -17.4 | -43.7 | >clip | `15033301ebfac2bc6188733f19a66d8ffecc78c3f8f647afaa94d1c9d202eefe` |
| `ahh-oh` | `Its-a-boy_119929_009_00-01-52.wav` | It's a boy (id 119929), at 112.41 s | "Oh" | 1428 | 1.39 | 365/693 | -4.7 | -39.4 | >clip | `396492605e8389d10d8bccfbb5c38075e0a64556892729ac5a1572cb0d342227` |
| `hey` | `Tony-Schwartz-discusses-his-agoraphobia-with-an-unidentified-man_191870_028_00-04-59.wav` | Tony Schwartz discusses his agoraphobia with an unidentified man (id 191870), at 299.99 s | "Hey" | 511 | 0.23 | -/- | -29.5 | -40.5 | 270.0 | `9e867236e149c57681b87d92794ae09c62d9dd489b8d9dbf13c936eb8425009f` |
| `yeah` | `Santa-Claus-1960s_225471_011_00-03-47.wav` | Santa Claus, 1960s (id 225471), at 227.32 s | "Yeah" | 848 | 0.27 | -/- | -36.9 | -53.9 | 150.0 | `c9aeef365c433dac48adee7f4d26fde0eed0da5548481a3b349caac4ddd6be6f` |
| `bye` | `Attitudes--the-subways_123112_032_00-02-29.wav` | Attitudes & the subways (id 123112), at 149.64 s | "Bye." | 290 | 0.0 | -/- | -36.3 | -54.0 | 60.0 | `0007dc281d8a4c18b666a40eb085492d868b8d4e19c43b86ff93f52cac808b43` |
| `go` | `Rough-material-2_120536_079_00-29-07.wav` | Rough material #2 (id 120536), at 1747.50 s | "Go!" | 313 | 0.0 | -/- | -19.2 | -46.3 | >clip | `3fbef72460aad91377000072522f8254ef9c2e7cf233fce2f29564028a1de05c` |
| `safe` | `Traffic-in-New-York_119237_037_00-02-14.wav` | Traffic in New York (id 119237), at 134.22 s | "Safe." | 255 | 0.19 | -/- | -29.6 | -43.5 | 110.0 | `53de131c79e97d99fd9e48b6592cdbbc3547e1aa12bdece8ef629ab08ba7f218` |
| `up` | `Rough-material-Nancy-time-lapse-growth-portrait-children-and-God_154420_082_00-11-59.wav` | Rough material: Nancy time lapse growth portrait, children and God, (id 154420), at 719.60 s | "Up" | 406 | 0.25 | -/- | -26.3 | -57.2 | 220.0 | `ba4376335969f5ffe6d7414f61461743b10c79bc0489704c68658ff2ed61d5ff` |
| `down` | `Games-and-play_286021_064_00-11-16.wav` | Games and play (id 286021), at 676.04 s | "Down." | 349 | 0.0 | -/- | -23.6 | -44.2 | 130.0 | `965c8cd6a001ac25e4da544e62a84cd7ab3810163ca44be2a58b17b8f4c13eba` |
| `no` | `Favorite-sounds_120997_045_00-02-00.wav` | Favorite sounds (id 120997), at 120.21 s | "No" | 313 | 0.25 | -/- | -25.2 | -51.4 | 110.0 | `bf082946ba61463ad0863e82b5b40b154366f0c7e1f94ce5f40959fa6a19c373` |
| `fire` | `Political-street-speakers-and-kids_347980_009_00-02-01.wav` | Political street speakers and kids (id 347980), at 121.23 s | "Fire!" | 627 | 0.48 | 383/716 | -21.9 | -45.6 | 70.0 | `58193a4c3b3e2cf0f4c0efc164c6f7d952ad8e3fd577a2d837be1dfecd43f065` |

Columns: quiet frames = the 10th-percentile frame level under the 95th (lower = more silence around the word); hiss = 5-8 kHz energy in the quietest 20 % of frames against the 300 Hz-3 kHz energy of the loud frames (lower = cleaner); decay = ms for the level to fall 30 dB after the last loud frame (shorter = drier; '>clip' = the clip ends first). All files are 48 kHz stereo 16-bit WAV as published; the engine trims and resamples at use.

Machine-readable: `MANIFEST-citizen-dj.json` (same release): per clip the ZIP member path, sha256, item id and offset, rights text, credit line, measures and the licence key the scratch judge reads (`scratch_context.declared_from_manifest`).
