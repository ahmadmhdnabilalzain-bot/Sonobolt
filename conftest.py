"""Root pytest hooks, shared by tests/ and the tool test files run beside them."""
import os
import re
import tempfile
import zlib

import pytest

# librosa's numba functions cache compiled code next to the source. On a cold runner three xdist workers segfaulted inside a
# numba gufunc (PR #321 first CI run, 3 Dec 2026); a shared cache written by several workers is the suspected cause, not proven. One directory per worker.
_worker = os.environ.get("PYTEST_XDIST_WORKER")
if _worker and "NUMBA_CACHE_DIR" not in os.environ:
    os.environ["NUMBA_CACHE_DIR"] = os.path.join(tempfile.gettempdir(), f"djai-numba-{_worker}")

# Heavy or optional packages. A module that needs one of them is skipped, not reported as a collection error, so a bare
# `pip install -e . pytest` checkout still runs everything it can. CI sets DJAI_REQUIRE_DEPS=1: there a missing package
# is a failure, never a silent skip.
_OPTIONAL = {"scipy", "librosa", "soundfile", "soxr", "pyloudnorm", "matplotlib", "torch", "einops", "transformers",
             "rotary_embedding_torch", "playwright", "fastapi", "uvicorn", "httpx", "onnxruntime", "yaml"}
_MISSING = re.compile(r"ModuleNotFoundError: No module named '([\w.]+)'")


@pytest.hookimpl(hookwrapper=True)
def pytest_make_collect_report(collector):
    outcome = yield
    report = outcome.get_result()
    if not report.failed or os.environ.get("DJAI_REQUIRE_DEPS") or not isinstance(collector, pytest.Module):
        return
    m = _MISSING.search(str(report.longrepr))
    if m and m.group(1).split(".")[0] in _OPTIONAL:
        report.outcome = "skipped"
        report.longrepr = (str(collector.path), 0, f"Skipped: needs optional package {m.group(1)!r} (not installed)")


def in_part(nodeid: str, part: str) -> bool:
    """Whether ``part``, "2/3" for the second of three, runs this test. Every test is in exactly one part."""
    k, n = (int(v) for v in part.split("/"))
    if not 1 <= k <= n:
        raise pytest.UsageError(f"DJAI_TEST_PART={part!r}: it must be 1/n to n/n")
    return zlib.crc32(nodeid.encode()) % n == k - 1


def pytest_collection_modifyitems(config, items):
    """CI deals the tests over jobs that run side by side (``DJAI_TEST_PART``); without it all of them run here."""
    part = os.environ.get("DJAI_TEST_PART")
    if not part:
        return
    kept = [item for item in items if in_part(item.nodeid, part)]
    config.hook.pytest_deselected(items=[item for item in items if not in_part(item.nodeid, part)])
    items[:] = kept
