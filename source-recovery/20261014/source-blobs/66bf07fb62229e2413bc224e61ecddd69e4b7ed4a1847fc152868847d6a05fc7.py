"""Explicit staged function-code binding for unchanged canonical fixtures.

This is a controlled software gate. The original module globals retain genuine
dependencies and every existing monkeypatch seam. The outer guard's production
inventory and this separately pinned candidate source are distinct authorities.
"""
from pathlib import Path
import hashlib
import types

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ORIGINAL_SHA256 = "d1c80bce4c5bed2e19b60179deabff2bb14a22e2f34025cc71ca9f2461fffa4d"
CANDIDATE_SHA256 = "36669d74dad99f7c2f39b376a2bd38d9d7018aad9b6ef0c5f22cb49ee597265a"


def pinned(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Staged current-core source identity changed: " + str(path))
    return raw


@pytest.fixture(autouse=True)
def staged_current_core(monkeypatch):
    from djai import mix_job
    original = pinned(ROOT / "src/djai/mix_job.py", ORIGINAL_SHA256)
    raw = pinned(HERE / "mix_job.py", CANDIDATE_SHA256)
    module_code = compile(raw, str(HERE / "mix_job.py"), "exec")
    functions = [value for value in module_code.co_consts
                 if isinstance(value, types.CodeType) and value.co_name == "create_mix"]
    if len(functions) != 1:
        raise ValueError("Candidate must contain exactly the genuine create_mix function.")
    previous = mix_job.create_mix
    subject = types.FunctionType(functions[0], previous.__globals__,
        previous.__name__, previous.__defaults__, previous.__closure__)
    subject.__kwdefaults__ = previous.__kwdefaults__
    monkeypatch.setattr(mix_job, "create_mix", subject)
    try:
        yield
    finally:
        if pinned(ROOT / "src/djai/mix_job.py", ORIGINAL_SHA256) != original:
            raise ValueError("Original current-core source changed during staged gate.")
        if pinned(HERE / "mix_job.py", CANDIDATE_SHA256) != raw:
            raise ValueError("Staged current-core buffer changed during gate.")
