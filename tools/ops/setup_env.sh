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
# machine that never remixes loads none: DJAI_PRODUCER_PACKS=core (the usual instruments and the recorded drum hits, about
# 420 MB), all (about 1.5 GB), or pack names with commas. A pack that does not come leaves its sounds out and stops nothing here.
want="${DJAI_PRODUCER_PACKS:-}"
if [ "$want" = core ]; then
  want="$(PYTHONPATH=src /opt/djai/bin/python -c 'from djai.lean.producer import packs
print(*packs.CORE_PACKS, *(n for n in packs.packs() if n.startswith("hits")))')"
fi
if [ -n "$want" ]; then
  PYTHONPATH=src /opt/djai/bin/python -m djai.lean.producer.packs fetch ${want//,/ } ||
    echo "not every sound pack came; run the set-up again, or: PYTHONPATH=src /opt/djai/bin/python -m djai.lean.producer.packs fetch"
else
  echo "producer: recorded sounds not fetched; a machine that remixes sets DJAI_PRODUCER_PACKS=core (or all) and runs this again"
fi
