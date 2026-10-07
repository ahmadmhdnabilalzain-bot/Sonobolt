"""Public files-plus-duration routing; audio execution belongs to mix_job checks."""
import json
import io
from pathlib import Path
import sys
import types

import pytest

from djai.audio import ROOT
from djai.cli import main


@pytest.fixture
def mix_boundary(monkeypatch):
    calls = []
    module = types.ModuleType('djai.mix_controller')

    def create_mix(paths, *, duration_seconds, instructions=None, output_root, progress=None):
        calls.append({'paths': paths, 'duration_seconds': duration_seconds,
                      'instructions': instructions, 'output_root': output_root,
                      'progress': progress})
        return {'status': 'complete', 'manifest_path': str(Path(output_root)/'result.json')}

    module.run_supervised_mix = create_mix
    monkeypatch.setitem(sys.modules, 'djai.mix_controller', module)
    return module, calls


def test_files_and_total_duration_are_sufficient(mix_boundary, capsys):
    _, calls = mix_boundary
    assert main(['create-mix', 'first song.wav', 'second.mp3', '--duration', '75.25']) == 0
    assert calls == [{'paths': [Path('first song.wav'), Path('second.mp3')],
                      'duration_seconds': 75.25, 'instructions': None,
                      'output_root': ROOT/'outputs', 'progress': None}]
    captured = capsys.readouterr()
    result = json.loads(captured.out)
    assert result['status'] == 'complete'
    assert result['manifest_path'] == str(ROOT/'outputs'/'result.json')
    assert captured.err == ''


def test_twenty_paths_optional_unicode_instruction_and_output(mix_boundary, capsys, tmp_path):
    _, calls = mix_boundary
    paths = [f'\u0623\u063a\u0646\u064a\u0629 {i}.flac' for i in range(20)]
    instruction = '  \u0628\u0639\u062f \u0627\u0644\u0643\u0648\u0631\u0633 \u0627\u0644\u062b\u0627\u0646\u064a — switch after the 2nd chorus\nKeep this phrase.  '
    assert main(['create-mix', *paths, '--duration', '600', '--instructions', instruction,
                 '--output', str(tmp_path)]) == 0
    assert calls[0]['paths'] == [Path(p) for p in paths]
    assert calls[0]['duration_seconds'] == 600.0
    assert isinstance(calls[0]['duration_seconds'], float)
    assert calls[0]['instructions'] == instruction
    assert calls[0]['output_root'] == tmp_path
    assert json.loads(capsys.readouterr().out)['manifest_path'] == str(tmp_path/'result.json')


@pytest.mark.parametrize('status', ['unsupported', 'infeasible', 'failed'])
def test_incomplete_job_never_exits_success(status, mix_boundary, capsys):
    module, _ = mix_boundary
    result = {'status': status, 'manifest_path': 'job/result.json',
              'reason': '\u062a\u0639\u0644\u064a\u0645\u0627\u062a \u063a\u064a\u0631 \u0645\u062f\u0639\u0648\u0645\u0629'}
    module.run_supervised_mix = lambda *args, **kwargs: result
    assert main(['create-mix', 'a.wav', 'b.wav', '--duration', '60']) != 0
    captured = capsys.readouterr()
    assert json.loads(captured.out) == result
    assert '\u062a\u0639\u0644\u064a\u0645\u0627\u062a' in captured.out


@pytest.mark.parametrize('count', [0, 1, 21])
def test_invalid_track_count_is_actionable_and_never_runs(count, mix_boundary, capsys):
    _, calls = mix_boundary
    with pytest.raises(SystemExit) as error:
        main(['create-mix', *[f'{i}.wav' for i in range(count)], '--duration', '60'])
    assert error.value.code == 2
    assert calls == []
    captured = capsys.readouterr()
    assert 'audio' in captured.err.lower()
    if count:
        assert '2' in captured.err and '20' in captured.err


@pytest.mark.parametrize('duration', ['nan', 'inf', '-inf', '0', '-1', 'seconds'])
def test_duration_must_be_positive_finite_seconds(duration, mix_boundary, capsys):
    _, calls = mix_boundary
    with pytest.raises(SystemExit) as error:
        main(['create-mix', 'a.wav', 'b.wav', f'--duration={duration}'])
    assert error.value.code == 2
    assert calls == []
    captured = capsys.readouterr()
    assert '--duration' in captured.err
    assert 'positive finite' in captured.err


def test_duration_is_required(mix_boundary, capsys):
    _, calls = mix_boundary
    with pytest.raises(SystemExit) as error:
        main(['create-mix', 'a.wav', 'b.wav'])
    assert error.value.code == 2
    assert calls == []
    assert '--duration' in capsys.readouterr().err


@pytest.mark.parametrize('remote', ['https://example.test/song.mp3', 'file:///C:/song.wav',
                                  r'\\server\share\song.wav'])
def test_requires_local_filesystem_paths(remote, mix_boundary, capsys):
    _, calls = mix_boundary
    with pytest.raises(SystemExit) as error:
        main(['create-mix', remote, 'b.wav', '--duration', '60'])
    assert error.value.code == 2
    assert calls == []
    assert 'local' in capsys.readouterr().err.lower()


def test_job_exception_is_actionable_failure(mix_boundary, capsys):
    module, _ = mix_boundary

    def fail(*args, **kwargs):
        raise RuntimeError('Output disk is unavailable')

    module.run_supervised_mix = fail
    assert main(['create-mix', 'a.wav', 'b.wav', '--duration', '60']) == 2
    captured = capsys.readouterr()
    assert captured.out == ''
    assert 'Output disk is unavailable' in captured.err


def test_unicode_manifest_is_utf8_on_a_legacy_windows_stdout(mix_boundary, monkeypatch):
    module, _ = mix_boundary
    result = {'status': 'complete', 'manifest_path': '\u0645\u0648\u0633\u064a\u0642\u0649/result.json'}
    module.run_supervised_mix = lambda *args, **kwargs: result
    buffer = io.BytesIO()
    stream = io.TextIOWrapper(buffer, encoding='ascii')
    monkeypatch.setattr(sys, 'stdout', stream)
    try:
        assert main(['create-mix', 'a.wav', 'b.wav', '--duration', '60']) == 0
        stream.flush()
        assert json.loads(buffer.getvalue().decode('utf-8')) == result
    finally:
        stream.detach()


def test_real_job_invalid_paths_publish_failed_manifest(tmp_path, capsys):
    # Keep the real cross-module signature and persisted job lifecycle. Invalid
    # paths stop before analysis, so this integration check loads no models.
    output = tmp_path/'jobs'
    assert main(['create-mix', str(tmp_path/'missing-a.wav'), str(tmp_path/'missing-b.wav'),
                 '--duration', '60', '--output', str(output)]) == 2
    captured = capsys.readouterr()
    result = json.loads(captured.out)
    assert result['status'] == 'failed'
    manifest = Path(result['manifest_path'])
    assert manifest.is_file()
    assert manifest.resolve().is_relative_to(output.resolve())
    assert json.loads(manifest.read_text(encoding='utf-8')) == result
    assert result['failed_at_stage'] == 'preparing'
    assert result['error']['message']
