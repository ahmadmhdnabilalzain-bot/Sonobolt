#!/usr/bin/env bash
# The pod side of the stems jobs in tools/runpod/jobs.json (runner: tools/runpod/runner.py, PR #258).
#
#   bash tools/stemtrain/pod_entry.sh batch           # stems-batch: any songs, one zip of 4 FLACs per song (JOB_SONGS)
#   bash tools/stemtrain/pod_entry.sh groove          # groove-batch: stems and 8-bar groove intros (jobs/groove_batch.py; JOB_SONGS)
#   bash tools/stemtrain/pod_entry.sh splitbench      # splitter-bench: the splitter service on 4 of the owner's songs
#   bash tools/stemtrain/pod_entry.sh resplit         # resplit-mega: the 30 prepared songs again (JOB_SONGS)
#
# Contract (runner.py BOOT): the working directory holds the shipped paths; IN_DIR (inputs from a private draft release,
# may be empty), OUT_DIR (everything to bring back: text to the workflow artifact, *.zip to the job's private DRAFT
# release, anything else dropped), POD_DEADLINE_AT (epoch second; this script is killed then, 10 minutes before the pod
# deletes itself), REHEARSE=1 on the GitHub runner's CPU (no GPU, no RunPod money: everything tiny).
# No secret reaches this script. Audio never goes into OUT_DIR except as the zips above.
set -uo pipefail
MODE=${1:?mode: batch, groove, splitbench or resplit}
ROOT=$(pwd)
OUT=${OUT_DIR:-$ROOT/out}
IN=${IN_DIR:-$ROOT/in}
W=${STEMTRAIN_WORK:-/root/w}
DEADLINE=${POD_DEADLINE_AT:-$(( $(date +%s) + 3600 ))}
USD_PER_HR=${STEMTRAIN_USD_PER_HR:-0.82}        # the jobs' max_price_per_hr (0.80, DJAI-308) plus disk: an upper bound, not the bill
mkdir -p "$OUT" "$W"
T0=$(date +%s)
log() { echo "[$(( $(date +%s) - T0 )) s] $*"; }
left() { echo $(( DEADLINE - $(date +%s) )); }
step() {   # step NAME CMD...: runs, records exit code and seconds in OUT/steps.jsonl, never stops the script
  local name=$1; shift
  local t=$(date +%s)
  log "step $name"
  "$@" > "$OUT/$name.log" 2>&1
  local rc=$?
  echo "{\"step\": \"$name\", \"exit\": $rc, \"s\": $(( $(date +%s) - t ))}" >> "$OUT/steps.jsonl"
  [ $rc -eq 0 ] || { log "step $name failed ($rc):"; tail -n 20 "$OUT/$name.log"; }
  return $rc
}
# A hidden failure must never look like success: a REQUIRED step that fails makes the entry exit 1 (the runner then
# fails the workflow); an optional one that fails or runs partly is listed as degraded. Both go to OUT/status.json.
FAILED=()
DEGRADED=()
need() { step "$@" || { FAILED+=("$1"); return 1; }; }
may() { step "$@" || { DEGRADED+=("$1"); return 1; }; }

# ------------------------------------------------------------------ install
install() {
  local idx=cpu ver=2.15.0
  if [ -z "${REHEARSE:-}" ] && command -v nvidia-smi > /dev/null; then
    local cu
    cu=$(nvidia-smi | sed -n 's/.*CUDA Version: \([0-9]*\)\..*/\1/p' | head -1)
    if [ "${cu:-0}" -ge 13 ]; then idx=cu132; else idx=cu126; ver=2.14.1; fi
    nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader > "$OUT/gpu.txt"
  fi
  export UV_CACHE_DIR=/tmp/uvc
  (apt-get update -qq && apt-get install -y -qq ffmpeg libsndfile1) > /dev/null 2>&1 || true
  python3 -m pip install -q --break-system-packages uv 2> /dev/null || python3 -m pip install -q uv
  python3 -m uv venv -q --python 3.11 /v
  python3 -m uv pip install -q --python /v/bin/python --index-url "https://download.pytorch.org/whl/$idx" "torch==$ver"
  grep -vE '^(torch|torchaudio)==' constraints-lean.txt > /tmp/c.txt
  python3 -m uv pip install -q --python /v/bin/python -c /tmp/c.txt numpy scipy soundfile soxr librosa pyyaml einops \
    rotary-embedding-torch packaging
  rm -rf /tmp/uvc
  /v/bin/python -c "import torch, sys; print(torch.__version__, torch.cuda.is_available(), sys.version.split()[0])"
}
PY=/v/bin/python
export PYTHONPATH=$ROOT/src
export DJAI_STEM_WEIGHTS=$W/weights

weights() {   # the pinned checkpoints this job needs, hash-checked by stems_local.fetch
  $PY - "$@" <<'EOF'
import sys
from djai.lean import stems_local as L
for name in sys.argv[1:]:
    spec = L.MODELS[name]
    for k in ("ckpt", "yaml"):
        print(L.fetch(*spec[k], L._weights_dir({**L.SETTINGS, "weights_dir": None}) / L.file_name(name, spec[k][0])))
EOF
}

