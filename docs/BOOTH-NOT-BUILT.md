# What the booth does not have, and why (DJAI-560)

From the rows of `BOOTH-VS-MIXXX.md` that Mixxx does better or we lack. These are not built. Each line is the table's own words,
then the reason. The DJ has the last word on what he needs: if a mix he wants cannot be written without one, he says so and it is
built.

- **Samplers: any audio file as a one-shot (air horn, tag, drop).** `shots` hit a piece of 1/8 to 16 beats cut from a prepared song, at its own speed and past every channel control; effects are synthesised. An arbitrary sample file still cannot be loaded. Not built because: the owner's order was samples cut from the songs themselves.
- **EQ type: Bessel4 LV-mix isolator.** Our one isolator covers the job. Not built because: one isolator does this job.
- **EQ type: Bessel8 LV-mix isolator.** Steeper variant of the same idea. Not built because: one isolator does this job.
- **EQ type: Biquad 3-band.** A second mixing-EQ flavour adds little. Not built because: one isolator does this job.
- **Graphic EQ (8 band).** Corrective tool; the agent has no score control for it. Not built because: a tool to correct a recording, not to mix.
- **Parametric EQ (2 bands).** Useful to tame a resonance or make room for a voice. Not built because: part filters and movable crossovers make room.
- **Loudness contour.** Low-volume listening aid. Not built because: a listening aid for low volume.
- **Crossfader-side / mic-bus effect sends.** Per-play sends cover it. Not built because: each play sends on its own.
- **Moog ladder filter.** A colour variant of the filter. Not built because: resonance on hp and lp gives the colour.
- **Flanger.** `colour` flanger on a deck: amount and sweep length only, both fixed over its span; no regeneration, delay range or width setting. Not built because: amount, sweep length and mix over time cover the written use.
- **Phaser.** Amount and sweep length only; six fixed stages, no feedback, range or stereo setting. Not built because: amount, sweep length and mix over time cover the written use.
- **Autopan.** Sine only, amount and sweep length fixed over its span; no smoothing setting. Not built because: amount, sweep length and mix over time cover the written use.
- **Bitcrusher.** One `amount` drives both bit depth and rate; Mixxx sets them apart. Not built because: a fine variant of a rare colour.
- **Distortion (soft/hard clip).** Soft (tanh) clipping only; no hard-clip mode. Not built because: a fine variant of a rare colour.
- **Pitch shift.** Ours cannot sweep pitch or preserve formants. Not built because: risers, brake and spinback cover pitch moves in a mix.
- **Balance (width, mid/side, bass bypass).** Width from mono to double; no left/right balance and no bass bypass. Not built because: width and autopan cover it.
- **Effect chains (4 units x 4 slots, any order).** A deck has EQ, filters, up to 8 colour effects in the written order, fader and sends; EQ, filter and send places are fixed, and echo and reverb are one each. Not built because: a mixer's order is fixed; colours go in any written order.
- **Chain mix modes (dry/wet, dry+wet) and chain presets.** No insert-style dry/wet for echo or reverb. Not built because: cutting the level leaves the echo tail ringing, which is the move.
- **LV2 plugins (stereo in/out only).** Would open many effects, but each needs checking before an agent uses it. Not built because: plugins nobody has checked, which an agent cannot judge by ear.
- **AudioUnit plugins (macOS).** Platform specific. Not built because: one platform only.
- **Stem file format read.** We cannot read a bought or third-party stem container. Not built because: we separate our own parts.
- **AIFF, FLAC, Ogg, Opus, AAC, HE-AAC.** One FFmpeg call each. Not built because: FLAC is written; no other format changes the mix.
- **Crates.** Grouping is a folder or a list in our case. Not built because: keeping a library; no sound in it.
- **Playlists (incl. M3U/PLS/CSV import-export).** No saved playlist files on our side. Not built because: keeping a library; no sound in it.
- **Search and filters (BPM, key, rating, crate).** Useful only if the song pool grows large. Not built because: keeping a library; no sound in it.
- **Play history (set log).** The score itself lists what played. Not built because: the score lists what played.
- **Import from iTunes, Rekordbox, Serato, Traktor, Rhythmbox, Banshee.** Would let a human DJ's grids and cues be used as ground truth. Not built because: not now (the coordinator, 27 December 2026).
- **Edit/write tags, online tag lookup (MusicBrainz).** We only read. Not built because: tags; no sound in it.
- **Cover art.** Irrelevant to the audio. Not built because: no sound in it.
- **Auto DJ: Full intro + outro.** It uses the shorter of intro/outro; ours picks shapes from measured facts but has no user-marked intro/outro mode. Falls back to fixed time without markers. Not built because: he writes the bars himself.
