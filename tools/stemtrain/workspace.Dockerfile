# The RunPod workspace image (DJAI-559): what a stems or groove job installs and downloads on every pod, done once.
# PRIVATE ONLY: it holds model weights whose licences do not clearly allow us to pass them on (docs/RUNPOD-WORKSPACE.md).
# Build from a git archive on stdin, so the repository's .dockerignore (the app's) does not apply:
#   git archive HEAD constraints-lean.txt src/djai tools/stemtrain | docker build -f tools/stemtrain/workspace.Dockerfile -
FROM runpod/pytorch:3.1.1-cu1281-torch2130-ubuntu2404
COPY constraints-lean.txt /opt/djai-build/
COPY src/djai /opt/djai-build/src/djai
COPY tools/stemtrain /opt/djai-build/tools/stemtrain
RUN cd /opt/djai-build && WORKSPACE_CUDA=13 OUT_DIR=/tmp/ws-out STEMTRAIN_WORK=/tmp/ws-work \
      bash tools/stemtrain/pod_entry.sh workspace \
    && rm -rf /opt/djai-build /tmp/ws-out /tmp/ws-work
