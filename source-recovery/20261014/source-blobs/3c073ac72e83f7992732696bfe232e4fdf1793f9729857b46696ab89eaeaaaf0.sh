#!/usr/bin/env bash
set -euo pipefail
set -o noclobber
# Run once only after the metadata-only intake returned success.
cd -- /workspaces/djai-engine
exec /workspaces/djai-engine/.venv/bin/python -I -B /tmp/djai-jamalt-discovery-family-768024a08a574d5297ea3adfdc80a6ae/dispatch_once.py --operator-bytes 9165 --operator-sha256 633f1693eee7b21ee0aaafbb0b5bac7441b110cbb0ae6279ec928779d2363327 > /tmp/djai-jamalt-discovery-intake-48e3f11bbf20470393d3a247913709bf/natural-operator.stdout.txt 2> /tmp/djai-jamalt-discovery-intake-48e3f11bbf20470393d3a247913709bf/natural-operator.stderr.txt
