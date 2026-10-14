# Inactive build proposal. A successful build is NOT native/DSP admission.
# Each CI matrix occurrence must independently run prepare_ci.py, whose full
# binary/version/help predicates reject a differing native executable.
FROM debian:12-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates git python3 python3-venv ffmpeg libsndfile1 libtk8.6 \
    rubberband-cli=3.1.2+dfsg0-1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /workspaces/djai-engine
ENV PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src \
    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
    HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1
# Mount a disposable exact-SHA checkout at WORKDIR. The caller creates a new
# .venv with python3 -m venv, then installs only the project's base/dev packages.
# No weights, acquired corpora or generated WAVs enter this image or Git.
