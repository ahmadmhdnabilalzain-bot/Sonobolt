#!/bin/bash
# The free synthesizer Surge XT (GPL-3) for the producer: its Python module and its sounds, built from its own source at a
# pinned commit into DJAI_SURGE_DIR (default ~/.cache/djai/surge). Only when asked for: DJAI_SURGE=1 with setup_env.sh, or run
# this by hand. Needs cmake, ninja and a C++ compiler; takes about 10 minutes on 4 cores and keeps about 500 MB.
# Nothing of Surge goes into this repository. Five small changes of our own are made to the copy before it is built, so that
# the same notes give the same samples and a tempo can be set (src/djai/lean/producer/surge_door.py).
set -euo pipefail

pin=7671e95ff5297a7794bed4af1d2d549da70b87f6
libs="libs/eurorack/eurorack libs/fmt libs/luajitlib/LuaJIT libs/luajitlib/cmake libs/simde libs/tuning-library libs/oddsound-mts/MTS-ESP
      libs/PEGTL libs/pffft libs/pybind11 libs/sst libs/r8brain-free-src libs/zstd"
dir=${DJAI_SURGE_DIR:-$HOME/.cache/djai/surge}
python=${DJAI_PYTHON:-/opt/djai/bin/python}
[ "$(cat "$dir/pin" 2>/dev/null)" = "$pin" ] && exit 0
command -v cmake > /dev/null && command -v ninja > /dev/null && command -v g++ > /dev/null ||
  { apt-get update -qq && apt-get install -y -qq --no-install-recommends cmake ninja-build g++ > /dev/null; }

mkdir -p "$dir/src"
cd "$dir/src"          # a folder of our own: git reads a file with a colon in its name as the address to clone from
[ -d .git ] || git init -q
GIT_LFS_SKIP_SMUDGE=1 git fetch -q --depth 1 https://github.com/surge-synthesizer/surge "$pin"
git checkout -q --force FETCH_HEAD
git config remote.origin.url https://github.com/surge-synthesizer/surge          # submodules with relative addresses hang from it
# shellcheck disable=SC2086
GIT_LFS_SKIP_SMUDGE=1 git submodule update --init --recursive --depth 1 --jobs 4 -q $libs

"$python" - <<'PY'
from pathlib import Path


def change(file, old, new):
    text = Path(file).read_text()
    if new not in text:
        assert text.count(old) == 1, f"{file}: the place to change was not found once: {old!r}"
        Path(file).write_text(text.replace(old, new))


# its own chance starts from the same number every time, not from the clock
change("src/common/SurgeSynthesizer.cpp", "srand((unsigned)time(nullptr));", "srand(1);")
change("src/common/ModulationSource.h", "gen = std::minstd_rand(rd());", "gen = std::minstd_rand(std::rand());")
change("src/common/SurgeStorage.h", ": g(std::chrono::system_clock::now().time_since_epoch().count()), d(0, RAND_MAX),",
       ": g(8675309), d(0, RAND_MAX),")
change("libs/sst/sst-basic-blocks/include/sst/basic-blocks/dsp/RNG.h",
       ": g(std::chrono::system_clock::now().time_since_epoch().count()), dg(525600 + 8675309),",
       ": g(8675309), dg(525600 + 8675309),")
# one call that seeds a render, sets its tempo and puts the song position at the start
change("src/surge-python/surgepy.cpp", '.def("process", &SurgeSynthesizer::process,',
       '.def("restart", [](SurgeSynthesizerWithPythonExtensions &s, uint32_t seed, double bpm) '
       '{ s.storage.reseed(seed); std::srand(seed); s.time_data.tempo = bpm; s.time_data.ppqPos = 0; })\n'
       '        .def("process", &SurgeSynthesizer::process,')
PY

cmake -S . -B "$dir/build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DENABLE_LTO=OFF -DSURGE_BUILD_PYTHON_BINDINGS=ON \
  -DSURGE_SKIP_JUCE_FOR_RACK=ON -DSURGE_BUILD_XT=OFF -DSURGE_BUILD_FX=OFF -DSURGE_BUILD_CLAP=OFF -DSURGE_BUILD_TESTRUNNER=OFF \
  -DSURGE_COPY_TO_PRODUCTS=OFF -DPython_EXECUTABLE="$python" -DPYTHON_EXECUTABLE="$python" > "$dir/build.log"
ninja -C "$dir/build" surgepy >> "$dir/build.log"

cp "$dir"/build/src/surge-python/surgepy*.so "$dir/"
rm -rf "$dir/data"
cp -r resources/data "$dir/data"
cp LICENSE "$dir/LICENSE"
cd "$dir"
rm -rf "$dir/src" "$dir/build"
echo "$pin" > "$dir/pin"
echo "Surge XT is ready in $dir"
