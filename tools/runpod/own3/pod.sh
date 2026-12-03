#!/usr/bin/env bash
# The pod side of the own3-* jobs in tools/runpod/jobs.json (runner: tools/runpod/runner.py). Design:
# docs/stems/OWN-3STEM-MODEL.md. One script, four modes, each job's entry is a thin wrapper (baseline.sh, train.sh,
# surgery.sh, eval.sh). Contract as tools/stemtrain/pod_entry.sh: IN_DIR, OUT_DIR (text to the artifact, *.pt/*.ckpt to the
# private draft release djai-private-own3-weights-20261203, nothing else leaves; no audio, DJAI-037), POD_DEADLINE_AT,
# REHEARSE=1 on a CPU runner. JOB_VERSION is the stage (train: f1|f2|d1, or f1-cont|f2-cont|d1-cont to resume) or the checkpoint to score (eval: init|f1|f2|d1).
#
# Money: the runner cuts the pod's life so (price + disk) x hours <= the dispatch's max_usd (workflow input). The pod
# deletes itself at its deadline whatever happens here, and its name carries that deadline, so the hourly sweep ends a
# leaked one. This script adds no limit of its own beyond passing the CLI an explicit --max-usd = the rate x the time left.
#
# Fail early and cheaply: before any GPU work it installs only numpy/scipy/soundfile (about 1 minute), checks the hosts
# of the 15 held-out tracks (own3_eval.py reach), fetches them (3 rounds), and stops with exit 4 unless at least
# OWN3_MIN_TRACKS (15) are complete and hash-checked: a run on fewer tracks would not be comparable with R0.
set -uo pipefail
MODE=${1:?mode: baseline | train | surgery | eval}
ROOT=$(pwd)
OUT=${OUT_DIR:-$ROOT/out}
IN=${IN_DIR:-$ROOT/in}
W=${OWN3_WORK:-/root/w}
DEADLINE=${POD_DEADLINE_AT:-$(( $(date +%s) + 3600 ))}
USD_PER_HR=${OWN3_USD_PER_HR:-0.82}        # the jobs' max_price_per_hr (0.80) plus disk: an upper bound, not the bill
MIN_TRACKS=${OWN3_MIN_TRACKS:-15}
mkdir -p "$OUT" "$W"
T0=$(date +%s)
log() { echo "[$(( $(date +%s) - T0 )) s] $*"; }
left() { echo $(( DEADLINE - $(date +%s) )); }
step() {
  local name=$1; shift
  local t=$(date +%s)
  log "step $name"
  "$@" > "$OUT/$name.log" 2>&1
  local rc=$?
  echo "{\"step\": \"$name\", \"exit\": $rc, \"s\": $(( $(date +%s) - t ))}" >> "$OUT/steps.jsonl"
  [ $rc -eq 0 ] || { log "step $name failed ($rc):"; tail -n 20 "$OUT/$name.log"; }
  return $rc
}
FAILED=()
DEGRADED=()
need() { step "$@" || { FAILED+=("$1"); return 1; }; }
may() { step "$@" || { DEGRADED+=("$1"); return 1; }; }
finish() {   # finish RC: status.json, then exit; a failed required step makes the entry exit non-zero
  local rc=${1:-0}
  [ ${#FAILED[@]} -gt 0 ] && [ "$rc" -eq 0 ] && rc=1
  printf '{"mode": "%s", "stage": "%s", "exit": %d, "required_failed": "%s", "degraded": "%s"}\n' "$MODE" "${JOB_VERSION:-}" "$rc" \
    "${FAILED[*]}" "${DEGRADED[*]}" > "$OUT/status.json"
  log "end, exit $rc; required failed: ${FAILED[*]:-none}; degraded: ${DEGRADED[*]:-none}"
  exit "$rc"
}

export PYTHONPATH=$ROOT/src:$ROOT
export DJAI_STEM_WEIGHTS=$W/weights
LS_ROOT=$W/licence-safe              # the 15 held-out tracks (every job)
LS_TUNE=$W/licence-safe-tune         # the 15 tune tracks (train only): a separate root, so the two halves never mix
PYE=/e/bin/python       # small env: numpy scipy soundfile
PY=/v/bin/python        # full env with torch

small_env() {
  python3 -m pip install -q --break-system-packages uv 2> /dev/null || python3 -m pip install -q uv
  python3 -m uv venv -q --python 3.11 /e && python3 -m uv pip install -q --python /e/bin/python numpy scipy soundfile pyyaml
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
  (apt-get update -qq && apt-get install -y -qq ffmpeg libsndfile1) > /dev/null 2>&1 || true
  python3 -m uv venv -q --python 3.11 /v
  python3 -m uv pip install -q --python /v/bin/python --index-url "https://download.pytorch.org/whl/$idx" "torch==$ver"
  grep -vE '^(torch|torchaudio)==' constraints-lean.txt > /tmp/c.txt
  python3 -m uv pip install -q --python /v/bin/python -c /tmp/c.txt numpy scipy soundfile soxr librosa pyyaml einops \
    rotary-embedding-torch packaging
  rm -rf /tmp/uvc
  $PY -c "import torch, sys; print(torch.__version__, torch.cuda.is_available(), sys.version.split()[0])"
}

weights() {   # weights NAME...: the pinned checkpoints (hash-checked by stems_local.fetch)
  $PY - "$@" <<'PYEOF'
import sys
from djai.lean import stems_local as L
for name in sys.argv[1:]:
    spec = L.MODELS[name]
    for k in ("ckpt", "yaml"):
        print(L.fetch(*spec[k], L._weights_dir({**L.SETTINGS, "weights_dir": None}) / L.file_name(name, spec[k][0])))
PYEOF
}

reach() { $PYE tools/stemlab/own3_eval.py reach --out "$OUT/reachability.json"; }

fetch_side() {   # fetch_side SIDE: the tracks of one half, up to 3 rounds (fetch keeps what is already hash-checked)
  local side=$1 ids rc=1 i root=$LS_ROOT
  [ "$side" = tune ] && root=$LS_TUNE
  ids=$($PYE tools/stemlab/own3_eval.py tracks --side "$side")
  for i in 1 2 3; do
    $PYE tools/qa/stembench/licence_safe_fetch.py fetch "$root" --tracks $ids && { rc=0; break; }
    log "fetch round $i of 3 incomplete; waiting 60 s"
    [ -n "${REHEARSE:-}" ] || sleep 60
  done
  cp "$root/fetch_summary.json" "$OUT/fetch_summary_$side.json" 2> /dev/null
  $PYE - "$root/fetch_summary.json" "$MIN_TRACKS" "$side" <<'PYEOF'
import json, sys
s = json.load(open(sys.argv[1]))
need = min(int(sys.argv[2]), s["tracks"]) if sys.argv[3] == "tune" else int(sys.argv[2])
print(json.dumps(s))
sys.exit(0 if s["complete"] >= need else 4)
PYEOF
  return $?
}

# The cheap front door: small env, reachability, the held-out data. Exit 4 before any GPU work when the data is not there.
front_door() {
  need small_env small_env || finish 1
  # R0c needs heads named drums, bass, vocal (percussion too for r0c-perc) in Mega53's own config: print them, stop clearly
  [ "$MODE" = baseline ] && { need heads $PYE tools/stemlab/own3_eval.py heads --out "$OUT/heads.json" || { cat "$OUT/heads.log"; finish 1; }; }
  may reach reach || log "a host did not answer from the pod; the fetch below decides"
  need fetch_held_out fetch_side held-out || { log "held-out data unreachable: stopping before the GPU steps"; finish 4; }
}

baseline_json() {   # the newest own3_r0.json from the mirrored own3-baseline zip in IN_DIR (runpod-own3-baseline-<run id>.zip)
  $PYE - "$IN" "$W/r0" <<'PYEOF'
import re, sys, zipfile
from pathlib import Path
zips = sorted(Path(sys.argv[1]).rglob("runpod-own3-baseline-*.zip"), key=lambda p: int(re.search(r"-(\d+)\.zip$", p.name).group(1)) if re.search(r"-(\d+)\.zip$", p.name) else 0)
for z in reversed(zips):
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            if Path(n).name == "own3_r0.json":
                zf.extract(n, sys.argv[2]); print(Path(sys.argv[2]) / n); sys.exit(0)
sys.exit(1)
PYEOF
}

newest_asset() {   # newest_asset SUFFIX: the asset of the highest run id in IN_DIR named <job>-<run id>-SUFFIX
  $PYE - "$IN" "$1" <<'PYEOF'
import re, sys
from pathlib import Path
best = [(int(m.group(1)), f) for f in Path(sys.argv[1]).rglob("*") if f.is_file()
        and (m := re.fullmatch(r"own3-[a-z]+-(\d+)-" + re.escape(sys.argv[2]), f.name))]
print(max(best)[1] if best else "")
PYEOF
}

stage_ckpt() {   # stage_ckpt STAGE: the checkpoint a stage left (init = surgery's)
  case $1 in
    init) newest_asset own3_init.pt ;;
    f1|f2|d1) newest_asset "own3_$1_best.pt" ;;
    *) echo "" ;;
  esac
}

