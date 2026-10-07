"""Actual full-source candidate worker with a declared fake numerical backend.

Original JSON/WAV/output bytes and hashes are real. No interpreter launch,
TensorFlow/SciPy import or actual model execution is performed by these tests.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest


def load(name,file):
    spec = importlib.util.spec_from_file_location(name,Path(__file__).with_name(file))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


subject = load('_isolated_entry_red','isolated_entry.py')
fixture = load('_isolated_entry_fixture','test_isolated_worker.py')


def setup(tmp_path):
    job,_ = fixture.setup(tmp_path)
    request = tmp_path/'bound-request.json'
    fixture.runtime_tests.write(request,job)
    return job,request,fixture.digest(request)


def test_bound_entry_runs_actual_full_source_worker_and_default_backend_route(tmp_path,monkeypatch):
    job,path,digest = setup(tmp_path)
    backend = fixture.Backend(job)
    calls = []
    def loader(selected):
        calls.append(deepcopy(selected)); return backend
    monkeypatch.setattr(subject._BACKEND,'load_backend',loader)
    result = subject.run_bound_request(path,digest)
    assert calls == [job['selection']]
    assert result['status'] == 'complete' and result['source_sha256'] == job['source_sha256']
    assert result['source_geometry']['frames'] == 32 and result['canonical_frames'] == 32
    assert fixture.digest(path) == digest
    assert fixture.read_float(Path(result['canonical_path'])) == [(.25,-.125)]*32
    assert json.loads(Path(result['result_path']).read_text()) == result
    assert backend.restored is True


@pytest.mark.parametrize('damage',['wrong-sha','malformed-json','nonfinite','oversized','nonobject'])
def test_entry_rejects_invalid_original_request_before_backend_execution(tmp_path,damage):
    job,path,digest = setup(tmp_path)
    if damage == 'wrong-sha': digest = 'a'*64
    elif damage == 'malformed-json': path.write_bytes(b'{invalid')
    elif damage == 'nonfinite': path.write_bytes(b'{"source":NaN}')
    elif damage == 'oversized': path.write_bytes(b' '*(16*1024**2+1))
    else: path.write_bytes(b'[]')
    if damage != 'wrong-sha': digest = fixture.digest(path)
    def forbidden(selected): pytest.fail('Invalid request reached model backend')
    with pytest.raises(ValueError): subject.run_bound_request(path,digest,backend_loader=forbidden)
    assert {p.name for p in Path(job['destination']).iterdir()} == {'unrelated.txt'}


def test_changed_saved_request_after_backend_cannot_retain_completed_outputs(tmp_path):
    job,path,digest = setup(tmp_path)
    original = Path(job['source']).read_bytes()
    backend = fixture.Backend(job)
    def loader(selected):
        changed = deepcopy(job); changed['untrusted_late_change'] = True
        fixture.runtime_tests.write(path,changed)
        return backend
    with pytest.raises(ValueError): subject.run_bound_request(path,digest,backend_loader=loader)
    assert backend.restored is True
    assert Path(job['source']).read_bytes() == original
    assert {p.name for p in Path(job['destination']).iterdir()} == {'unrelated.txt'}


def test_bound_entry_model_failure_retains_primary_exception_and_owned_cleanup(tmp_path):
    job,path,digest = setup(tmp_path)
    backend = fixture.Backend(job,damage='model-failure')
    with pytest.raises(RuntimeError,match='explicit fake model failure'):
        subject.run_bound_request(path,digest,backend_loader=lambda selected:backend)
    assert backend.restored is True
    assert {p.name for p in Path(job['destination']).iterdir()} == {'unrelated.txt'}
