# Sonobolt web app (code name DJAI): FastAPI + the lean engine (djai.lean), CPU only.
#
#   docker build -f deploy/Dockerfile -t djai-web .
#   docker run -d --name djai --restart unless-stopped -p 127.0.0.1:8000:8000 -v djai-data:/data \
#       --env-file /etc/djai.env djai-web
# The image sets DJAI_PRODUCTION=1, which refuses to start until the env file holds the owner's facts, SMTP, an
# https DJAI_PUBLIC_URL, DJAI_TRUST_PROXY=1 and a DJAI_ADMIN_TOKEN of 32+ characters (deploy/README.md). Caddy
# in front of it: deploy/Caddyfile. Smoke test without those: -e DJAI_PRODUCTION=0 and curl :8000/health.
#
# On a GPU server: --build-arg TORCH_INDEX=https://download.pytorch.org/whl/cu124, run with --gpus all.
# Only the stem separator (BS-Roformer, stems_local.py) uses the GPU; beat tracking and Whisper stay on the CPU.
#
# Model weights (Beat This! final0, faster-whisper large-v3-turbo,
# ~2.5 GB together) are NOT baked in: each downloads on its first use into the
# /data volume (TORCH_HOME, HF_HOME) and is reused afterwards. The local stem weights
# (1.9 GB, DJAI_STEM_WEIGHTS): `docker exec djai python -m djai.lean.stems_local --fetch` at setup.
# Country table for the order check (B5): DB-IP "IP to Country Lite" (CC BY 4.0, third_party/dbip/NOTICE.md) is downloaded
# in the first stage, as of the build month (the previous month if this one is not published yet), checked, and
# placed at /opt/geoip/dbip-country-lite.csv (DJAI_GEOIP_DB). A monthly re-publish refreshes it (deploy/README.md):
#   docker build --build-arg GEOIP_MONTH=$(date +%Y-%m) ...   (a new month value defeats the layer cache)
# The build fails if the download is missing or implausible; no table is kept in Git.
#
# Pinned to a patch release, a distro and the multi-arch index digest (2026-11-09). To update: take the digest of the
# new tag from Docker Hub, build, run the Docker image workflow.
FROM python:3.11.18-slim-trixie@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34 AS geoip
ARG GEOIP_MONTH=
COPY tools/ops/geoip_dbip.py /tmp/geoip_dbip.py
RUN mkdir -p /opt/geoip \
 && echo "GeoIP month: ${GEOIP_MONTH:-unset}" \
 && python /tmp/geoip_dbip.py fetch /opt/geoip/dbip-country-lite.csv

FROM python:3.11.18-slim-trixie@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app/src \
    DJAI_DATA=/data/djai \
    TORCH_HOME=/data/models/torch \
    HF_HOME=/data/models/huggingface \
    DJAI_STEM_WEIGHTS=/data/models/stems \
    XDG_CACHE_HOME=/data/models/cache \
    OMP_NUM_THREADS=4 \
    DJAI_PRODUCTION=1 \
    DJAI_GEOIP_DB=/opt/geoip/dbip-country-lite.csv

# Every pip install below, dependencies of dependencies included, uses CI's exact versions
COPY constraints-lean.txt /tmp/constraints-lean.txt
ENV PIP_CONSTRAINT=/tmp/constraints-lean.txt

# Debian's FFmpeg is built with librubberband (needed for >2 % tempo changes);
# the grep fails the build if a future base image drops it. rubberband-cli: the key-frame time map of lean/one_tempo.py.
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg rubberband-cli libsndfile1 ca-certificates tini age \
 && rm -rf /var/lib/apt/lists/* \
 && ffmpeg -hide_banner -filters | grep -q rubberband

# CPU-only PyTorch by default (avoids pulling the multi-GB CUDA wheels)
RUN pip install --index-url "$TORCH_INDEX" "torch==2.15.0" "torchaudio==2.11.1"

# Engine + web dependencies: the versions of the real end-to-end job (tools/qa/e2e_job.py, Python 3.11).
# No demucs: the default separator is BS-Roformer (stems_local.py), so this image cannot run
# DJAI_STEMS_BACKEND=htdemucs. Add "demucs==4.1.0" here if that backend is ever wanted.
RUN pip install \
      "beat-this==1.1.0" "faster-whisper==1.2.1" "ctranslate2==4.8.5" \
      "librosa==0.11.0" "numba==0.68.1" "soundfile==0.14.0" "soxr==1.1.0" "python-stretch==0.3.1" "scipy==1.17.1" "numpy==2.4.6" \
      "matplotlib==3.11.2" "pyloudnorm==0.2.0" "einops==0.8.2" "rotary-embedding-torch==0.9.1" "pyyaml==6.0.3" \
      "transformers==5.27.1" \
      "requests==2.34.2" "fastapi==0.162.0" "uvicorn==0.54.0" "python-multipart==0.0.33"

WORKDIR /app
COPY src /app/src
COPY docs/legal /app/docs/legal
COPY --from=geoip /opt/geoip /opt/geoip
# The nightly backup job (python -m tools.ops.backup_job, infra/README.md part D): records-only tar + `age` + Blob REST.
COPY tools/ops /app/tools/ops

RUN useradd --create-home --uid 1000 djai \
 && mkdir -p /data/djai/tmp && chown -R djai:djai /data
USER djai
# D6 (docs/legal/DELETION-PROOF.md 2.3): every temporary file goes to the data volume, which the backups leave out and
# the deletion sweep and the daily self-audit cover. Set after the build steps above, which need the system /tmp. The
# app also sets it at start (jobs.py ``_own_tempdir``) and refuses to start in production if it is outside DJAI_DATA.
# D7: run with ``--ulimit core=0`` (deploy/README.md); the app also switches core dumps off and checks it.
ENV TMPDIR=/data/djai/tmp
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"

# exactly ONE uvicorn worker: the job queue lives in-process and runs one mix at a time (a second one
# would stop at worker.lock). No access log: it would hold client addresses. DJAI_TRUST_PROXY reads the
# proxy's header itself, so uvicorn must not believe that header from anyone.
ENTRYPOINT ["tini", "--"]
CMD ["uvicorn", "djai.lean.web.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log", "--no-proxy-headers", "--no-server-header"]
