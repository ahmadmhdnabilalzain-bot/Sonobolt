"""Actual preparation plus fault injection at the worker publication boundary."""
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from djai.cache import file_hash
from djai import intro_worker


def job_packet(tmp_path):
    rate, frames = 8000, 80000
    source = tmp_path/'original.wav'
    time = np.arange(frames)/rate
    drums = np.zeros((frames,2),dtype=np.float32)
    for start in range(2150,frames-20,2000):
        drums[start:start+20] = [.2,-.1]
    # Audible phase-stable source components support the actual EBU boundary
    # windows; a DC accompaniment has no measured loudness after K-weighting.
    bass = np.column_stack((.08*np.sin(2*np.pi*80*time),.08*np.sin(2*np.pi*80*time))).astype(np.float32)
    other = np.column_stack((.003*np.sin(2*np.pi*600*time),.003*np.sin(2*np.pi*600*time))).astype(np.float32)
    vocals = np.zeros_like(drums)
    # The public first-vocal-bar policy needs observed source voice activity;
    # a silent vocal stem is a valid unsupported input rather than a success.
    vocals[5000:9000] = np.column_stack((.05*np.sin(2*np.pi*1000*time[5000:9000]),) * 2)
    sf.write(source,drums+bass+other+vocals,rate,subtype='FLOAT')
    rows = []
    for name,pcm in [('drums',drums),('bass',bass),('other',other),('vocals',vocals)]:
        path = tmp_path/(name+'.wav')
        sf.write(path,pcm,rate,subtype='FLOAT')
        rows.append({'name':name,'path':str(path),'sha256':file_hash(path),
                     'frames':frames,'sample_rate_hz':rate,'channels':2,
                     'time_origin_seconds':0,'normalization_applied':False})
    separation = tmp_path/'separation.json'
    separation.write_text(json.dumps({'status':'complete','source_sha256':file_hash(source),
                                     'canonical_path':str(source),'canonical_sha256':file_hash(source),
                                     'canonical_frames':frames,'stems':rows}),encoding='utf-8')
    grid = tmp_path/'grid.json'
    grid.write_text(json.dumps({'status':'estimated','source_sha256':file_hash(source),
                               'sample_rate_hz':rate,'beats_per_bar':4,
                               'beat_frames':list(range(2000,80000,2000)),
                               'downbeat_indices':list(range(0,37,4))}),encoding='utf-8')
    evidence_path = tmp_path/'vocal-entry.json'
    evidence_path.write_text(json.dumps({
        'status':'estimated', 'evidence_kind':'corroborated_vocal_phrase',
        'source_sha256':file_hash(source), 'canonical_sha256':file_hash(source),
        'vocals_sha256':rows[-1]['sha256'], 'sample_rate_hz':rate,
        'frames':frames, 'time_origin_seconds':0,
        'method':'Synthetic independent detector fixture',
        'intervals':[{'start_frame':5000,'end_frame':9000}],
        'transcription':{'method':'Synthetic words', 'coverage_start_frame':0,
                         'coverage_end_frame':frames, 'words':[
                             {'start_frame':5000,'end_frame':7000,'text':'first','score':.8},
                             {'start_frame':7000,'end_frame':9000,'text':'phrase','score':.8}]},
        'dependencies_sha256':{str(source):file_hash(source),str(tmp_path/'vocals.wav'):rows[-1]['sha256']}
    }),encoding='utf-8')
    destination = tmp_path/'worker-owned'
    destination.mkdir()
    return {'source':str(source),'source_sha256':file_hash(source),'destination':str(destination),
            'separation_path':str(separation),'separation_sha256':file_hash(separation),
            'grid_path':str(grid),'grid_sha256':file_hash(grid),
            'cue_policy':'opening'}


