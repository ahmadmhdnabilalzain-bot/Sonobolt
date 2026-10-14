import json
import subprocess
import sys
from types import SimpleNamespace
import numpy as np
import pytest
import soundfile as sf
from djai import jobs, separation
from djai.jobs import WorkerResourceError


def test_worker_timeout_is_failed_not_empty_success(tmp_path, monkeypatch):
    audio = tmp_path/'input.wav'
    sf.write(audio, np.zeros(8000), 8000)
    original_bytes = audio.read_bytes()
    monkeypatch.setattr(separation, 'installed_stem_model', lambda: ('unused', {}))
    original_popen = subprocess.Popen
    processes = []
    real_time = jobs.time
    post_launch_time = [None]
    def substitute(command, **kwargs):
        if '-m' in command and 'djai.stems_worker' in command:
            command = [sys.executable, '-c', 'import time; time.sleep(30)']
            process = original_popen(command, **kwargs)
            processes.append(process)
            post_launch_time[0] = real_time.monotonic()
            return process
        return original_popen(command, **kwargs)
    monkeypatch.setattr(subprocess, 'Popen', substitute)
    # Include genuine source/code preflight in a deterministic exhausted allowance.
    # Replace only jobs' time reference, never the shared time module's clock.
    preflight_samples = iter((0.0, 2.0))
    monkeypatch.setattr(jobs, 'time', SimpleNamespace(
        monotonic=lambda: next(preflight_samples, 2.0), sleep=real_time.sleep))
    with pytest.raises(WorkerResourceError,
                       match='allowance exhausted during preflight before process launch') as preflight:
        separation.separate(audio, tmp_path/'preflight-outputs', timeout_seconds=1)
    assert preflight.value.cleanup_complete is True
    assert processes == [] and post_launch_time[0] is None
    preflight_ledger = next((tmp_path/'preflight-outputs').glob('*/job-status.json'))
    preflight_status = json.loads(preflight_ledger.read_text())
    assert preflight_status['status'] == 'failed'
    assert preflight_status['cleanup_complete'] is True
    assert preflight_status['cleanup_state'] == 'no_worker'
    assert preflight_status['invalid_result_cleanup_complete'] is True
    assert preflight_status['observed_process_identities'] == []
    assert not list((tmp_path/'preflight-outputs').glob('*/separation.json'))
    assert audio.read_bytes() == original_bytes

    # The postlaunch scene deliberately excludes preflight delay from its test
    # clock, then advances with REAL elapsed time after the actual child exists.
    # The unchanged supervisor must stop the genuine sleeping subprocess.
    def postlaunch_clock():
        return (0.0 if post_launch_time[0] is None
                else real_time.monotonic()-post_launch_time[0])
    monkeypatch.setattr(jobs, 'time', SimpleNamespace(
        monotonic=postlaunch_clock, sleep=real_time.sleep))
    with pytest.raises(WorkerResourceError, match='Worker exceeded its time budget') as stopped:
        separation.separate(audio, tmp_path/'outputs', timeout_seconds=1)
    assert stopped.value.cleanup_complete is True
    assert len(processes) == 1 and processes[0].poll() is not None
    ledger = next((tmp_path/'outputs').glob('*/job-status.json'))
    status = json.loads(ledger.read_text())
    assert status['status'] == 'failed'
    assert status['cleanup_complete'] is True
    assert status['cleanup_state'] == 'verified_observed_identities'
    assert status['invalid_result_cleanup_complete'] is True
    assert status['observed_process_identities']
    assert not list((tmp_path/'outputs').glob('*/separation.json'))
    assert audio.read_bytes() == original_bytes


def test_resource_settings_rejected_before_work(tmp_path):
    with pytest.raises(ValueError, match='resource'):
        separation.separate(tmp_path/'anything', tmp_path, segment_seconds=float('nan'))
