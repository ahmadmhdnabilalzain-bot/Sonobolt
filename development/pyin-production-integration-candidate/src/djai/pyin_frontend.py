"""Private, inactive exact-pYIN connection and original installed-source proofs.

This module imports only the standard library until a frontend is selected.
Numerical-domain fallback stays inside the unchanged original worker allowance.
"""
from copy import deepcopy
import hashlib
import importlib
import importlib.metadata
import os
from pathlib import Path
import platform
import stat
import sys
import sysconfig
import types


RUNTIME_PINS = {"librosa": "0.11.0", "numpy": "2.2.6", "scipy": "1.15.3",
                "numba": "0.68.0", "llvmlite": "0.50.0"}
MODULES = ("librosa.sequence", "librosa.core.pitch")
MAX_SOURCE_BYTES = 1024 * 1024


def _physical(value):
    return [value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns]


def _parents(path):
    rows = []
    for parent in reversed(path.parents):
        s = parent.lstat()
        if not stat.S_ISDIR(s.st_mode) or parent.is_symlink():
            raise ValueError("Installed source ancestor is not a direct directory")
        rows.append([str(parent), s.st_dev, s.st_ino, s.st_mode])
    return rows


def _installed_paths():
    try:
        importlib.metadata.distribution("librosa")
    except importlib.metadata.PackageNotFoundError:
        return []
    root = Path(sysconfig.get_path("purelib"))
    if not root.is_absolute() or root.resolve(strict=True) != root:
        raise ValueError("Installed purelib location is not a direct absolute path")
    return [root / (name.replace(".", "/") + ".py") for name in MODULES]


def _read_source(path, original=None):
    parents = _parents(path)
    before = _physical(path.lstat())
    if (path.is_symlink() or path.resolve(strict=True) != path
            or not stat.S_ISREG(before[2]) or before[3] != 1
            or not 0 < before[4] <= MAX_SOURCE_BYTES):
        raise ValueError("Installed source is not a bounded single-link regular file")
    if original is not None and (before != original["physical"]
                                 or parents != original["parents"]):
        raise ValueError("Original installed source owner or ancestry changed")
    with path.open("rb") as stream:
        # Windows may report a different ctime on a file descriptor. Only this
        # descriptor comparison omits it; full path stamps remain authoritative.
        if _physical(os.fstat(stream.fileno()))[:-1] != before[:-1]:
            raise ValueError("Installed source descriptor differs from original path")
        raw = stream.read(MAX_SOURCE_BYTES + 1)
        if _physical(os.fstat(stream.fileno()))[:-1] != before[:-1]:
            raise ValueError("Installed source descriptor changed during read")
    if (len(raw) != before[4] or _physical(path.lstat()) != before
            or _parents(path) != parents):
        raise ValueError("Installed source changed during bound read")
    row = {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
           "physical": before, "parents": parents}
    if original is not None and row != original:
        raise ValueError("Original installed source bytes changed")
    return row


def capture_implementation_sources():
    """Capture exactly two current originals, or absent optional installation."""
    rows = [_read_source(path) for path in _installed_paths()]
    verify_implementation_sources(rows)
    return rows


def verify_implementation_sources(rows):
    """Prove original JSON-wire records; never replace them with new stamps."""
    paths = _installed_paths()
    if type(rows) is not list or len(rows) != len(paths):
        raise ValueError("Pitch implementation membership changed")
    for row, path in zip(rows, paths):
        if (type(row) is not dict or set(row) != {"path", "bytes", "sha256", "physical", "parents"}
                or row["path"] != str(path) or type(row["bytes"]) is not int
                or type(row["sha256"]) is not str or len(row["sha256"]) != 64
                or any(c not in "0123456789abcdef" for c in row["sha256"])
                or type(row["physical"]) is not list or len(row["physical"]) != 7
                or any(type(v) is not int for v in row["physical"])
                or type(row["parents"]) is not list):
            raise ValueError("Malformed original pitch implementation reference")
        for parent in row["parents"]:
            if (type(parent) is not list or len(parent) != 4 or type(parent[0]) is not str
                    or any(type(v) is not int for v in parent[1:])):
                raise ValueError("Malformed original pitch implementation ancestry")
        _read_source(path, row)


def runtime_admission():
    """Select eligibility before adapter construction; this is not activation."""
    versions = {}
    for name in RUNTIME_PINS:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    host = platform.system()
    machine = platform.machine().lower()
    implementation = platform.python_implementation()
    reasons = []
    if host not in {"Linux", "Windows"} or machine not in {"x86_64", "amd64"}:
        reasons.append("host_outside_private_optimization_release")
    if implementation != "CPython" or sys.version_info[:2] not in {(3, 11), (3, 12)}:
        reasons.append("python_outside_private_optimization_release")
    if versions != RUNTIME_PINS:
        reasons.append("dependency_versions_outside_private_optimization_release")
    return {"eligible": not reasons, "reasons": reasons, "versions": versions,
            "system": host, "machine": machine, "python": list(sys.version_info[:2]),
            "python_implementation": implementation,
            "production_activation": False, "windows_qualification": "requires_actual_ci"}


