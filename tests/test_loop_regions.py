from copy import deepcopy
import json
from pathlib import Path
import shutil

import numpy as np
import pytest
import soundfile as sf

from djai import loop_regions as loops
from djai.cache import file_hash

RATE = 44100


def source_report(tmp_path, audio, beats=None):
    path = tmp_path / 'مصدر.wav'
    sf.write(path, audio, RATE, subtype='FLOAT')
    duration = len(audio) / RATE
    report = {'source': {'sha256': file_hash(path), 'duration_seconds': duration},
              'analysis': {'rhythm': {'beats_seconds': beats if beats is not None else
                            np.arange(0, duration + 1e-8, .5).tolist(), 'method': 'fixture reference'}}}
    return path, report


@pytest.fixture(autouse=True)
def cheap_fingerprint(monkeypatch):
    # Fingerprinting dependencies is orthogonal; actual input hashing remains exercised.
    monkeypatch.setattr(loops, 'fingerprint', lambda config: 'f' * 64)


def periodic_audio(seconds=4):
    t = np.arange(round(seconds * RATE)) / RATE
    # Different channels and several harmonics: periods are exactly 0.5 seconds.
    envelope = .3 + .2 * np.cos(2 * np.pi * 2 * t)
    return np.column_stack((envelope * (np.sin(2*np.pi*110*t) + .2*np.sin(2*np.pi*346*t)),
                            envelope * np.sin(2*np.pi*164*t)))