def test_grid_change_after_actual_prepare_revokes_inner_success(tmp_path,monkeypatch):
    job = job_packet(tmp_path)
    actual = intro_worker.prepare_from_evidence

    def prepare_then_change(*args, **kwargs):
        result = actual(*args, **kwargs)
        # Alter only evidence bytes after the genuine outputs were produced.
        path = Path(job['grid_path'])
        path.write_text(path.read_text(encoding='utf-8')+'\n',encoding='utf-8')
        return result

    monkeypatch.setattr(intro_worker,'prepare_from_evidence',prepare_then_change)
    with pytest.raises(ValueError,match='terminal publication'):
        intro_worker.work(job)
    destination = Path(job['destination'])
    receipt = json.loads((destination/'prepared/intro.json').read_text(encoding='utf-8'))
    assert receipt['status'] == 'failed'
    assert receipt['published'] is False
    assert 'audio' not in receipt
    assert not (destination/'intro.json').exists()
    assert (destination/'prepared/prepared-song.wav').exists()
    assert file_hash(Path(job['source'])) == job['source_sha256']


def test_preexisting_prepared_directory_is_not_revoked(tmp_path):
    job = job_packet(tmp_path)
    existing = Path(job['destination'])/'prepared'
    existing.mkdir()
    receipt = existing/'intro.json'
    receipt.write_text('{"status":"foreign resource"}',encoding='utf-8')
    before = receipt.read_bytes()
    with pytest.raises(FileExistsError):
        intro_worker.work(job)
    assert receipt.read_bytes() == before


def test_actual_success_publishes_both_unqualified_receipts(tmp_path):
    job = job_packet(tmp_path)
    result = intro_worker.work(job)
    destination = Path(job['destination'])
    assert result['preparation_status'] == 'prepared_experimental'
    assert result['professional_qualified'] is False
    assert result['voice_absence_established'] is False
    assert json.loads((destination/'intro.json').read_text(encoding='utf-8')) == result
    assert json.loads((destination/'prepared/intro.json').read_text(encoding='utf-8')) == result


def test_supervisor_revokes_inner_success_when_saved_audio_changes_after_exit(tmp_path,monkeypatch):
    from djai import intro_preparation
    from djai.jobs import WorkerIntegrityError

    job = job_packet(tmp_path)
    actual_verify = intro_preparation.verify_intro_publication
    changed = []

    def mutate_then_verify(result,owned_root,source_path):
        if not changed:
            path = Path(result['audio']['intro'])
            path.write_bytes(b'export changed after the real worker exited')
            changed.append(path)
        return actual_verify(result,owned_root,source_path)

    # Only the parent observer is fault-injected. The child prepares real audio.
    monkeypatch.setattr(intro_preparation,'verify_intro_publication',mutate_then_verify)
    output_root = Path(job['destination'])
    with pytest.raises(WorkerIntegrityError):
        intro_preparation.prepare_intro(Path(job['source']),output_root,
                                        separation_path=Path(job['separation_path']),
                                        grid_path=Path(job['grid_path']),
                                        cue_policy='opening')
    assert len(changed) == 1
    jobs = list(output_root.glob('job-*'))
    assert len(jobs) == 1
    owned = jobs[0]
    assert not (owned/'intro.json').exists()
    inner = json.loads((owned/'prepared/intro.json').read_text(encoding='utf-8'))
    assert inner['status'] == 'failed'
    assert inner['published'] is False
    assert 'audio' not in inner
    assert (owned/'prepared/prepared-song.wav').exists()
    assert (owned/'prepared/preview.wav').exists()
    assert changed[0].exists()
    assert file_hash(Path(job['source'])) == job['source_sha256']