def _clone(function, globals_copy):
    copied = types.FunctionType(function.__code__, globals_copy, function.__name__,
                                function.__defaults__, function.__closure__)
    copied.__kwdefaults__ = dict(function.__kwdefaults__ or {})
    return copied


class OriginalFrontend:
    def __init__(self, admission):
        self.admission = deepcopy(admission)
        self._sources = capture_implementation_sources()
        if len(self._sources) != 2:
            raise ValueError("The original pYIN frontend is unavailable")
        self.sequence = importlib.import_module(MODULES[0])
        self.pitch = importlib.import_module(MODULES[1])
        for module, row in zip((self.sequence, self.pitch), self._sources):
            if Path(module.__file__).resolve(strict=True) != Path(row["path"]):
                raise ValueError("Imported pYIN source differs from original installation")
        self.original_frontend = self.pitch.pyin
        self.original_viterbi = self.sequence.viterbi
        self.original_recurrence = self.sequence._viterbi
        self.frontend_calls = self.silent_core_count = 0
        self.fastpath_calls = self.fallback_calls = 0
        self.backend = "original_librosa_pyin"
        self.call = self.original_frontend
        self.prove()

    def prove(self):
        if self.admission != runtime_admission():
            raise ValueError("Original runtime admission changed during pitch work")
        if (self.pitch.pyin is not self.original_frontend
                or self.sequence.viterbi is not self.original_viterbi
                or self.sequence._viterbi is not self.original_recurrence
                or self.original_frontend.__globals__["sequence"] is not self.sequence
                or self.original_viterbi.__globals__["_viterbi"] is not self.original_recurrence):
            raise ValueError("Original installed frontend/recurrence globals changed")
        verify_implementation_sources(self._sources)

    def __call__(self, *args, **kwargs):
        self.frontend_calls += 1
        return self.call(*args, **kwargs)

    def record_silence(self):
        self.silent_core_count += 1

    def configuration(self):
        return {"backend": self.backend, "release": "pyin-exact-private-integration-v1",
                "runtime": deepcopy(self.admission),
                "source_identities": [{"module": name, "bytes": row["bytes"], "sha256": row["sha256"]}
                                      for name, row in zip(MODULES, self._sources)]}

    def final(self, expected_core_count):
        self.prove()
        if (type(expected_core_count) is not int or expected_core_count < 1
                or self.frontend_calls + self.silent_core_count != expected_core_count):
            raise ValueError("Full original core/silence accounting differs")
        if self.backend == "exact_floor_viterbi" and self.fastpath_calls + self.fallback_calls != self.frontend_calls:
            raise ValueError("Original frontend recurrence accounting differs")
        return {"schema": "pitch-recurrence-execution-v1", "backend": self.backend,
                "runtime": deepcopy(self.admission), "fastpath_calls": self.fastpath_calls,
                "fallback_calls": self.fallback_calls, "frontend_calls": self.frontend_calls,
                "original_backend_calls": self.frontend_calls if self.backend == "original_librosa_pyin" else 0,
                "silent_core_count": self.silent_core_count,
                "implementation_sources": deepcopy(self._sources), "installed_globals_unchanged": True,
                "natural_pitch_accuracy_verified": False, "production_activation": False}


class PrivateFrontend(OriginalFrontend):
    def __init__(self, admission):
        if admission.get("eligible") is not True or admission != runtime_admission():
            raise ValueError("Private exact frontend requires the current admitted runtime")
        from . import pyin_exact as core
        if core.RUNTIME_PINS != RUNTIME_PINS:
            raise ValueError("Private runtime declarations disagree")
        # Exact known source pins are checked before constructing the adapter.
        core.pinned_module(MODULES[0])
        core.pinned_module(MODULES[1])
        super().__init__(admission)
        for name, row in zip(MODULES, self._sources):
            if (row["bytes"], row["sha256"]) != core.SOURCE_PINS[name]:
                raise ValueError("Installed source changed before original adapter capture")
        self.core = core
        private_viterbi = _clone(self.original_viterbi,
            dict(self.original_viterbi.__globals__, _viterbi=self.recurrence))
        proxy = types.SimpleNamespace(viterbi=private_viterbi,
            transition_local=self.sequence.transition_local, transition_loop=self.sequence.transition_loop)
        self.call = _clone(self.original_frontend, dict(self.original_frontend.__globals__, sequence=proxy))
        self.backend = "exact_floor_viterbi"

    def recurrence(self, *args):
        if self.core.admitted(*args):
            self.fastpath_calls += 1
        else:
            self.fallback_calls += 1
        return self.core.viterbi_exact(*args)


def select_frontend():
    admission = runtime_admission()
    # Unadmitted hosts deliberately choose the original before construction.
    # A source mismatch or execution error in an admitted release propagates.
    return PrivateFrontend(admission) if admission["eligible"] else OriginalFrontend(admission)
