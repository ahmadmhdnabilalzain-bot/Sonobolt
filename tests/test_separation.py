import json
import subprocess
import sys
import numpy as np
import pytest
import soundfile as sf
from djai import separation
from djai.jobs import WorkerResourceError


def test_worker_timeout_is_failed_not_empty_success(tmp_path, monkeypatch):
    audio = tmp_path/'input.wav'
    sf.write(audio, np.zeros(8000), 8000)
    original_bytes = audio.read_bytes()
    monkeypatch.setattr(separation, 'installed_stem_model', lambda: ('unused', {}))
    original_popen = subprocess.Popen
    processes = []
    def substitute(command, **kwargs):
        if '-m' in command and 'djai.stems_worker' in command:
            command = [sys.executable, '-c', 'import time; time.sleep(30)']
            process = original_popen(command, **kwargs)
            processes.append(process)
            return process
        return original_popen(command, **kwargs)
    monkeypatch.setattr(subprocess, 'Popen', substitute)
    with pytest.raises(WorkerResourceError, match='time budget|memory') as stopped:
        separation.separate(audio, tmp_path/'outputs', timeout_seconds=1)
    assert stopped.value.cleanup_complete is True
    assert len(processes) == 1 and processes[0].poll() is not None
    ledger = next((tmp_path/'outputs').glob('*/job-status.json'))
    assert json.loads(ledger.read_text())['status'] == 'failed'
    assert audio.read_bytes() == original_bytes


def test_resource_settings_rejected_before_work(tmp_path):
    with pytest.raises(ValueError, match='resource'):
        separation.separate(tmp_path/'anything', tmp_path, segment_seconds=float('nan'))
