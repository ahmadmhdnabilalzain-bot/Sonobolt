# Base image and distro packages move with publisher updates. Runtime receipts
# capture actual versions; this is a repeatable setup recipe, not a binary lock.
FROM mcr.microsoft.com/devcontainers/python:1-3.11-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libsndfile1 libtk8.6 nodejs npm \
    && rm -rf /var/lib/apt/lists/* \
    && python -c "import tkinter" \
    && ffmpeg -hide_banner -filters 2>/dev/null | grep -q rubberband
