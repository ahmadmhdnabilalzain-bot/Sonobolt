# Two public MP3 references for Cyanite feature visibility

This auxiliary route converts exactly two original natural ODAQ reference WAVs
to 320 kbps MP3 at their native 48 kHz stereo geometry. It does not apply gain,
normalization, EQ, dynamics, effects, resampling, trimming, or padding. MP3 is
lossy; decoded samples and peaks can differ from the WAV. Exact source hashes,
native FLOAT32 PCM hashes, source frame counts, gapless decoded MP3 frame counts,
FFmpeg/ffprobe identities, commands and attribution are retained in the artifact.

These original natural recordings differ from the Qwen pilot's clean controls,
which used a constant baseline gain. This is a Cyanite feature visibility test,
not a rerun of that benchmark, an expert-listening qualification, or music
acceptance. No model or AI API is called. The caller controls any later upload.

Acquisition reuses only `source_members` from published commit
`290331ab16efb21fe308ffde0ac8bb0906f0fa76`, with its original HTTP206 member bounds,
local/central ZIP linkage, CRC, raw SHA256, and embedded individual-rights checks.
It never invokes `model_assets`, the Qwen worker, or inference. The historical
whole-archive checksum is not claimed to be reverified by member-only retrieval.
The auxiliary workflow has a source-only push preflight; actual acquisition and
audio encoding require manual dispatch with the exact reviewed source SHA.
The original 3072 MiB / 256 MiB floor / 1536 MiB launch / 600-second guard is reused.

## Attributions

The [Fraunhofer ODAQ dataset](https://zenodo.org/records/10405774) carries mixed
individual licenses. Only these two confirmed compatible source members are used:

- **Choral:** klankbeeld, [Freesound 263612](https://freesound.org/people/klankbeeld/sounds/263612/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Publisher item `04_choral.wav`; reference member `ODAQ/ODAQ_listening_test/SH_04_choral/reference.wav`. Original source SHA256 `bdf60bc5ac20b8084ea48cb72cf689a286f28ecdf36217c96a44d0d65db6d98e`; 479,994 stereo frames (9.999875 seconds), preserved without padding.
- **Jazz:** Scott D. Hampton, [Byrd in Hand extended](https://soundcloud.com/scottdhampton/byrd-in-hand-extended), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Publisher item `23_jazz.wav`; reference member `ODAQ/ODAQ_listening_test/LP_23_jazz/reference.wav`. Original source SHA256 `d78d171be762b97caff709b637c12024586ef5a37beb3fa74ecd07cf17b54480`; 480,000 stereo frames (10 seconds).

The change made here is lossy MP3 encoding only. No creator endorsement is implied.
The exact embedded publisher license CSV and disclaimer must pass their pinned
checks before source admission and remain beside the original WAVs and outputs.