def test_exact_periodic_loop_stereo_and_recurrence(tmp_path):
    source, report = source_report(tmp_path, periodic_audio())
    identity = file_hash(source)
    result = loops.analyze_loop_regions(source, report, pulse_counts=(2,))
    row = next(row for row in result['candidates'] if row['start_frame'] == RATE // 2)
    assert row['end_frame'] - row['start_frame'] == RATE
    assert row['boundary']['neighborhood_cosine_similarity'] == pytest.approx(1, abs=1e-7)
    assert row['pulse_wrap']['mismatch_seconds'] == 0
    assert row['seam']['ratio'] < 3
    assert row['crossings']['words']['status'] == 'unknown'
    assert file_hash(source) == identity
    json.dumps(result, allow_nan=False)
    loops.validate_loop_regions(result, identity, 4.)


def test_shifted_endpoints_change_observable_metrics(tmp_path):
    source, report = source_report(tmp_path, periodic_audio(), [.5, 1., 1.5])
    exact = loops.analyze_loop_regions(source, report, pulse_counts=(2,))['candidates'][0]
    report['analysis']['rhythm']['beats_seconds'][-1] += .001
    shifted = loops.analyze_loop_regions(source, report, pulse_counts=(2,))['candidates'][0]
    assert shifted['seam']['jump_rms'] > 5 * exact['seam']['jump_rms']
    assert shifted['boundary']['neighborhood_cosine_similarity'] < .95
    assert shifted['pulse_wrap']['mismatch_seconds'] == pytest.approx(-44 / RATE)


@pytest.mark.parametrize('kind,label', [('silence','near_silent_boundaries'),
                                      ('constant','near_constant_boundary_samples'),
                                      ('tone','spectrally_concentrated_boundaries')])
def test_low_information_and_no_safety_scores(tmp_path, kind, label):
    t = np.arange(2 * RATE) / RATE
    mono = np.zeros_like(t) if kind == 'silence' else np.full_like(t,.1) if kind == 'constant' else .2*np.sin(2*np.pi*400*t)
    source, report = source_report(tmp_path, np.column_stack((mono,-mono)))
    row = loops.analyze_loop_regions(source, report, pulse_counts=(2,))['candidates'][0]
    assert label in row['low_information']
    if kind != 'silence':
        assert row['boundary']['head_rms'] > .09
    else:
        assert row['seam']['ratio'] is None
        assert row['boundary']['spectral_cosine_distance'] is None
    assert 'score' not in row and 'safe' not in row


def test_note_word_crossings_and_input_identity(tmp_path):
    source, report = source_report(tmp_path, periodic_audio(), [.5, 1., 1.5])
    base = {'status': 'complete', 'source_sha256': report['source']['sha256'], 'duration_seconds':4.}
    report['analysis']['polyphonic_notes'] = {**base, 'note_events': [
        {'start_seconds':.4, 'end_seconds':.8}, {'start_seconds':1.4, 'end_seconds':1.6}]}
    report['analysis']['lyrics'] = {**base, 'windows': [{'segments':[{'words':[
        {'start_seconds':.5, 'end_seconds':.7, 'text':'حد'},
        {'start_seconds':1.2, 'end_seconds':1.8, 'text':'كلمة'}]}]}]}
    result = loops.analyze_loop_regions(source, report, pulse_counts=(2,))
    crosses = result['candidates'][0]['crossings']
    assert crosses['notes']['start_event_indices'] == [0]
    assert crosses['notes']['end_event_indices'] == [1]
    assert crosses['words']['start_count'] == 0  # an exact endpoint is not an interior crossing
    assert crosses['words']['end_event_indices'] == [1]
    before = result['configuration']['analysis_inputs_sha256']
    report['analysis']['lyrics']['windows'][0]['segments'][0]['words'][1]['text'] = 'different'
    changed = loops.analyze_loop_regions(source, report, pulse_counts=(2,))
    assert changed['configuration']['analysis_inputs_sha256'] != before
    report['analysis']['rhythm']['method'] = 'different pulse estimator'
    again = loops.analyze_loop_regions(source, report, pulse_counts=(2,))
    assert again['configuration']['analysis_inputs_sha256'] != changed['configuration']['analysis_inputs_sha256']


def test_no_pulses_and_empty_lyrics_are_explicit(tmp_path):
    source, report = source_report(tmp_path, periodic_audio(), [])
    result = loops.analyze_loop_regions(source, report)
    assert result['candidates'] == [] and result['eligible_candidate_count'] == 0
    report['analysis']['rhythm']['beats_seconds'] = [0., .5, 1.]
    report['analysis']['lyrics'] = {'status':'complete','source_sha256':report['source']['sha256'],
                                  'duration_seconds':4.,'windows':[]}
    row = loops.analyze_loop_regions(source, report)['candidates'][0]
    assert row['crossings']['words']['status'] == 'unknown'


def test_partial_lyrics_do_not_cover_untranscribed_boundaries(tmp_path):
    source, report = source_report(tmp_path, periodic_audio(10), [5.,5.5,6.])
    report['analysis']['lyrics'] = {'status':'complete','source_sha256':report['source']['sha256'],
        'duration_seconds':10.,'windows':[
            {'status':'transcribed_candidate','segments':[{'start_seconds':0.,'end_seconds':1.,
                 'words':[{'start_seconds':.1,'end_seconds':.8,'text':'known'}]}]},
            {'status':'vocal_unconfirmed','segments':[]}]}
    row = loops.analyze_loop_regions(source,report,pulse_counts=(2,))['candidates'][0]['crossings']['words']
    assert row['start_status'] == row['end_status'] == 'unknown'
    assert row['start_count'] is row['end_count'] is None
    report['analysis']['rhythm']['beats_seconds'] = [.5,1.,1.5]
    row = loops.analyze_loop_regions(source,report,pulse_counts=(2,))['candidates'][0]['crossings']['words']
    assert row['start_status'] == 'estimated' and row['start_count'] == 1
    assert row['end_status'] == 'unknown' and row['end_count'] is None


def test_missing_note_field_is_not_zero_notes(tmp_path):
    source, report = source_report(tmp_path,periodic_audio())
    report['analysis']['polyphonic_notes'] = {'status':'complete','source_sha256':report['source']['sha256'],
                                            'duration_seconds':4.}
    with pytest.raises(ValueError,match='note_events'):
        loops.analyze_loop_regions(source,report)


def test_input_digest_excludes_loop_output_and_changes_with_pulses():
    report = {'analysis':{'rhythm':{'beats_seconds':[0.,.5,1.]}}}
    digest = loops.analysis_inputs_digest(report)
    report['analysis']['loop_regions'] = {'configuration':{'analysis_inputs_sha256':digest}}
    assert loops.analysis_inputs_digest(report) == digest
    report['analysis']['rhythm']['beats_seconds'][1] = .6
    assert loops.analysis_inputs_digest(report) != digest


def test_digest_excludes_unused_arrays_but_includes_intervals_and_provenance():
    report = {'analysis':{'polyphonic_notes':{'status':'complete','model':{'sha256':'a'*64},
        'note_events':[{'start_seconds':0.,'end_seconds':1.,'pitch_bends':[0,1,2]}],
        'resources':{'peak_rss':1}}}}
    digest = loops.analysis_inputs_digest(report)
    branch = report['analysis']['polyphonic_notes']
    # A non-serializable object confirms this unused payload is never copied/hashed.
    branch['note_events'][0]['pitch_bends'] = object()
    branch['resources']['peak_rss'] = 9
    assert loops.analysis_inputs_digest(report) == digest
    branch['note_events'][0]['end_seconds'] = 2.
    changed = loops.analysis_inputs_digest(report)
    assert changed != digest
    branch['model']['sha256'] = 'b'*64
    assert loops.analysis_inputs_digest(report) != changed


def test_event_cap_checked_before_unused_array_copy():
    branch = {'note_events':[{'pitch_bends':object()}] * (loops.MAX_EVENTS + 1)}
    with pytest.raises(ValueError,match='bounded note_events'):
        loops.analysis_inputs_digest({'analysis':{'polyphonic_notes':branch}})


@pytest.mark.parametrize('beats', [[0.,1.,.5], [0.,.5,.5], [0.,float('nan'),1.],
                                  [0.,True,1.], [-.1,.5,1.], [0.,1.,5.], [0.,1e-7,1.]])
def test_malformed_pulses_fail_before_decode(tmp_path,monkeypatch,beats):
    source, report = source_report(tmp_path, periodic_audio(), beats)
    monkeypatch.setattr(loops,'decode_file',lambda *a,**kw: pytest.fail('Decoded invalid pulse input'))
    with pytest.raises(ValueError):
        loops.analyze_loop_regions(source, report)


@pytest.mark.parametrize('parameters', [{'max_candidates':65}, {'max_candidates':True},
    {'max_duration_seconds':21}, {'pulse_counts':(0,)}, {'pulse_counts':(True,)}, {'pulse_counts':()}])
def test_invalid_caps(tmp_path,parameters):
    source, report = source_report(tmp_path, periodic_audio())
    with pytest.raises(ValueError):
        loops.analyze_loop_regions(source, report, **parameters)


def test_candidate_cap_spans_timeline_and_bounds_reads(tmp_path,monkeypatch):
    source, report = source_report(tmp_path, periodic_audio(6))
    original = sf.SoundFile.read
    reads = []
    def bounded(self,frames=-1,*args,**kwargs):
        reads.append(frames)
        assert 0 < frames <= 4410
        return original(self,frames,*args,**kwargs)
    monkeypatch.setattr(sf.SoundFile,'read',bounded)
    result = loops.analyze_loop_regions(source, report, pulse_counts=(2,4), max_candidates=3, max_duration_seconds=1.)
    assert len(result['candidates']) == 3
    assert result['candidates'][0]['start_seconds'] == 0
    assert result['candidates'][-1]['end_seconds'] == 6
    assert all(r['duration_seconds'] <= 1 for r in result['candidates'])
    assert reads


def test_source_and_derived_identity_rejected(tmp_path):
    source, report = source_report(tmp_path, periodic_audio())
    wrong = deepcopy(report)
    wrong['source']['sha256'] = 'a'*64
    with pytest.raises(ValueError,match='Source identity'):
        loops.analyze_loop_regions(source, wrong)
    report['analysis']['polyphonic_notes'] = {'status':'complete','source_sha256':'b'*64,'duration_seconds':4.,'note_events':[]}
    with pytest.raises(ValueError,match='another source'):
        loops.analyze_loop_regions(source, report)


def test_post_decode_mutation_and_wrong_timeline(tmp_path,monkeypatch):
    source, report = source_report(tmp_path, periodic_audio())
    def mutate(path,destination,**kwargs):
        shutil.copyfile(path,destination)
        with path.open('ab') as handle:
            handle.write(b'changed')
    monkeypatch.setattr(loops,'decode_file',mutate)
    with pytest.raises(ValueError,match='changed during'):
        loops.analyze_loop_regions(source, report)
    source, report = source_report(tmp_path, periodic_audio())
    report['source']['duration_seconds'] = 4.05
    monkeypatch.setattr(loops,'decode_file',lambda path,destination,**kw: shutil.copyfile(path,destination))
    with pytest.raises(ValueError,match='timeline differs'):
        loops.analyze_loop_regions(source, report)


def test_nonfinite_boundary_rejected(tmp_path,monkeypatch):
    samples = periodic_audio()
    samples[0,0] = np.nan
    source, report = source_report(tmp_path,samples)
    monkeypatch.setattr(loops,'decode_file',lambda path,destination,**kw: shutil.copyfile(path,destination))
    with pytest.raises(ValueError,match='nonfinite'):
        loops.analyze_loop_regions(source, report)


@pytest.mark.parametrize('field,value', [('start_seconds',.2), ('start_frame',True),
                                      ('pulse_count',9), ('duration_seconds',float('inf'))])
def test_persisted_validation_rejects_candidate_corruption(tmp_path,field,value):
    source, report = source_report(tmp_path,periodic_audio())
    result = loops.analyze_loop_regions(source,report)
    result['candidates'][0][field] = value
    with pytest.raises(ValueError):
        loops.validate_loop_regions(result,report['source']['sha256'],4.)


@pytest.mark.parametrize('change', ['ratio', 'crossings', 'spectral', 'level', 'context', 'cap'])
def test_persisted_metric_consistency(tmp_path,change):
    source, report = source_report(tmp_path,periodic_audio())
    result = loops.analyze_loop_regions(source,report)
    row = result['candidates'][0]
    if change == 'ratio': row['seam']['ratio'] += 1
    elif change == 'crossings': row['crossings'] = {}
    elif change == 'spectral': row['boundary']['spectral_cosine_distance'] = 1.5
    elif change == 'level': row['boundary']['level_difference_db'] = None
    elif change == 'context': row['boundary']['neighborhood_cosine_similarity'] = .5
    else: result['configuration']['max_candidates'] = 65
    with pytest.raises(ValueError):
        loops.validate_loop_regions(result,report['source']['sha256'],4.)
