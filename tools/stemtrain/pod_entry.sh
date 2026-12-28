#!/usr/bin/env bash
# The pod side of the stems jobs in tools/runpod/jobs.json (runner: tools/runpod/runner.py, PR #258).
#
#   bash tools/stemtrain/pod_entry.sh                 # smoke: the stems-finetune-smoke job (Gate 0 on the pod + GPU check)
#   bash tools/stemtrain/pod_entry.sh train HEAD      # train-drums / train-bass / train-vocals (continues across dispatches)
#   bash tools/stemtrain/pod_entry.sh eval            # eval-scoreboard: the eligible public models, cascade, tuning
#   bash tools/stemtrain/pod_entry.sh competitors     # eval-competitors: every other public model, same songs
#   bash tools/stemtrain/pod_entry.sh parts           # eval-parts: the fine-tuned parts against the cascade, same songs
#   bash tools/stemtrain/pod_entry.sh batch           # stems-batch: any songs, any recipe, one zip of 4 FLACs per song (JOB_VERSION, JOB_SONGS)
#   bash tools/stemtrain/pod_entry.sh groove          # groove-batch: stems and 8-bar groove intros (jobs/groove_batch.py; JOB_SONGS)
#   bash tools/stemtrain/pod_entry.sh splitbench      # splitter-bench: the splitter service on 4 of the owner's songs
#   bash tools/stemtrain/pod_entry.sh listen          # listen-render: 3 songs x 4 stems as FLAC for the owner's ears (JOB_VERSION)
#
# Contract (runner.py BOOT): the working directory holds the shipped paths; IN_DIR (inputs from a private draft release,
# may be empty), OUT_DIR (everything to bring back: text to the workflow artifact, *.ckpt/*.pt to the job's private
# DRAFT release, anything else dropped), POD_DEADLINE_AT (epoch second; this script is killed then, 10 minutes before
# the pod deletes itself), REHEARSE=1 on the GitHub runner's CPU (no GPU, no RunPod money: everything tiny).
# No secret reaches this script. Audio never goes into OUT_DIR (only numbers, logs and weights). MUSDB is fetched here
# for evaluation only and deleted when the evaluation ends; training refuses it (DJAI-240, licence_safe.refuse_restricted).
set -uo pipefail
MODE=${1:-smoke}
HEAD=${2:-drums}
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

# ------------------------------------------------------------------ install (as tools/qa/gpu_test/pod.py does)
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
WEIGHTS=$W/weights
SOURCES=$W/sources
LS_ROOT=$W/licence-safe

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

sources() {   # the training material of tools/stemtrain/sources.json, sha256-checked: from IN_DIR when a file was
  # shipped as a release asset named src-<base name> (if a host refuses the pod), else from its own URL
  $PY - "$SOURCES" "$IN" <<'EOF'
import json, shutil, sys, urllib.request
from pathlib import Path
sys.path.insert(0, "tools/stemtrain")
import sources as S
root, shipped = Path(sys.argv[1]), Path(sys.argv[2])
bad = []
for r in json.loads(S.MANIFEST.read_text()):
    dest = root / r["file"]
    local = shipped / ("src-" + Path(r["file"]).name)
    if local.exists() and not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local, dest)
    if not dest.exists() or S.sha256(dest) != r["sha256"]:
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            req = urllib.request.Request(r["url"], headers={"User-Agent": "sonobolt-stemtrain/1"})
            dest.write_bytes(urllib.request.urlopen(req, timeout=120).read())
        except OSError as e:
            bad.append(f"{r['file']}: {type(e).__name__}")
            continue
    if S.sha256(dest) != r["sha256"]:
        bad.append(f"{r['file']}: sha256 differs")
        dest.unlink()
print(json.dumps({"files": len(json.loads(S.MANIFEST.read_text())), "failed": bad}))
sys.exit(1 if bad else 0)
EOF
}

licence_safe() {   # licence_safe() SET...: fetch the tracks of the named gates sets (or "all"), verified against the index
  local ids
  ids=$($PY - "$@" <<'EOF'
import sys
sys.path.insert(0, "tools/stemtrain"); sys.path.insert(0, "tools/qa/stembench")
import gates, licence_safe as LS
want = sys.argv[1:]
if "all" in want:
    print(" ".join(t["id"] for t in LS.load_index()))
else:
    print(" ".join(i for s in want for i in getattr(gates, s.upper())))
EOF
)
  $PY tools/qa/stembench/licence_safe_fetch.py fetch "$LS_ROOT" --tracks $ids
}

