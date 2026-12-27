#!/usr/bin/env bash
# runpod-run job words-batch (tools/runpod/jobs.json): word times for the vocal stems in IN_DIR (NN.flac), one
# NN-words.json each in OUT_DIR/words (-> a private draft release). The log is public: numbers only, never words or titles.
set -uo pipefail
ROOT=$(pwd)
OUT=${OUT_DIR:-$ROOT/out}
IN=${IN_DIR:-$ROOT/in}
W=${WORDS_WORK:-/root/w}
DEADLINE=${POD_DEADLINE_AT:-$(( $(date +%s) + 3600 ))}
T0=$(date +%s)
mkdir -p "$OUT" "$W"
log() { echo "[$(( $(date +%s) - T0 )) s] $*"; }
finish() { printf '{"exit": %d, "step": "%s"}\n' "$1" "$2" > "$OUT/status.json"; log "end, exit $1 ($2)"; exit "$1"; }

device=cpu
[ -z "${REHEARSE:-}" ] && command -v nvidia-smi > /dev/null && device=cuda

log "install"
(apt-get update -qq && apt-get install -y -qq ffmpeg libsndfile1) > /dev/null 2>&1 || true
export UV_CACHE_DIR=/tmp/uvc
pkgs=(numpy scipy soundfile requests faster-whisper ctranslate2)
# CTranslate2 is built for CUDA 12: its two libraries come as wheels, so the image's own CUDA does not matter
[ "$device" = cuda ] && pkgs+=(nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*")
{ python3 -m pip install -q --break-system-packages uv 2> /dev/null || python3 -m pip install -q uv; } &&
  python3 -m uv venv -q --python 3.11 /v &&
  python3 -m uv pip install -q --python /v/bin/python -c constraints-lean.txt "${pkgs[@]}" > "$OUT/install.log" 2>&1 || finish 1 install
rm -rf /tmp/uvc
if [ "$device" = cuda ]; then
  LD_LIBRARY_PATH=$(echo /v/lib/python3.11/site-packages/nvidia/*/lib | tr ' ' ':'):${LD_LIBRARY_PATH:-}
  export LD_LIBRARY_PATH
fi

log "words on $device"
PYTHONPATH=$ROOT/src HF_HOME=$W/hf HF_HUB_DISABLE_XET=1 /v/bin/python tools/runpod/words/words.py "$IN" "$OUT/words" \
  --device "$device" --deadline "$(( DEADLINE - 60 ))" ${REHEARSE:+--seconds 30 --limit 1} 2> "$W/words.err"
rc=$?
finish $rc words
