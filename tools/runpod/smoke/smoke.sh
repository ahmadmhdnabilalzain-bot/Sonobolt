#!/usr/bin/env bash
# runpod-run job runpod-smoke (tools/runpod/jobs.json): proves the whole RunPod path end to end for a few cents. Nothing is
# installed or downloaded: it records nvidia-smi and runs a 10 s CUDA matmul check with the image's torch when it has one, writes text to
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
# Which python has torch? The image's own torch is not assumed (run 47247753092: `python3` had none). Candidates are tried in
# order and each is logged; with no torch the check still passes on nvidia-smi plus a pure-python timing loop (torch: absent is recorded).
PYBIN=""
for c in python3 /opt/conda/bin/python /usr/local/bin/python3 /usr/bin/python3 python; do
  p=$(command -v "$c" 2> /dev/null) || continue
  if "$p" -c "import torch" 2> /dev/null; then echo "python with torch: $p" | tee -a "$OUT/smoke.log"; PYBIN=$p; break; fi
  echo "python without torch: $p ($("$p" -V 2>&1))" | tee -a "$OUT/smoke.log"
done
[ -n "$PYBIN" ] || PYBIN=$(command -v python3 || command -v python)
"$PYBIN" - "$OUT" <<'PY' 2>&1 | tee -a "$OUT/smoke.log" || rc=1
import hashlib, json, sys, time
out = sys.argv[1]
try:
    import torch
except ImportError:
    torch = None
rep = {"python": sys.version.split()[0], "torch": getattr(torch, "__version__", None), "cuda": bool(torch and torch.cuda.is_available())}
t0, n = time.time(), 0
limit = 10 if rep["cuda"] else 2
if rep["cuda"]:
    dev = "cuda"
    x = torch.randn(1024, 1024, device=dev)
    while time.time() - t0 < limit:
        x = (x @ x).tanh()
        n += 1
    torch.cuda.synchronize()
    ok = bool(torch.isfinite(x).all())
    rep["device"] = torch.cuda.get_device_name(0)
else:                                   # no torch or no CUDA: a pure-python loop proves only that the pod runs code (nvidia-smi above proves the card)
    h = b"x"
    while time.time() - t0 < limit:
        h = hashlib.sha256(h).digest()
        n += 1
    ok = n > 0
    rep["device"] = "cpu (no torch)" if torch is None else "cpu"
rep.update(iterations=n, seconds=round(time.time() - t0, 1), ok=ok)
json.dump(rep, open(f"{out}/smoke.json", "w"), indent=1)
print(rep)
sys.exit(0 if ok else 1)
PY
echo "{\"exit\": $rc}" > "$OUT/status.json"
exit $rc