# yaml copy with the money this pod may burn per hour and the GPU chunk/batch that fit 24 GB (GPU-TEST.md: 3 s x 2
# = 18.3 GB measured on an A5000; the yaml's 11 s x 2 does not fit any card under US$1/h)
config() {   # config SRC DST
  $PY - "$1" "$2" "$USD_PER_HR" <<'EOF'
import sys, yaml
c = yaml.safe_load(open(sys.argv[1]))
c["budget"]["usd_per_hour"] = float(sys.argv[3])
yaml.safe_dump(c, open(sys.argv[2], "w"))
EOF
}

gpu_mem_gb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2> /dev/null | head -1 | awk '{print int($1/1024)}'; }

newest_resume() {   # the resume pair of the newest earlier dispatch in IN_DIR (asset names: JOB-RUNID-resume-*.pt)
  $PY - "$IN" "$1" <<'EOF'
import re, sys
from pathlib import Path
best = {}
for f in Path(sys.argv[1]).rglob("*resume-*.pt"):
    m = re.search(r"-(\d+)-(?:.*_)?(resume-(?:state|adam)\.pt)$", f.name)
    if m and f.name.startswith(sys.argv[2]):
        best.setdefault(int(m.group(1)), {})[m.group(2)] = f
full = [r for r in sorted(best) if len(best[r]) == 2]
if full:
    print(" ".join(str(best[full[-1]][k]) for k in ("resume-state.pt", "resume-adam.pt")))
EOF
}

