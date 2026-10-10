"""Finite private worker controls, with genuine pYIN/decoder and explicit scope.

No acquired song, lyric label, activation, natural-accuracy or speed assertion.
"""
from copy import deepcopy
import hashlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest
import soundfile as sf


def _same(actual, expected):
    assert actual.shape == expected.shape and actual.dtype == expected.dtype
    assert actual.tobytes() == expected.tobytes()


def _signal():
    # Three one-second core starts; only the first context contains a tone.
    y = np.zeros(64001, dtype=np.float32)
    t = np.arange(12800, dtype=np.float64) / 32000
    y[:12800] = .125*np.sin(2*np.pi*440*t)
    return y


def _write_case(tmp_path):
    source = tmp_path/'source.wav'
    sf.write(source, _signal(), 32000, subtype='FLOAT')
    return source


def test_p1_original_source_records_reject_replacement_and_mutated_alias(subjects, tmp_path, monkeypatch):
    frontend = subjects.frontend
    paths = [tmp_path/'sequence.py', tmp_path/'pitch.py']
    for index, path in enumerate(paths):
        path.write_bytes(('original source '+str(index)).encode())
    monkeypatch.setattr(frontend, '_installed_paths', lambda: paths)
    rows = frontend.capture_implementation_sources()
    sealed = json.dumps(rows, sort_keys=True)
    frontend.verify_implementation_sources(rows)
    forged = deepcopy(rows); forged[0]['path'] = str(tmp_path/'another.py')
    with pytest.raises(ValueError): frontend.verify_implementation_sources(forged)
    replacement = tmp_path/'replacement.py'; replacement.write_bytes(paths[0].read_bytes())
    replacement.replace(paths[0])
    with pytest.raises(ValueError, match='owner|ancestry'): frontend.verify_implementation_sources(rows)
    assert json.dumps(rows, sort_keys=True) == sealed


def test_p2_unadmitted_host_and_version_select_original_before_private(subjects, monkeypatch):
    frontend = subjects.frontend
    original_private = frontend.PrivateFrontend
    def forbidden(*args):
        raise AssertionError('Unadmitted release constructed private adapter')
    monkeypatch.setattr(frontend, 'PrivateFrontend', forbidden)
    actual_system = frontend.platform.system
    actual_version = frontend.importlib.metadata.version
    for fault in ('host', 'version'):
        with monkeypatch.context() as patch:
            if fault == 'host': patch.setattr(frontend.platform, 'system', lambda: 'UnadmittedTestHost')
            else: patch.setattr(frontend.importlib.metadata, 'version', lambda name: '0.0-test' if name == 'numba' else actual_version(name))
            engine = frontend.select_frontend()
            y = _signal()[:16000]
            args = dict(fmin=65, fmax=1800, sr=32000, frame_length=2048,
                        hop_length=320, center=True, fill_na=np.nan)
            expected = engine.original_frontend(y, **args)
            actual = engine(y, **args)
            for got, want in zip(actual, expected): _same(got, want)
            result = engine.final(1)
            assert result['backend'] == 'original_librosa_pyin'
            assert result['original_backend_calls'] == 1
            assert result['fastpath_calls'] == result['fallback_calls'] == 0
            assert result['runtime']['eligible'] is False and result['runtime']['reasons']
    assert frontend.platform.system is actual_system
    monkeypatch.setattr(frontend, 'PrivateFrontend', original_private)


def test_p3_tracker_default_and_private_have_identical_full_timeline(subjects):
    tracker = subjects.tracking; frontend = subjects.frontend
    y = _signal(); original = y.tobytes()
    expected = tracker.track_pitch(lambda s,n:y[s:s+n], len(y), core_seconds=1)
    engine = frontend.select_frontend()
    assert engine.backend == 'exact_floor_viterbi'
    actual = tracker.track_pitch(lambda s,n:y[s:s+n], len(y), core_seconds=1, pyin=engine)
    assert actual == expected and y.tobytes() == original
    assert len(actual['frames']) == 201 and len(actual['windows']) == 3
    assert [row['time_seconds'] for row in actual['frames']] == [i/32000 for i in range(0,len(y),320)]
    record = engine.final(3)
    assert record['frontend_calls'] == record['fastpath_calls'] == 1
    assert record['silent_core_count'] == 2 and record['fallback_calls'] == 0


def test_p4_genuine_worker_decode_outputs_equal_original_frontend(subjects, tmp_path, monkeypatch):
    worker = subjects.worker; frontend = subjects.frontend
    source = _write_case(tmp_path); source_raw = source.read_bytes()
    outputs = []
    for private in (False, True):
        destination = tmp_path/('private' if private else 'original'); destination.mkdir()
        with monkeypatch.context() as patch:
            if not private:
                patch.setattr(frontend, 'select_frontend', lambda: frontend.OriginalFrontend(frontend.runtime_admission()))
            worker.work({'source':str(source), 'source_sha256':hashlib.sha256(source_raw).hexdigest(),
                         'destination':str(destination), 'method':'pyin', 'core_seconds':1})
        outputs.append(json.loads((destination/'pitch.json').read_bytes()))
    assert source.read_bytes() == source_raw
    original, exact = outputs
    assert original['recurrence_execution']['backend'] == 'original_librosa_pyin'
    assert exact['recurrence_execution']['backend'] == 'exact_floor_viterbi'
    assert exact['canonical_frames'] == 64001 and len(exact['frames']) == 201
    assert exact['recurrence_execution']['silent_core_count'] == 2
    assert original['implementation_fingerprint'] != exact['implementation_fingerprint']
    for row in outputs:
        row.pop('implementation_fingerprint'); row.pop('recurrence_execution')
        row['configuration'].pop('recurrence')
    assert exact == original


