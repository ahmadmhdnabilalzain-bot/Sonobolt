# The cloud environment, to be made again on a new account

Name "Sonobolt", personal, limited network, package managers and MCP servers allowed. No environment variables.

**Hosts needed for the intros:** `lrclib.net`, `huggingface.co`, `us.aws.cdn.hf.co`, `cloud.cp.jku.at`. For lyrics later: `www.shazam.com`. The other hosts of the old environment were for research and are not needed.

**Network secrets** (the owner saves them on a secure card, never in chat; header `Authorization`, prefix `Bearer`): `dashscope-intl.aliyuncs.com` (Qwen listener), `generativelanguage.googleapis.com` (Google listener trial). In a command only: `DJAI_QWEN_API_KEY=placeholder DJAI_QWEN_ENDPOINT=https://dashscope-intl.aliyuncs.com/compatible-mode/v1`; the proxy puts in the real key.

**Setup script:**

```bash
#!/bin/bash
# Sonobolt: Python 3.11 with the pinned engine and test packages in /opt/djai, and the rubberband tool
export PATH="$PATH:/root/.local/bin"
if [ -d Sonobolt ]; then
  apt-get install -y --no-install-recommends rubberband-cli || (apt-get update -q && apt-get install -y --no-install-recommends rubberband-cli)
  (
    cd Sonobolt
    [ -x /opt/djai/bin/python ] || uv venv -q -p 3.11 /opt/djai
    export VIRTUAL_ENV=/opt/djai
    uv pip install -q -c constraints-lean.txt numpy scipy librosa soundfile soxr pyloudnorm matplotlib
    uv pip install -q -c constraints-lean.txt pytest pytest-xdist fastapi uvicorn python-multipart httpx ruff
    uv pip install -q -c constraints-lean.txt requests pyyaml torch torchaudio einops rotary-embedding-torch
    uv pip install -q -c constraints-lean.txt packaging beat-this faster-whisper
  )
fi
```