# ------------------------------------------------------------------ modes
smoke() {
  need install install || return 1
  need weights weights bsr4 syh mega || return 1
  need preflight $PY tools/stemtrain/train.py preflight tools/stemtrain/run_a.yaml "$WEIGHTS"
  cp "$OUT/preflight.log" "$OUT/preflight.json"
  # Gate 0 steps 2 to 4 (FINETUNE-RUN.md): ep_17 in the cascade and direct on the 13 EDM windows, plus the metal and
  # world/funk guardrails, with Mega53 references and truth mode. Step 0's anchor is void (gilliaan not run, NC-SA).
  # A pack the hosts refuse is skipped and counted (fetch_summary.json, degraded); Gate 0 then skips its windows with
  # a count (gate0_skipped.json) and fails only when it scored none.
  if [ -z "${REHEARSE:-}" ]; then
    may fetch_eval licence_safe edm metal world_funk
    cp "$LS_ROOT/fetch_summary.json" "$OUT/fetch_summary.json" 2> /dev/null
    need gate0 $PY tools/stemtrain/evaluate.py "$W/eval" --arms cascade direct --sets edm metal world --root "$LS_ROOT"
    $PY tools/stemtrain/evaluate.py "$W/eval" --summary > "$OUT/gate0_summary.json" 2> "$OUT/gate0_summary.err"
    cp "$W/eval/results.jsonl" "$OUT/gate0_results.jsonl" 2> /dev/null
    cp "$W/eval/skipped.json" "$OUT/gate0_skipped.json" 2> /dev/null
  fi
  # Training check: render a few songs, then 30 steps at each setting that may fit, with peak memory; one resume trip
  local n=12 sec=60 steps=30
  [ -n "${REHEARSE:-}" ] && n=2 sec=8 steps=3
  need sources sources                               # train-* needs exactly these files: find out here, not there
  local synth=""
  [ -f "$SOURCES/groove/groove-v1.0.0-midionly.zip" ] && $PY tools/stemtrain/sources.py check "$SOURCES" > /dev/null 2>&1 \
    || synth=--synthetic-only
  need render $PY tools/stemtrain/train.py render tools/stemtrain/run_a.yaml "$SOURCES" "$W/data" --train $n --val 1 \
    --seconds $sec $synth
  config tools/stemtrain/run_a.yaml "$W/run_a.yaml"
  local settings="132300:2 242550:1"
  [ -n "${REHEARSE:-}" ] && settings="44100:1"
  local big=0
  [ "$(gpu_mem_gb)" -ge 40 ] 2> /dev/null && big=1
  for s in $settings; do
    local c=${s%:*} b=${s#*:} how=need
    [ "$c" = 242550 ] && [ $big = 0 ] && how=may        # 5.5 s x 1 is train's setting on 40 GB cards only
    $how "train_${c}_${b}" $PY tools/stemtrain/train.py train "$W/run_a.yaml" "$WEIGHTS" "$W/data" "$W/t_${c}_${b}" \
      --max-steps $steps --chunk "$c" --batch "$b" --val-songs 1
    cp "$W/t_${c}_${b}/summary.json" "$OUT/train_${c}_${b}.json" 2> /dev/null
    cp "$W/t_${c}_${b}/log.jsonl" "$OUT/train_${c}_${b}.log.jsonl" 2> /dev/null
  done
  # Resume across dispatches: stop at a deadline mid-epoch, continue from the files, compare with one straight run
  need resume $PY tools/stemtrain/resume_check.py "$W/run_a.yaml" "$WEIGHTS" "$W/data" "$W/resume"
  cp "$W/resume/resume_check.json" "$OUT/" 2> /dev/null
  return 0
}

train() {
  local cfg=tools/stemtrain/run_${HEAD}.yaml
  [ "$HEAD" = drums ] && cfg=tools/stemtrain/run_a.yaml
  [ -f "$cfg" ] || { echo "no config for head $HEAD ($cfg)"; return 2; }
  need install install || return 1
  local base
  base=$($PY -c "import yaml; print(yaml.safe_load(open('$cfg'))['base']['model'])")
  need weights weights "$base" || return 1
  need sources sources || return 1                   # training data must be exactly the manifest's
  if [ "$HEAD" = vocals ]; then                      # 3 files, 7.8 min of voice today: too little to teach a vocals model
    $PY - "$SOURCES" <<'EOF2' || { echo "train-vocals refused: under 2 h of licensed voice in sources.json"; return 2; }
import json, sys
import soundfile as sf
from pathlib import Path
sys.path.insert(0, "tools/stemtrain")
import sources as S
s = sum(sf.info(str(Path(sys.argv[1]) / r["file"])).duration for r in json.loads(S.MANIFEST.read_text()) if r["role"] == "vocals")
print(f"licensed voice: {s / 60:.1f} min")
sys.exit(0 if s >= 7200 else 1)
EOF2
  fi
  local n=600 val=40 sec=60
  [ -n "${REHEARSE:-}" ] && n=2 val=1 sec=8
  need render $PY tools/stemtrain/train.py render "$cfg" "$SOURCES" "$W/data" --train $n --val $val --seconds $sec || return 1
  config "$cfg" "$W/run.yaml"
  local resume="" pair
  pair=$(newest_resume "train-$HEAD")
  if [ -n "$pair" ]; then
    mkdir -p "$W/resume"
    for f in $pair; do ln -sf "$f" "$W/resume/$(echo "$f" | sed 's/.*\(resume-[a-z]*\.pt\)$/\1/')"; done
    resume="--resume $W/resume"
    log "continuing from $pair"
  fi
  local chunk=132300 batch=2
  [ "$(gpu_mem_gb)" -ge 40 ] 2> /dev/null && chunk=242550
  [ -n "${REHEARSE:-}" ] && chunk=44100 batch=1
  local spent
  spent=$(awk -v s="$(( $(date +%s) - T0 ))" -v r="$USD_PER_HR" 'BEGIN {printf "%.4f", s / 3600 * r}')
  # stop 25 minutes before the kill: last validation (40 songs), saving about 2 GB, and the copy back
  need train $PY tools/stemtrain/train.py train "$W/run.yaml" "$WEIGHTS" "$W/data" "$OUT/$HEAD" --chunk $chunk \
    --batch $batch --spent "$spent" --deadline-at $(( DEADLINE - 1500 )) $resume
  cp "$OUT/$HEAD/summary.json" "$OUT/train_summary.json" 2> /dev/null
  $PY - "$OUT/$HEAD" "$HEAD" <<'EOF2'
import json, shutil, sys
from pathlib import Path
d, head = Path(sys.argv[1]), sys.argv[2]
s = json.loads((d / "summary.json").read_text())
# the best validated epoch so far, also when the run continues in another dispatch: the pilot (DJAI-268) is judged on
# the first dispatch's best epoch; a later dispatch's *_best.ckpt supersedes it (eval-parts takes the newest run id)
if s.get("best_epoch") is not None and s["best_epoch"] >= 0 and (d / f"{head}_ep{s['best_epoch']}.ckpt").exists():
    shutil.copy2(d / f"{head}_ep{s['best_epoch']}.ckpt", d / f"{head}_best.ckpt")
    print("best epoch", s["best_epoch"], "->", f"{head}_best.ckpt", "(run finished)" if s.get("finished") else "(run continues)")
EOF2
  return 0
}

small_env() {   # numpy and soundfile only, for cutting clips before tools/stemlab/pod.py builds its own /v
  python3 -m pip install -q --break-system-packages uv 2> /dev/null || python3 -m pip install -q uv
  python3 -m uv venv -q --python 3.11 /e && python3 -m uv pip install -q --python /e/bin/python numpy scipy soundfile
}

clips() {   # the scoreboard's songs: MUSDB test clips (evaluation only) and one window of every licence-safe track
  need clips "$1" tools/stemtrain/eval_clips.py "$W/songs/musdb" --licence-safe "$LS_ROOT" ${REHEARSE:+--rehearse}
  local rc=$?
  cp "$W/songs/musdb/clips.json" "$OUT/clips.json" 2> /dev/null
  cp "$W/songs/musdb/clips_skipped.json" "$OUT/clips_skipped.json" 2> /dev/null
  return $rc
}

eval_all() {   # eval-scoreboard (STEMLAB_SET a) and eval-competitors (b): see tools/stemlab/pod.py
  local set=${1:-a}
  (apt-get update -qq && apt-get install -y -qq libsndfile1) > /dev/null 2>&1 || true
  need small_env small_env || return 1
  clips /e/bin/python || return 1            # no clips: nothing to score, stop before paying for models
  # set a: the public models a product may use, their cascades and tuning variants; the rest of the hour budget is for
  # weights, the tuning, the cascade and the tables. Set b: every other public model, for the comparison only.
  local reserve=2700                                # tuning ~10 min, weights, the cascade ~15 min, the tables
  [ "$set" = b ] && reserve=900
  need stemlab env SONGS_DIR="$W/songs" RESULT_PATH="$OUT/stemlab_results.json" POD_EXPIRES_AT=$(( DEADLINE - reserve )) \
    STEMLAB_WORK="$W/stemlab" STEMLAB_SET="$set" ${REHEARSE:+SHORT=8 FORCE_TORCH_INDEX=cpu} python3 tools/stemlab/pod.py
  if [ "$set" = a ]; then
    # DJAI-297: tune on the tune half from the cached separations, report the held-out half (tools/stemtrain/tune.py)
    local how=need
    [ -n "${REHEARSE:-}" ] && how=may              # two rehearsal clips may both fall on one half
    $how tune $PY tools/stemtrain/tune.py "$W/stemlab" "$OUT/stemlab_results.json" --out "$OUT/tune"
  fi
  rm -rf "$W/stemlab/o"
  if [ "$set" = a ]; then
    need weights weights bsr4 syh mega
    need cascade $PY tools/stemtrain/eval_parts.py "$W/songs/musdb" "$OUT/parts_cascade.jsonl"
  fi
  rm -rf "$W/songs" "$OUT/stems"                     # MUSDB is evaluation only and leaves with the pod's disk; no audio out
  local rows=("$OUT/stemlab_results.json")
  [ -f "$OUT/parts_cascade.jsonl" ] && rows+=("$OUT/parts_cascade.jsonl")
  need scoreboard $PY tools/qa/stems_scoreboard.py "${rows[@]}" --out "$OUT/scoreboard"
  [ -f "$OUT/tune_rows.jsonl" ] && need scoreboard_heldout $PY tools/qa/stems_scoreboard.py "${rows[@]}" "$OUT/tune_rows.jsonl" \
    --split held-out --out "$OUT/scoreboard_heldout"
  return 0
}

part_args() {   # sets args=(--part HEAD CKPT YAML ARCH ...) from the *_best.ckpt of each head in IN_DIR
  local head ck
  args=()
  for head in drums bass vocals; do
    ck=$($PY - "$IN" "$head" <<'EOF2'
import re, sys
from pathlib import Path
got = [(int(m.group(1)), f.name) for f in Path(sys.argv[1]).glob("*.ckpt")
       if (m := re.fullmatch(rf"train-{sys.argv[2]}(?:-cont)?-(\d+)-.*{sys.argv[2]}_best\.ckpt", f.name))]
print(max(got)[1] if got else "")
EOF2
)
    [ -n "$ck" ] || continue
    local cfg=tools/stemtrain/run_${head}.yaml
    [ "$head" = drums ] && cfg=tools/stemtrain/run_a.yaml
    $PY - "$cfg" "$W/ft_$head.yaml" <<'EOF2'
import sys, yaml
sys.path.insert(0, "tools/stemtrain")
import train as T
cfg = T.read_yaml(sys.argv[1])
from djai.lean import stems_local as L
name = cfg["base"]["model"]
base = T.read_yaml(L._weights_dir({**L.SETTINGS, "weights_dir": None}) / L.file_name(name, L.MODELS[name]["yaml"][0]))
yaml.safe_dump(T.one_head_config(base, cfg["base"]["head"]), open(sys.argv[2], "w"))
EOF2
    args+=(--part "$head" "$IN/$ck" "$W/ft_$head.yaml" "$($PY -c "import yaml; print(yaml.safe_load(open('$cfg'))['base'].get('arch', 'bs'))")")
  done
}

parts() {   # inputs: the weights release's *_best.ckpt of each trained head (newest dispatch per head)
  need install install || return 1
  clips $PY || return 1
  need weights weights bsr4 syh mega || return 1
  part_args
  [ ${#args[@]} -gt 0 ] || { echo "no *_best.ckpt in the inputs"; return 2; }
  need parts $PY tools/stemtrain/eval_parts.py "$W/songs/musdb" "$OUT/parts.jsonl" "${args[@]}"
  rm -rf "$W/songs" "$OUT/stems"
  if [ -f "$W/ft_drums.yaml" ] && [ -z "${REHEARSE:-}" ]; then
    # The drums pilot test (DJAI-268, FINETUNE-RUN.md amendment): ep_17 (cascade) and the fine-tuned drums (ft) on the 13
    # EDM windows, median melody-in-drums leak drop on both readings; the windows' tracks were fetched by the clips step
    local ck
    ck=$(printf '%s\n' "${args[@]}" | grep -m1 'drums_best\.ckpt$')
    need pilot $PY tools/stemtrain/evaluate.py "$W/pilot" --arms cascade ft --sets edm --ft "$ck" --ft-yaml "$W/ft_drums.yaml" \
      --root "$LS_ROOT"
    $PY tools/stemtrain/evaluate.py "$W/pilot" --pilot > "$OUT/pilot_summary.json" 2> "$OUT/pilot_summary.err"
    cp "$W/pilot/results.jsonl" "$OUT/pilot_results.jsonl" 2> /dev/null
  fi
  need scoreboard $PY tools/qa/stems_scoreboard.py "$OUT/parts.jsonl" --out "$OUT/scoreboard_parts"
  return 0
}

listen() {   # listen-render: the owner's listening set (DJAI-275). JOB_VERSION baseline | best; songs in IN_DIR
  local ver=${JOB_VERSION:-baseline}
  need install install || return 1
  need weights weights bsr4 syh mega || return 1
  args=()
  [ "$ver" = best ] && { part_args; [ ${#args[@]} -gt 0 ] || { echo "no *_best.ckpt in the inputs: nothing to call best"; return 2; }; }
  need listen $PY tools/stemtrain/listen_render.py "$IN" "$OUT/listen" --version "$ver" "${args[@]}" ${REHEARSE:+--seconds 8}
}

batch() {   # stems-batch: per-song zips of drums/vocals/bass/melody FLAC for any of the owner's songs in intro-inputs.json (JOB_VERSION = recipe, JOB_SONGS = ids)
  local rec=${JOB_VERSION:-cascade}
  need install install || return 1
  need weights weights bsr4 syh mega || return 1
  # FLACs stay on the pod's work disk; only the zips and batch.json go to OUT (-> the private draft release, never Git)
  need batch $PY tools/stemtrain/listen_render.py "$IN" "$W/batch-flac" --batch --index intro-inputs.json --recipe "$rec" --songs "${JOB_SONGS:-all}" \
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
  need weights weights bsr4 syh mega || return 1
  need models $PY tools/stemtrain/jobs/groove_batch.py --models "$OUT/models.json" || return 1
  export HF_HUB_OFFLINE=1                              # fetched above: parallel builds never download
  # work (audio, titles in file names) stays on the pod; OUT holds files named by order number -> the private draft release
  need batch $PY tools/stemtrain/jobs/groove_batch.py "$IN" "$OUT/batch" "$W/groove" --recipe "${JOB_VERSION:-cascade}" \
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

log "mode $MODE head $HEAD, $(left) s to the deadline, rehearse=${REHEARSE:-0}"
case $MODE in
  smoke) smoke ;;
  train) train ;;
  eval) eval_all a ;;
  competitors) eval_all b ;;
  parts) parts ;;
  listen) listen ;;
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