eval_system() {   # eval_system NAME SYSTEM [BASELINE_JSON]: own3_eval on the held-out windows, text outputs only
  local name=$1 system=$2 base=${3:-}
  $PY tools/stemlab/own3_eval.py run --system "$system" --name "$name" --root "$LS_ROOT" --out "$OUT/$name" ${base:+--baseline "$base"} \
    ${REHEARSE:+--min-tracks 0}
}

# ------------------------------------------------------------------ modes
baseline() {   # R0 (today's cascade in 3 stems) and R0c (Mega53 alone), no training. Needs the held-out tracks only.
  front_door
  need install install || finish 1
  need weights weights bsr4 syh mega || finish 1
  need r0 eval_system r0 r0 || true
  [ -f "$OUT/r0/own3_r0.json" ] || finish 1
  need r0c eval_system r0c r0c "$OUT/r0/own3_r0.json" || true
  finish 0
}

surgery() {   # Mega53 v1.0.21 -> the 2-head Sonobolt start (rhythm from drums + bass, vocals from vocal): djai.lean.stems_sonobolt
  [ -f src/djai/lean/stems_sonobolt.py ] || { echo "src/djai/lean/stems_sonobolt.py is not in this tree (session T1a): stopping before the install"; finish 2; }
  need small_env small_env || finish 1
  need install install || finish 1
  need weights weights mega || finish 1
  local d=$W/weights
  # CLI of PR #329 (T1a): the pinned checkpoint and config in, the cut checkpoint (format sonobolt-splitter-1) out, a parity
  # report (outputs vs Mega53's own) as JSON; rhythm = drums + bass heads as R0c, no percussion head
  need surgery $PY -m djai.lean.stems_sonobolt surgery --ckpt "$d/mvsep_mega_model_bs_roformer_53_stems_v1.ckpt" \
    --config "$d/mvsep_mega_model_bs_roformer_53_stems.yaml" --out "$OUT/own3_init.pt" --report "$OUT/surgery_report.json" \
    --rhythm-sources drums,bass --vocals-source vocal
  finish 0
}