def test_independent_voice_intervals_keep_native_clock_and_reject_brief_events():
    voice = {'evidence_kind': 'dedicated_voice_activity',
             'frame_centers_seconds': [i/70 for i in range(71)],
             'author_smoothed_scores': [.1]*71}
    voice['author_smoothed_scores'][2:5] = [.9]*3
    voice['author_smoothed_scores'][14:35] = [.8]*21
    voice['author_smoothed_scores'][56:70] = [.8]*14
    assert intro_worker.voice_intervals(voice, 8000, 8000, 6000) == [
        {'start_frame': 1600, 'end_frame': 4000}]
    assert intro_worker.voice_intervals(voice, 8000, 8000, 8000) == [
        {'start_frame': 1600, 'end_frame': 4000},
        {'start_frame': 6400, 'end_frame': 8000}]


@pytest.mark.parametrize('damage', ['nonfinite_score', 'wrong_clock', 'mismatched_length'])
def test_independent_voice_intervals_fail_invalid_detector_timeline(damage):
    voice = {'evidence_kind': 'dedicated_voice_activity',
             'frame_centers_seconds': [i/70 for i in range(71)],
             'author_smoothed_scores': [.9]*71}
    if damage == 'nonfinite_score': voice['author_smoothed_scores'][5] = float('nan')
    if damage == 'wrong_clock': voice['frame_centers_seconds'][-1] = 1.2
    if damage == 'mismatched_length': voice['author_smoothed_scores'].pop()
    with pytest.raises(ValueError):
        intro_worker.voice_intervals(voice, 8000, 8000, 8000)


def test_invented_words_cannot_enter_public_supervised_preparation(tmp_path):
    job = job_packet(tmp_path)
    evidence = Path(job['source']).parent/'vocal-entry.json'
    job.update(cue_policy='first_vocal', vocal_evidence_path=str(evidence),
               vocal_evidence_sha256=file_hash(evidence))
    with pytest.raises(ValueError, match='completed supervised'):
        intro_worker.work(job)
    assert not (Path(job['destination'])/'prepared/prepared-song.wav').exists()



def test_final_peak_worker_publishes_consistent_exports_and_revokes_changed_peak_proof(tmp_path):
    from djai import intro_preparation
    job = job_packet(tmp_path)
    job['headroom_policy'] = 'final_peak_minus3_v1'
    result = intro_worker.work(job)
    prepared = Path(job['destination'])/'prepared'
    assert result['headroom_policy'] == 'final_peak_minus3_v1'
    assert result['verification']['body_uniform_gain_equivalence'] is True
    assert all(r['true_peak_dbfs'] <= -3 for r in result['final_peak']['released_peaks'].values())
    intro_preparation.verify_intro_publication(result, prepared, Path(job['source']))
    result['final_peak']['released_peaks']['intro.wav']['true_peak_dbfs'] = -2.9
    with pytest.raises(ValueError, match='final -3'):
        intro_preparation.verify_intro_publication(result, prepared, Path(job['source']))
    intro_preparation.revoke_intro_publication(prepared, 'changed final peak proof')
    receipt = json.loads((prepared/'intro.json').read_text())
    assert receipt['status'] == 'failed' and receipt['published'] is False and 'audio' not in receipt



def test_actual_public_prepare_intro_default_final_peak_uses_original_supervisor(tmp_path):
    from djai import intro_preparation
    job = job_packet(tmp_path)
    original = Path(job['source']).read_bytes()
    result = intro_preparation.prepare_intro(Path(job['source']), Path(job['destination'])/'public',
                    separation_path=Path(job['separation_path']), grid_path=Path(job['grid_path']), cue_policy='opening')
    assert result['headroom_policy'] == 'final_peak_minus3_v1'
    assert result['preparation_status'] == 'prepared_experimental'
    assert result['final_peak']['derivative_pcm_prefix_identity'] is True
    assert result['verification']['body_uniform_gain_equivalence'] is True
    assert result['professional_qualified'] is False
    assert Path(job['source']).read_bytes() == original
    assert all(row['true_peak_dbfs'] <= -3 for row in result['final_peak']['released_peaks'].values())
    saved = json.loads(Path(result['result_path']).read_text())
    assert saved == result
