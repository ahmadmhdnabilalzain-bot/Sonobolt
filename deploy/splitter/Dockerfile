# Sonobolt splitter service (djai.lean.splitter_service): Mega53 on an NVIDIA card. One process, one job at a time.
#
#   docker build -f deploy/splitter/Dockerfile -t sonobolt-splitter .          (from the repository root)
#   docker run --rm --gpus all -e SPLITTER_KEY=<24+ random characters> -p 127.0.0.1:8000:8000 sonobolt-splitter
#
# Returns instrumental.wav and beat_bass.wav per song (docs/stems/SPLITTER-SERVICE.md); it reads 51 of the 53 heads.
# The card's driver must support CUDA 12.6 or newer; a 24 GB card is what the paid test uses. Put TLS in front of it
# (deploy/Caddyfile is the pattern). The weights (1.4 GB, pinned URL and SHA-256 in stems_local) are fetched while
# building, so the image holds them; do not publish the image. Weights' licence: third_party/bs-roformer/NOTICE.md.
FROM python:3.11.18-slim-trixie@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libsndfile1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
# torch from the CUDA 12.6 index, at the version the GPU jobs use (tools/stemtrain/pod_entry.sh); the rest pinned by
# constraints-lean.txt
ARG TORCH_INDEX=https://download.pytorch.org/whl/cu126
RUN pip install torch==2.14.1 --index-url "$TORCH_INDEX"
COPY constraints-lean.txt .
RUN grep -vE '^(torch|torchaudio)==' constraints-lean.txt > /tmp/c.txt && pip install -c /tmp/c.txt \
    numpy scipy soundfile soxr librosa pyyaml einops rotary-embedding-torch packaging fastapi uvicorn
COPY src /app/src
COPY third_party/bs-roformer /app/third_party/bs-roformer
# librosa's compiled functions need a cache folder that the service's own user may write; without one its import fails.
ENV PYTHONPATH=/app/src DJAI_STEM_WEIGHTS=/opt/weights SPLITTER_WORK=/tmp/splitter PORT=8000 \
    NUMBA_CACHE_DIR=/tmp/numba-splitter
# FETCH_WEIGHTS=0 builds without the weights (CI does); such an image downloads them, hash-checked, at first start.
ARG FETCH_WEIGHTS=1
RUN mkdir -p /opt/weights && if [ "$FETCH_WEIGHTS" = 1 ]; then python -c "from djai.lean import stems_local as L; s = L.MODELS['mega']; \
[L.fetch(*s[k], L._weights_dir(L.SETTINGS) / L.file_name('mega', s[k][0])) for k in ('ckpt', 'yaml')]"; fi \
 && useradd --system --uid 10001 splitter && chown -R splitter /opt/weights
USER splitter
EXPOSE 8000
HEALTHCHECK --interval=30s --start-period=120s CMD python -c "import os, urllib.request as u; \
u.urlopen(u.Request('http://127.0.0.1:%s/health' % os.environ['PORT'], headers={'Authorization': 'Bearer ' + os.environ['SPLITTER_KEY']}))"
CMD ["python", "-m", "djai.lean.splitter_service"]
