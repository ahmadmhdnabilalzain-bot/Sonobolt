#!/usr/bin/env bash
# The pod side of the runpod-run job alm-ear-test (tools/runpod/jobs.json; protocol docs/hear/ALM-TEST.md, DJAI-310).
#
# Contract (tools/runpod/runner.py BOOT): the working directory holds the shipped paths; IN_DIR holds the private
# release asset alm-ear-clips-v1.tar (checked against tools/alm_ear/manifest.json before anything runs); OUT_DIR gets
# text only (answers.jsonl, status.json, logs); POD_DEADLINE_AT is when this script is killed; REHEARSE=1 on the
# GitHub runner's CPU: toy-size random models, three clips, both model code paths, no weights downloaded.
# No secret reaches this script. No audio is written to OUT_DIR. Model weights come from Hugging Face at the pinned
# revisions of tools/alm_ear/questions.json and are deleted with the pod.
set -uo pipefail
ROOT=$(pwd)
OUT=${OUT_DIR:-$ROOT/out}
IN=${IN_DIR:-$ROOT/in}
W=${ALM_WORK:-/root/alm-work}
DEADLINE=${POD_DEADLINE_AT:-$(( $(date +%s) + 3 * 3600 ))}
mkdir -p "$OUT" "$W"
T0=$(date +%s)
log() { echo "[$(( $(date +%s) - T0 )) s] $*"; }
step() {   # step NAME CMD...: runs, records exit code and seconds in OUT/steps.jsonl
  local name=$1; shift
  local t=$(date +%s)
  log "step $name"
  "$@" > "$OUT/$name.log" 2>&1
  local rc=$?
  echo "{\"step\": \"$name\", \"exit\": $rc, \"s\": $(( $(date +%s) - t ))}" >> "$OUT/steps.jsonl"
  [ $rc -eq 0 ] || { log "step $name failed ($rc):"; tail -n 30 "$OUT/$name.log"; }
  return $rc
}

install() {
  local idx=cpu ver=2.15.0
  if [ -z "${REHEARSE:-}" ] && command -v nvidia-smi > /dev/null; then
    local cu
    cu=$(nvidia-smi | sed -n 's/.*CUDA Version: \([0-9]*\)\..*/\1/p' | head -1)
    if [ "${cu:-0}" -ge 13 ]; then idx=cu132; else idx=cu126; ver=2.14.1; fi
    nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader > "$OUT/gpu.txt"
  fi
  export UV_CACHE_DIR=/tmp/uvc
  (apt-get update -qq && apt-get install -y -qq libsndfile1) > /dev/null 2>&1 || true
  python3 -m pip install -q --break-system-packages uv 2> /dev/null || python3 -m pip install -q uv
  python3 -m uv venv -q --python 3.11 /v
  # torchvision unpinned on purpose: the resolver takes the build made for this torch (the processors need it)
  python3 -m uv pip install -q --python /v/bin/python --index-url "https://download.pytorch.org/whl/$idx" "torch==$ver" torchvision
  python3 -m uv pip install -q --python /v/bin/python "transformers==4.57.6" "accelerate==1.12.0" "bitsandbytes==0.49.2" \
    "huggingface_hub>=0.34,<1.0" hf_xet "numpy==2.4.6" "soundfile==0.14.0"
  rm -rf /tmp/uvc
  /v/bin/python -c "import torch, transformers, sys; print(torch.__version__, torch.cuda.is_available(), transformers.__version__, sys.version.split()[0])"
}

export HF_HOME=$W/hf-home HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false HF_XET_CHUNK_CACHE_SIZE_BYTES=0   # no second copy of 70 GB
if ! step install install; then
  echo '{"exit": 1, "failed": "install"}' > "$OUT/entry_status.json"
  exit 1
fi
rc=0
if [ -n "${REHEARSE:-}" ]; then
  # both models' code paths at toy size on three clips; the second run starts at the fallback model
  step rehearse_primary /v/bin/python tools/alm_ear/ask.py --in "$IN" --out "$OUT/primary" --work "$W" --tiny --limit 3 \
    --deadline "$DEADLINE" || rc=1
  step rehearse_fallback /v/bin/python tools/alm_ear/ask.py --in "$IN" --out "$OUT/fallback" --work "$W" --tiny --limit 3 \
    --from-model 1 --deadline "$DEADLINE" || rc=1
else
  df -h / > "$OUT/disk.txt" 2>&1
  step ask /v/bin/python tools/alm_ear/ask.py --in "$IN" --out "$OUT" --work "$W" --deadline "$DEADLINE" || rc=1
fi
echo "{\"exit\": $rc, \"rehearse\": \"${REHEARSE:-}\"}" > "$OUT/entry_status.json"
log "end, exit $rc"
exit $rc