train() {   # JOB_VERSION f1|f2|d1 (fresh) or f1-cont|f2-cont|d1-cont (resume the stage's --out from the weights release)
  local ver=${JOB_VERSION:?stage f1|f2|d1, or STAGE-cont to resume (the workflow input version)}
  local stage=${ver%-cont} cont=0
  [ "$ver" != "$stage" ] && cont=1
  local up; up=$(echo "$stage" | tr a-z A-Z)
  [ -f tools/stemtrain/own3/train.py ] || { echo "tools/stemtrain/own3/train.py is not in this tree (session T1b): stopping before the install"; finish 2; }
  front_door
  need fetch_tune fetch_side tune || { log "tune-half data unreachable"; finish 4; }
  need install install || finish 1
  # CLI of tools/stemtrain/own3/train.py (PR #327): F1 --init = the surgery output; F2/D1 --init = the previous stage's best.pt
  # and --base = the surgery output (it supplies the architecture). Resume = the same command with the same --out.
  local base; base=$(stage_ckpt init)
  [ -n "$base" ] && [ -f "$base" ] || { echo "no own3_init.pt (own3-surgery) in IN_DIR"; finish 2; }
  local prev=init init=$base baseargs=""
  if [ "$stage" != f1 ]; then
    [ "$stage" = f2 ] && prev=f1; [ "$stage" = d1 ] && prev=f2
    init=$(stage_ckpt "$prev")
    [ -n "$init" ] && [ -f "$init" ] || { echo "no $prev checkpoint (own3_${prev}_best.pt) in IN_DIR for stage $up"; finish 2; }
    baseargs="--base $base"
  fi
  # --data: an UNPACKED dir: licence-safe/ at the index paths (the TUNE half only, fetched above), and for D1 drums/ and
  # teacher/<id>/{mix,rhythm,vocals}.wav from an own3-data-*.tar of IN_DIR (private release), untarred here
  mkdir -p "$W/data"
  ln -sfn "$LS_TUNE" "$W/data/licence-safe"
  for t in "$IN"/own3-data-*.tar; do [ -f "$t" ] && tar xf "$t" -C "$W/data"; done
  local held; held=$($PYE tools/stemlab/own3_eval.py tracks)
  $PYE - "$W/data" $held <<'PYEOF' || { echo "a held-out track is in the training data: refusing"; finish 5; }
import sys
from pathlib import Path
names = {p.name for p in Path(sys.argv[1]).rglob("*")}
bad = sorted(set(sys.argv[2:]) & names)
print("held-out names found in the training data:", bad)
sys.exit(1 if bad else 0)
PYEOF
  # a -cont dispatch restores the whole --out of the earlier one (best, last and both resume files; uploaded as
  # own3_<stage>_<file> by the dispatch before) so the CLI resumes by itself
  mkdir -p "$W/train"
  if [ $cont = 1 ]; then
    local f got=0
    for f in best.pt last.pt resume-state.pt resume-adam.pt; do
      local a; a=$(newest_asset "own3_${stage}_$f")
      if [ -n "$a" ] && [ -f "$a" ]; then cp "$a" "$W/train/$f"; got=$((got + 1)); fi
    done
    [ -f "$W/train/resume-state.pt" ] && [ -f "$W/train/resume-adam.pt" ] || { echo "no resume pair for $up in IN_DIR"; finish 2; }
    log "resuming $up from $got restored files"
  fi
  # Money: --max-usd = this pod's rate x the time it has left less 15 minutes (the held-out scoring below), floor 0.05; the
  # runner already cut the pod's life to <= the dispatch's max_usd, so this can never exceed it. --usd-per-hour is the
  # jobs' price cap plus disk (0.82), an upper bound: the real pod price is not passed to the pod. --max-seconds makes the
  # CLI stop by itself with resume files before the deadline; `timeout` is the backstop.
  local usd secs
  secs=$(( $(left) - 900 ))
  usd=$(awk -v l="$secs" -v r="$USD_PER_HR" 'BEGIN {v = l / 3600 * r; if (v < 0.05) v = 0.05; printf "%.2f", v}')
  need train timeout "$(( secs + 120 ))" $PY -m tools.stemtrain.own3.train --stage "$up" --init "$init" $baseargs \
    --data "$W/data" --out "$W/train" --max-usd "$usd" --usd-per-hour "$USD_PER_HR" --max-seconds "$secs"
  # to the private weights release (*.pt): best as own3_<stage>_best.pt, and last + the resume pair so the next dispatch
  # (STAGE-cont) continues; text (metrics.jsonl, summary.json with its `stopped` reason) to the artifact
  local f
  for f in best.pt last.pt resume-state.pt resume-adam.pt; do
    [ -f "$W/train/$f" ] && cp "$W/train/$f" "$OUT/own3_${stage}_$f"
  done
  [ -f "$OUT/own3_${stage}_best.pt" ] || { echo "no best.pt in $W/train"; finish 1; }
  cp "$W"/train/*.json "$W"/train/*.jsonl "$OUT/" 2> /dev/null
  # score the best at once on the held-out tracks, paired with R0 when the baseline zip is in IN_DIR (G1 after f1, G2 after f2)
  local r0; r0=$(baseline_json)
  may "eval_$stage" eval_system "own3_$stage" "$OUT/own3_${stage}_best.pt" ${r0:+"$r0"}
  finish 0
}

evaluate() {   # JOB_VERSION init|f1|f2|d1: a checkpoint of the weights release on the held-out tracks, paired with R0
  local stage=${JOB_VERSION:?checkpoint to score: init|f1|f2|d1 (the workflow input version)}
  front_door
  need install install || finish 1
  local ck; ck=$(stage_ckpt "$stage")
  [ -n "$ck" ] && [ -f "$ck" ] || { echo "no $stage checkpoint in IN_DIR"; finish 2; }
  local base; base=$(baseline_json) || log "no own3_r0.json: scoring without the paired table"
  need "eval_$stage" eval_system "own3_$stage" "$ck" ${base:+"$base"}
  finish 0
}

log "mode $MODE stage ${JOB_VERSION:-none}, $(left) s to the deadline, rehearse=${REHEARSE:-0}"
case $MODE in
  baseline) baseline ;;
  surgery) surgery ;;
  train) train ;;
  eval) evaluate ;;
  *) echo "unknown mode $MODE"; exit 2 ;;
esac
