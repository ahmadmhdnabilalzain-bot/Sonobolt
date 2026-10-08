"""RED-only fixed full-PJS stem diagnostic. No runtime seal is assumed."""
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/pjs100/pjs100_song.wav'
SOURCE_PIN = {'bytes':1599172,'sha256':'55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa'}
SOURCE_NOTICE = SOURCE.parents[1]/'README.md'
SOURCE_NOTICE_PIN = {'bytes':2358,'sha256':'97ae7aa710f64565e90a3be5eaaab0cfb57912d655a37455743220cca01f0345'}
SOURCE_GEOMETRY = {'frames':531692,'sample_rate_hz':48000,'channels':1,
    'format_tag':1,'bits_per_sample':24,'expected_canonical_frames':488493}
MODEL_ROOT = ROOT/'.runtime/spleeter-4stems-verified'
RUNTIME_ROOT = ROOT/'.runtime/spleeter-runtime-v3'
V3_MANIFEST_PIN = None  # The authentic v3 seal is not yet earned.
OUTPUT_ROOT = ROOT/'benchmarks/spleeter-stem-only-evaluation-v3'
LIMITS = {'deadline_seconds':600,'process_tree_rss_mib':3072,'available_floor_mib':256}


def load_components():
    """Later bind fixed reviewed jobs/backend/contract paths before loading.

    The RED fixture substitutes only physical helper roots and returns the
    genuine private module instances of the verified connected29 fixture.
    """
    raise NotImplementedError('Fixed released helper loading awaits the earned driver repair.')


def publish_summary(path, value, owned):
    """Exclusive data writer; capture ownership before observers can fail."""
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    path=Path(path)
    with path.open('xb') as stream:
        details=os.fstat(stream.fileno())
        owned.append((path,(details.st_dev,details.st_ino)))
        stream.write(raw);stream.flush();os.fsync(stream.fileno())


def run_diagnostic(*, started, clock=time.monotonic, guard, stdout):
    """One original600s allowance including discovery, audits, child and output.

    Must use genuine original discovery and one parent context, then direct
    candidate jobs with _verifier. The independent child retains its own
    baseline. No reference, section, lyric or automatic branch is selected.
    """
    raise NotImplementedError('Connected fixed stem diagnostic requires actual RED first.')


def main():
    if V3_MANIFEST_PIN is None:
        raise ValueError('Authentic v3 runtime seal is not available; no diagnostic may launch.')
    raise NotImplementedError('Actual fixed guard/bootstrap entry awaits its own earned binding.')


if __name__ == '__main__':
    main()
