# Third-party source notices

The repository retains required notices for imported or derived source:

- Spotify Basic Pitch: [Apache-2.0 license](basic-pitch/LICENSE) and [notice](basic-pitch/NOTICE), corresponding to `src/djai/basic_pitch_notes.py`.
- PANNs Cnn14: [MIT license](panns-cnn14/LICENSE.MIT), corresponding to `src/djai/lean/tagger.py`; [CC-BY-4.0 checkpoint attribution](panns-cnn14/NOTICE.md), run by `src/djai/lean/genre.py`.
- Meta Audiobox Aesthetics: [CC-BY-4.0 attribution](audiobox-aesthetics/NOTICE.md), used by `src/djai/lean/ears/learned.py`.
- Veracity singing-voice model architecture: [MIT license](veracity-svd/LICENSE), also embedded in `src/djai/veracity_network.py`.
- BS-Roformer and Mel-Band Roformer: [notice and MIT licenses](bs-roformer/NOTICE.md), corresponding to `src/djai/lean/bs_roformer/`; the code licence is not the weights' licence, which the notice records separately.
- SYH99999 Mel-Band Roformer Big v1 weights: [notice, `license: mit` tag as written](syh-melband-big-v1/NOTICE.md), run by `src/djai/lean/stems_local.py`.
- Signalsmith Stretch and python-stretch: [MIT licenses](signalsmith-stretch/NOTICE.md), installed by pip, used by `src/djai/lean/stretch.py`.
- DB-IP "IP to Country Lite" country table: [CC-BY-4.0 attribution](dbip/NOTICE.md), downloaded into the Docker image at build time (`tools/ops/geoip_dbip.py`, `deploy/Dockerfile`), read by `src/djai/lean/web/geo.py`; never stored in Git.
- Licence-safe test music (CC0 and CC BY stems that calibrate and test the stem judge; the audio is not in the repository): [attributions, one line per work](licence-safe-music/NOTICE.md), generated from `tools/qa/stembench/licence_safe_index.json`. Rejected sets and why: `docs/stems/LICENCE-SAFE-SET.md`.
- Lyric alignment weights: [notices and the Turkish model's CC-BY-4.0 credit](lyrics-align/NOTICE.md), used by `src/djai/lean/structure/`.

These notices apply to their corresponding upstream source. They do not grant a common project license, rights to customer recordings or rights to downloaded datasets/model weights. Original asset/license records remain outside Git and must be reviewed before acquisition or redistribution.
