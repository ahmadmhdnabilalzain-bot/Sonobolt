"""Connected PJS automatic stem/section evaluation RED seam.

Evaluation-only. Actual execution requires the parent's existing whole-job
resource guard; a cooperative callback is not hard process containment.
"""
from pathlib import Path

from djai import automatic_analysis as automatic

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/pjs100/pjs100_song.wav'
SOURCE_IDENTITY = {'bytes':1599172,'sha256':'55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa'}
MODEL_ROOT = ROOT/'.runtime/spleeter-4stems-verified'
RUNTIME_ROOT = ROOT/'.runtime/spleeter-runtime-v2'
LIMITS = {'deadline_seconds':600,'process_tree_rss_mib':3072,'available_floor_mib':256}


def publish_summary(path, value, owned):
    """Exclusive summary writer records ownership before any possible failure."""
    raise NotImplementedError('Diagnostic summary publication has not been implemented.')


def preflight_inputs(source_path, adapters):
    """Bind actual full original source and installed runtime/functional weights.

    Require retained publisher weights/license notices independently of code;
    no downloads, install functions, default model changes or graph imports.
    """
    raise NotImplementedError('Actual source/model/runtime/publisher preflight is not implemented.')


def run_evaluation(*, source_path, output_root, budget, adapters, preflight=preflight_inputs):
    """Run genuine automatic orchestration and mandatory extended closure.

    All seven existing optional branches keep their actual discovery/admission
    policy. Completed stems/sections are distinguished from honest partial maps.
    Exact source, runtime, model, publisher, code and extended output authorities
    stay frozen through summary callbacks. No independent chorus accuracy claim.
    """
    raise NotImplementedError('Connected PJS automatic evaluation is not implemented.')


def main():
    raise NotImplementedError('Fixed-source guarded entrypoint remains blocked pending connected RED.')


if __name__ == '__main__': main()
