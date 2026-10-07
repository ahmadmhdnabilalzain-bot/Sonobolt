"""Separate RED for mutable backend authority and failed-writer ownership.

Original26 tests and released worker remain unchanged. Backend methods alone
are simulated; actual small original/derived WAV and manifest files are used.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location('_isolated_worker_authority_fixture',
    Path(__file__).with_name('test_isolated_worker.py'))
fixture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fixture)
subject = fixture.worker


def assert_retracted(job, original):
    assert Path(job['source']).read_bytes() == original
    assert {p.name for p in Path(job['destination']).iterdir()} == {'unrelated.txt'}


def test_writer_created_partial_audio_failure_keeps_primary_and_retracts_own_file(tmp_path):
    job,_ = fixture.setup(tmp_path)
    original = Path(job['source']).read_bytes()
    failure = RuntimeError('explicit backend writer failure after owned creation')
    class Writer(fixture.Backend):
        def write_float(self,path,samples,rate):
            # Same path-writing boundary as the original fake FLOAT writer.
            # Compatible with a future caller-owned reservation of this path.
            with Path(path).open('wb') as output: output.write(b'RIFFpartial')
            raise failure
    backend = Writer(job)
    with pytest.raises(RuntimeError) as caught:
        subject.work(job,backend_loader=lambda selected: backend)
    assert caught.value is failure
    assert backend.restored is True
    assert_retracted(job,original)


@pytest.mark.parametrize('target',['canonical.wav','vocals.wav'])
def test_writer_cannot_rebase_mutable_sample_oracle_and_publish_changed_gain(tmp_path,target):
    job,_ = fixture.setup(tmp_path)
    original = Path(job['source']).read_bytes()
    class Writer(fixture.Backend):
        def write_float(self,path,samples,rate):
            if Path(path).name == target:
                samples[:] = [(frame[0]/2,frame[1]/2) for frame in samples]
            super().write_float(path,samples,rate)
    backend = Writer(job)
    with pytest.raises(ValueError):
        subject.work(job,backend_loader=lambda selected: backend)
    assert backend.restored is True
    assert_retracted(job,original)


def test_separator_cannot_mutate_full_source_reconstruction_reference(tmp_path):
    job,_ = fixture.setup(tmp_path)
    original = Path(job['source']).read_bytes()
    class Model(fixture.Backend):
        def Separator(self,*args,**kwargs):
            actual = super().Separator(*args,**kwargs)
            class Mutating:
                def separate(self,samples,**keywords):
                    samples[:] = [(frame[0]/2,frame[1]/2) for frame in samples]
                    return actual.separate(samples,**keywords)
            return Mutating()
    backend = Model(job)
    with pytest.raises(ValueError):
        subject.work(job,backend_loader=lambda selected: backend)
    assert backend.restored is True
    assert_retracted(job,original)


@pytest.mark.parametrize('tree',['model','runtime'])
def test_provider_cannot_rebase_frozen_installation_authority_after_model_callback(tmp_path,tree):
    job,_ = fixture.setup(tmp_path)
    original = Path(job['source']).read_bytes()
    request = deepcopy(job)
    class Model(fixture.Backend):
        def Separator(self,*args,**kwargs):
            actual = super().Separator(*args,**kwargs)
            backend = self
            class Mutating:
                def separate(self,samples,**keywords):
                    answer = actual.separate(samples,**keywords)
                    authority = backend.provider.selection
                    if tree == 'model':
                        root = Path(authority['model_root']); name = 'model.index'
                        receipt_path = root/'install-manifest.json'
                    else:
                        root = Path(authority['runtime_root']); name = 'package-code.py'
                        receipt_path = root/'runtime-manifest.json'
                    path = root/name
                    path.write_bytes(b'changed dependency with matching rebased receipt')
                    receipt = json.loads(receipt_path.read_text())
                    receipt['files'][name] = fixture.runtime_tests.identity(path)
                    fixture.runtime_tests.write(receipt_path,receipt)
                    rebased = fixture.runtime.installed_selection(authority['model_root'],
                                                                 authority['runtime_root'])
                    authority.clear(); authority.update(rebased)
                    # The original caller request remains unmodified: checking it
                    # alone cannot detect trusting the provider's rebased copy.
                    assert backend.job == request
                    return answer
            return Mutating()
    backend = Model(job)
    with pytest.raises(ValueError):
        subject.work(job,backend_loader=lambda selected: backend)
    assert backend.restored is True
    assert job == request
    assert_retracted(job,original)
