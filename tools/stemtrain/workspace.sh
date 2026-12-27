# Sourced by pod_entry.sh. The prebuilt workspace image (workspace.Dockerfile) holds the Python set in /v and the model
# weights under $WS. It is used only when it was built from the constraints and install steps of the code being run;
# anything else installs as before, so an old image is slow, never wrong. Weights are hash-checked either way.
WS=${DJAI_WORKSPACE:-/opt/djai-workspace}
ws_stamp() { { cat "$ROOT/constraints-lean.txt"; declare -f install groove_deps; } | sha256sum | cut -c1-64; }
ws_cuda() { nvidia-smi 2> /dev/null | sed -n 's/.*CUDA Version: \([0-9]*\)\..*/\1/p' | head -1; }
ws_ready() {   # the image's torch is the CUDA 13 build (cu132): an older driver installs its own
  local cu
  [ -z "${REHEARSE:-}" ] && [ -f "$WS/stamp" ] && [ "$(cat "$WS/stamp")" = "$(ws_stamp)" ] || return 1
  cu=$(ws_cuda)
  [ "${cu:-0}" -ge 13 ]
}
