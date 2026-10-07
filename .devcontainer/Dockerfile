# Base image and distro packages move with publisher updates. Runtime receipts
# capture actual versions; this is a repeatable setup recipe, not a binary lock.
FROM mcr.microsoft.com/devcontainers/python:1-3.11-bookworm

# The inherited Node feature can leave Yarn's optional APT source behind.
# DJAI does not use Yarn; keep normal signature verification on Debian sources.
RUN rm -f /etc/apt/sources.list.d/yarn.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libsndfile1 libtk8.6 nodejs npm openssh-server \
    && rm -rf /var/lib/apt/lists/* \
    && test -x /usr/sbin/sshd \
    && python -c "import tkinter" \
    && ffmpeg -hide_banner -filters 2>/dev/null | grep -q rubberband
