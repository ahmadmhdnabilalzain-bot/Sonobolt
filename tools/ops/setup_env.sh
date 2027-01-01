#!/bin/bash
# The engine's machine from nothing: Python 3.11 with the pinned packages in /opt/djai, rubberband, and the two models a build reads.
# Run it in the root of the checkout. Safe to run again.
set -e
export PATH="$PATH:/root/.local/bin" VIRTUAL_ENV=/opt/djai
command -v rubberband > /dev/null || apt-get install -y -qq --no-install-recommends rubberband-cli > /dev/null 2>&1 ||
  { apt-get update -qq && apt-get install -y -qq --no-install-recommends rubberband-cli > /dev/null; }
[ -x /opt/djai/bin/python ] || uv venv -q -p 3.11 /opt/djai
uv pip install -q -c constraints-lean.txt numpy scipy librosa soundfile soxr pyloudnorm matplotlib pytest pytest-xdist fastapi \
  uvicorn python-multipart httpx ruff requests pyyaml torch torchaudio einops rotary-embedding-torch packaging beat-this faster-whisper
HF_HUB_DISABLE_XET=1 /opt/djai/bin/python - <<'P'
from beat_this.inference import File2Beats
from huggingface_hub import snapshot_download

snapshot_download("mobiuslabsgmbh/faster-whisper-large-v3-turbo")
File2Beats(checkpoint_path="final0", device="cpu")
print("ready")
P
# The producer's recorded sounds (free licences, pinned by hash, kept outside the checkout), only when asked for, so that a
# machine that never remixes loads none: DJAI_PRODUCER_PACKS=core (about 340 MB), all (about 1.2 GB), or pack names with commas.
# A pack that does not come leaves its sounds out and stops nothing here.
if [ -n "${DJAI_PRODUCER_PACKS:-}" ]; then
  PYTHONPATH=src /opt/djai/bin/python -m djai.lean.producer.packs fetch ${DJAI_PRODUCER_PACKS//,/ } ||
    echo "not every sound pack came; run the set-up again, or: PYTHONPATH=src /opt/djai/bin/python -m djai.lean.producer.packs fetch"
fi
# The free synthesizer Surge XT (GPL-3), only when asked for: DJAI_SURGE=1. About 10 minutes to build and 500 MB kept outside
# the checkout. Without it the sounds that play on it are left out; nothing else stops.
if [ -n "${DJAI_SURGE:-}" ]; then
  bash tools/ops/setup_surge.sh || echo "Surge XT did not come; run again: bash tools/ops/setup_surge.sh"
fi
