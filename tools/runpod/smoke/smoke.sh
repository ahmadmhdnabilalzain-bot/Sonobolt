#!/usr/bin/env bash
# runpod-run job runpod-smoke (tools/runpod/jobs.json): proves the whole RunPod path end to end for a few cents. Nothing is
# installed or downloaded: it records nvidia-smi and runs a 10 s CUDA matmul check with the image's own torch, writes text to
# OUT_DIR (the runner copies it back) and exits. Exit 1 when there is no GPU or the check fails, so a broken pod is red.
set -uo pipefail
OUT=${OUT_DIR:-out}
mkdir -p "$OUT"
echo "runpod-smoke start $(date -u +%FT%TZ) deadline_at=${POD_DEADLINE_AT:-none} rehearse=${REHEARSE:-}" | tee "$OUT/smoke.log"
rc=0
if command -v nvidia-smi > /dev/null; then
  nvidia-smi 2>&1 | tee -a "$OUT/smoke.log" > "$OUT/nvidia-smi.txt"
  nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader > "$OUT/gpu.txt" 2>&1 || true
elif [ -z "${REHEARSE:-}" ]; then
  echo "no nvidia-smi on a real pod" | tee -a "$OUT/smoke.log"; rc=1
fi
python3 - "$OUT" <<'PY' 2>&1 | tee -a "$OUT/smoke.log" || rc=1
import json, sys, time
out = sys.argv[1]
import torch
rep = {"torch": torch.__version__, "cuda": torch.cuda.is_available()}
t0, n = time.time(), 0
dev = "cuda" if rep["cuda"] else "cpu"
x = torch.randn(1024, 1024, device=dev)
while time.time() - t0 < (10 if rep["cuda"] else 1):
    x = (x @ x).tanh()
    n += 1
if rep["cuda"]:
    torch.cuda.synchronize()
rep.update(matmuls=n, seconds=round(time.time() - t0, 1), finite=bool(torch.isfinite(x).all()),
           device=torch.cuda.get_device_name(0) if rep["cuda"] else "cpu")
json.dump(rep, open(f"{out}/smoke.json", "w"), indent=1)
print(rep)
sys.exit(0 if rep["finite"] and rep["matmuls"] > 0 else 1)
PY
echo "{\"exit\": $rc}" > "$OUT/status.json"
exit $rc
