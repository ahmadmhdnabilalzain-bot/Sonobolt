"""Separate reached final-clock corners; original eleven tests stay literal.

The second case has an explicit deterministic native-clock observation facade;
it measures binding of the original observer, not wall-time/model speed. Real
request/baseline/native source/engine/render-free publication all use the exact
original fixture. Only the final direct caller-clock hook changes behavior.
"""
import hashlib
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
ORIGINAL_FIXTURE = (15185, '0c225fd91568ef73b0d8d09a884445d452dae69b49c0a72e87e316bc2c1939b8')
ORIGINAL_PRODUCER = (16746, 'e5bf4f674bdd103c761fe7b0d278a0e1b0e0d8b6e998a3a111cf01adf5735d1d')


def admitted(path, expected):
    raw = path.read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == expected


admitted(PARENT/'test_intro_rhythm_producer.py', ORIGINAL_FIXTURE)
admitted(PARENT/'intro_rhythm_producer.py', ORIGINAL_PRODUCER)
spec = importlib.util.spec_from_file_location('_original_intro_producer_clock_fixture', PARENT/'test_intro_rhythm_producer.py')
fixture = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = fixture
spec.loader.exec_module(fixture)
source_epoch, producer, case = fixture.source_epoch, fixture.producer, fixture.case


def terminal_reached(value):
    frame = sys._getframe(2)
    if frame.f_code.co_name != 'produce_intro_observations' or 'artifact_identity' not in frame.f_locals:
        return None
    assert [row[0] for row in value.calls] == ['constructor', 'inference']
    artifact = frame.f_locals['artifact_identity'][0]
    assert fixture.reference(Path(artifact['path'])) == artifact
    report = frame.f_locals['report_identity'][0]
    assert fixture.reference(Path(report['path'])) == report
    return frame


def test_nonfinite_final_caller_clock_cannot_publish_success(case):
    reached = []
    def clock():
        if terminal_reached(case) is not None:
            reached.append(True)
            return float('nan')
        return case.now[0]
    case.context.clock = clock
    with pytest.raises(ValueError, match='clock|finite|deadline|allowance'):
        case.run()
    assert reached == [True]


def test_final_caller_clock_cannot_replace_original_native_cost_observer(case, monkeypatch):
    from djai.jobs import WorkerResourceError
    reached = []
    # A deterministic native-clock boundary represents two elapsed seconds
    # across the final observer/proof, while only .25 seconds remains. It does
    # not patch global time used by genuine engine/resources/ExecutionContext.
    def original_native_clock():
        return 2. if reached else 0.
    native = SimpleNamespace(monotonic=original_native_clock)
    monkeypatch.setattr(case.producer, 'time', native)
    def clock():
        if terminal_reached(case) is not None:
            assert native.monotonic is original_native_clock
            reached.append(True)
            native.monotonic = lambda: 0.
            return case.context.deadline-case.context.analysis_budget().reserve_render-.25
        return case.now[0]
    case.context.clock = clock
    with pytest.raises(WorkerResourceError, match='allowance|deadline'):
        case.run()
    assert reached == [True]
    assert original_native_clock() == 2. and native.monotonic() == 0.
