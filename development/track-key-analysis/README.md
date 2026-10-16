# Original-bound key estimate — source proposal

This adapter uses the upstream libKeyFinder algorithm. It does not infer key from
the existing chord candidates and does not activate editing, cue or harmony rules.
No local compilation, tests, model execution or audio analysis were performed.

## Pinned cloud build

Upstream: https://github.com/mixxxdj/libkeyfinder
Release: `2.2.8`; peeled commit: `b33b5a88e04a5182dd19c38c57762925631118fd`.
Pin the fetched commit and archive digest before building. Preserve its LICENSE,
copyright notices and source/build provenance with the eventual build artifact.
Build only on Ubicloud; compiler, CMake and FFTW3 development files are required.

```sh
# In the previously acquired and verified pinned upstream source directory:
cmake -S . -B build -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTING=OFF -DCMAKE_INSTALL_PREFIX="$RUNNER_TEMP/keyfinder-install"
cmake --build build --parallel 2
cmake --install build
# Obtain archive/install paths from this pinned build, not an unverified system lib.
g++ -std=c++11 keyfinder_pcm.cpp -I"$RUNNER_TEMP/keyfinder-install/include" "$RUNNER_TEMP/keyfinder-install/lib/libkeyfinder.a" -lfftw3 -pthread -o "$RUNNER_TEMP/keyfinder-pcm"
export DJAI_KEYFINDER_BINARY="$RUNNER_TEMP/keyfinder-pcm"
```

The install library directory can be `lib64` on some platforms: use the recorded
CMake install manifest rather than substituting an unrelated library. The adapter
build is deliberately separate from vendor tests; disabling them above is not a
claim that upstream tests passed. The JSON revision is a build declaration: this
helper does not independently prove what library the executable was linked with.

Run three controls and an actual invocation under the existing external
600-second/3072-MiB process guard. The compiled control requires the environment
path above and does not silently skip compilation-dependent checks.

```sh
python -m pytest test_key_analysis.py
python key_analysis.py --original ORIGINAL.mp3 --binary "$DJAI_KEYFINDER_BINARY" --work-root FRESH_OUTPUT
# C++ protocol: keyfinder-pcm RAW_FLOAT32LE_PATH RATE CHANNELS FRAMES
```

The Python entry counts genuine original native frames with `djai.audio`, decodes
the entire first stream separately to 44100-Hz stereo raw FLOAT, and permits at
most one common-frame duration difference. It never silently truncates. The
current bounded source limit is 600 seconds. Original bytes remain unchanged;
only the owned replayable PCM is removed. `KEY-ANALYSIS.json` retains source,
native/decode geometry and input, binary, FFmpeg and code identities.

Key labels follow all 24 upstream enum positions correctly; `SILENCE` becomes
unknown. A result is an estimate without confidence, not verified musical truth.
Global major/minor key cannot establish modulation, local harmony or maqam.

## License and references

libKeyFinder is **GPL-3.0-or-later**, not a permissive dependency. This proposal
does not copy its implementation or remove notices. Preserve the upstream license
and corresponding source/build materials when distributing the linked artifact;
resolve obligations for the eventual product before distribution.

- https://github.com/mixxxdj/libkeyfinder/blob/b33b5a88e04a5182dd19c38c57762925631118fd/LICENSE
- https://mixxxdj.github.io/libkeyfinder/ — official `AudioData` / `keyOfAudio` API
- https://github.com/mixxxdj/libkeyfinder/blob/b33b5a88e04a5182dd19c38c57762925631118fd/src/constants.h

The old upstream WAV example is not copied: it has a restricted header reader and
incorrect text labels in several switch cases. This adapter accepts explicit raw
FLOAT geometry and checks byte length, sample finiteness, bounds and EOF instead.