batch() {   # stems-batch: per-song zips of drums/vocals/bass/melody FLAC for any of the owner's songs in intro-inputs.json (JOB_SONGS = ids)
  need install install || return 1
  need weights weights mega || return 1
  # FLACs stay on the pod's work disk; only the zips and batch.json go to OUT (-> the private draft release, never Git)
  need batch $PY tools/stemtrain/listen_render.py "$IN" "$W/batch-flac" --batch --index intro-inputs.json --recipe mega --songs "${JOB_SONGS:-all}" \
    --zip-dir "$OUT/batch" --deadline "$(( DEADLINE - 120 ))" --usd-per-hr "$USD_PER_HR" ${REHEARSE:+--seconds 8}
}

groove_deps() {   # what groove_build needs beyond install(): the versions of constraints-lean.txt, and Rubber Band 3
  (apt-get update -qq && apt-get install -y -qq ffmpeg rubberband-cli libsndfile1) > /dev/null 2>&1 || true
  local idx=cpu
  if [ -z "${REHEARSE:-}" ] && command -v nvidia-smi > /dev/null; then
    idx=cu132
    "$PY" -c "import torch, sys; sys.exit(0 if '+cu132' in torch.__version__ else 1)" || idx=cu126
  fi
  python3 -m uv pip install -q --python $PY --index-url "https://download.pytorch.org/whl/$idx" --no-deps torchaudio==2.11.1 || return 1
  grep -vE '^(torch|torchaudio)==' constraints-lean.txt > /tmp/c.txt
  # "torch==..." as installed keeps beat-this from replacing it with another build
  python3 -m uv pip install -q --python $PY -c /tmp/c.txt "torch==$($PY -c 'import torch; print(torch.__version__.split("+")[0])')" \
    beat-this faster-whisper ctranslate2 librosa numba soundfile soxr scipy numpy matplotlib pyloudnorm requests || return 1
  $PY -c "import torch, torchaudio, beat_this, faster_whisper; print(torch.__version__, torchaudio.__version__)"
}

groove() {   # groove-batch: stems (GPU) and groove intros (CPU) for the owner's songs; see tools/stemtrain/jobs/groove_batch.py
  export HF_HOME=$W/hf TORCH_HOME=$W/torch
  need install install || return 1
  need groove_deps groove_deps || return 1
  need weights weights mega || return 1
  need models $PY tools/stemtrain/jobs/groove_batch.py --models "$OUT/models.json" || return 1
  export HF_HUB_OFFLINE=1                              # fetched above: parallel builds never download
  # work (audio, titles in file names) stays on the pod; OUT holds files named by order number -> the private draft release
  need batch $PY tools/stemtrain/jobs/groove_batch.py "$IN" "$OUT/batch" "$W/groove" \
    --songs "${JOB_SONGS:-all}" --deadline "$(( DEADLINE - 120 ))" --usd-per-hr "$USD_PER_HR" ${REHEARSE:+--rehearse}
}

splitbench() {   # splitter-bench: the splitter service's own code on the owner's 4 test songs (numbers; parts to a private draft release)
  need install install || return 1
  need weights weights mega || return 1
  need equal $PY tools/stemtrain/jobs/splitter_bench.py --equal "$OUT/equal.json"
  # parts are zipped per song on the work disk, then moved out: the runner sends *.zip to the private draft release only
  need bench $PY tools/stemtrain/jobs/splitter_bench.py "$IN" "$OUT/splitter" --usd-per-hr "$USD_PER_HR" ${REHEARSE:+--seconds 8}
}

RESPLIT_SONGS=1,2,4,5,6,9,11,13,16,18,20,21,22,24,26,29,30,33,34,36,40,41,42,44,46,47,48,49,50,51
resplit() {   # resplit-mega: the 30 prepared songs again (intro-inputs.json order numbers), Mega53 alone, same zip layout as stems-batch (JOB_SONGS)
  need install install || return 1
  need weights weights mega || return 1
  local songs="${JOB_SONGS:-$RESPLIT_SONGS}"
  [ -n "${REHEARSE:-}" ] && songs=${songs%%,*}            # rehearsal: the first song only, 8 s
  need batch $PY tools/stemtrain/listen_render.py "$IN" "$W/resplit-flac" --batch --index intro-inputs.json --recipe mega \
    --songs "$songs" --zip-dir "$OUT/batch" --deadline "$(( DEADLINE - 120 ))" --usd-per-hr "$USD_PER_HR" ${REHEARSE:+--seconds 8}
}

log "mode $MODE, $(left) s to the deadline, rehearse=${REHEARSE:-0}"
case $MODE in
  batch) batch ;;
  groove) groove ;;
  splitbench) splitbench ;;
  resplit) resplit ;;
  *) echo "unknown mode $MODE"; exit 2 ;;
esac
rc=$?
[ ${#FAILED[@]} -gt 0 ] && [ $rc -eq 0 ] && rc=1
printf '{"mode": "%s", "exit": %d, "required_failed": "%s", "degraded": "%s"}\n' "$MODE" "$rc" "${FAILED[*]}" \
  "${DEGRADED[*]}" > "$OUT/status.json"
log "end, exit $rc; required steps failed: ${FAILED[*]:-none}; degraded: ${DEGRADED[*]:-none}"
exit $rc