def test_p5_low_bass_and_yin_keep_original_worker_routes(subjects, tmp_path, monkeypatch):
    worker = subjects.worker; frontend = subjects.frontend
    source = tmp_path/'silence.wav'; sf.write(source, np.zeros(32000,dtype=np.float32), 32000, subtype='FLOAT')
    def forbidden(): raise AssertionError('Unchanged branch constructed exact frontend')
    monkeypatch.setattr(frontend, 'select_frontend', forbidden)
    for method, profile in (('pyin','low-bass'), ('yin','general')):
        destination = tmp_path/(method+'-'+profile); destination.mkdir()
        worker.work({'source':str(source), 'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                     'destination':str(destination), 'method':method, 'profile':profile})
        result = json.loads((destination/'pitch.json').read_bytes())
        assert result['status'] == 'complete' and 'recurrence_execution' not in result
        assert 'recurrence' not in result['configuration']
        if profile == 'low-bass': assert result['configuration']['fmin_hz'] == 30


def test_p6_generic_geometry_refuses_lost_hop_window_or_clock(subjects):
    y = np.zeros(96031,dtype=np.float32)
    result = subjects.tracking.track_pitch(lambda s,n:y[s:s+n], len(y), core_seconds=1)
    subjects.worker.verify_complete_geometry(result, len(y), 32000, 1, 1)
    for fault in ('hop','window','clock','context'):
        changed = deepcopy(result)
        if fault == 'hop': changed['frames'].pop()
        elif fault == 'window': changed['windows'].pop()
        elif fault == 'clock': changed['frames'][3]['time_seconds'] += .01
        else: changed['windows'][1]['context_start_seconds'] += .01
        with pytest.raises(ValueError): subjects.worker.verify_complete_geometry(changed, len(y), 32000, 1, 1)


def test_p7_late_source_mutation_blocks_worker_publication(subjects, tmp_path, monkeypatch):
    worker = subjects.worker
    source = _write_case(tmp_path); destination=tmp_path/'worker';destination.mkdir()
    fingerprint = worker.fingerprint
    reached = []
    def changed(configuration):
        value = fingerprint(configuration)
        assert configuration['recurrence']['backend'] == 'exact_floor_viterbi'
        with source.open('ab') as stream: stream.write(b'late mutation')
        reached.append(True)
        return value
    monkeypatch.setattr(worker, 'fingerprint', changed)
    with pytest.raises(ValueError, match='source identity changed'):
        worker.work({'source':str(source),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                     'destination':str(destination),'method':'pyin','core_seconds':1})
    assert reached == [True] and not (destination/'pitch.json').exists()


def test_p8_real_private_worker_cli_preserves_cold_complete_input(subjects, tmp_path):
    # Test-only package assembly: exact canonical dependencies plus every held
    # private src/djai leaf. No canonical overwrite or module monkeypatch.
    originals={}
    sources={p.name:p for p in (subjects.root/'src/djai').glob('*.py')}
    if subjects.canonical_mode:
        assert subjects.selected_epoch=='integrated'
        assert Path(subjects.worker.__file__).resolve()==subjects.root/'src/djai/pitch_worker.py'
        package_root=subjects.root/'src';package=package_root/'djai'
        originals={path:path.read_bytes() for path in sources.values()}
    else:
        package_root=tmp_path/'package'; package=package_root/'djai';package.mkdir(parents=True)
        sources.update({p.name:p for p in (subjects.candidate/'src/djai').glob('*.py')})
        for name,path in sources.items():
            raw=path.read_bytes(); originals[path]=raw
            with (package/name).open('xb') as stream: stream.write(raw)
    source=_write_case(tmp_path); source_raw=source.read_bytes()
    destination=tmp_path/'worker';destination.mkdir()
    request=tmp_path/'job.json'
    request.write_text(json.dumps({'source':str(source),'source_sha256':hashlib.sha256(source_raw).hexdigest(),
                                  'destination':str(destination),'method':'pyin','core_seconds':1}),encoding='utf-8')
    audio=importlib.import_module(subjects.package_name+'.audio')
    environment=dict(os.environ, PYTHONPATH=str(package_root), PYTHONDONTWRITEBYTECODE='1',
                     OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2')
    environment['PATH']=str(Path(audio.executable('ffmpeg')).resolve().parent)+os.pathsep+environment.get('PATH','')
    for key in ('PYTHONSTARTUP','PYTHONINSPECT','PYTHONHOME'):
        environment.pop(key,None)
    stdout=tmp_path/'stdout.txt';stderr=tmp_path/'stderr.txt'
    with stdout.open('xb') as out,stderr.open('xb') as err:
        completed=subprocess.run([sys.executable,'-B','-m','djai.pitch_worker',str(request)],
            cwd=tmp_path,env=environment,stdout=out,stderr=err,timeout=45,**audio._hidden())
    assert stdout.stat().st_size <= 1024**2 and stderr.stat().st_size <= 1024**2
    assert completed.returncode == 0, stderr.read_text(encoding='utf-8',errors='replace')
    result=json.loads((destination/'pitch.json').read_bytes())
    assert result['status']=='complete' and result['canonical_frames']==64001
    assert len(result['windows'])==3 and len(result['frames'])==201
    assert result['recurrence_execution']['backend']=='exact_floor_viterbi'
    assert result['recurrence_execution']['fastpath_calls']==1
    assert result['recurrence_execution']['silent_core_count']==2
    subjects.frontend.verify_implementation_sources(result['recurrence_execution']['implementation_sources'])
    assert source.read_bytes()==source_raw
    assert all(path.read_bytes()==raw for path,raw in originals.items())
    assert all((package/name).read_bytes()==originals[path] for name,path in sources.items())
