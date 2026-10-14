#!/usr/bin/env bash
set -euo pipefail
set -o noclobber
# Run once only after the metadata-only intake returned success.
cd -- /workspaces/djai-engine
exec /workspaces/djai-engine/.venv/bin/python -I -B /tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd/dispatch_once.py --operator-bytes 9159 --operator-sha256 df84f25963ba898ee8ecc9823397fdb2783af76220885a569a8239616dd9b028 > /tmp/djai-jamalt-discovery-intake-10ea90b497f543729f8c0f0cc82cae09/natural-operator.stdout.txt 2> /tmp/djai-jamalt-discovery-intake-10ea90b497f543729f8c0f0cc82cae09/natural-operator.stderr.txt
