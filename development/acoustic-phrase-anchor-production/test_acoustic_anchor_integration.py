"""Real opt-in consumers and synthetic connected preparation, Ubicloud only.

Synthetic voice/word fixtures are controlled producer inputs, not model or
musical accuracy. No lyrics or reference timestamps feed these tests.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from djai import intro_preparation as prep, intro_selection as select

ROOT = Path(__file__).resolve().parents[2]
POLICY = 'acoustic_phrase_start_v1'


def fixture_module(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT/path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def word_fixture(tmp_path, case='observed_case02'):
    return fixture_module('original_red_fixture',
        'development/acoustic-phrase-anchor-red/test_acoustic_phrase_anchor_red.py').evidence(tmp_path, case)


def grid(rate=44100):
    return {'status': 'estimated', 'beats_per_bar': 4, 'sample_rate_hz': rate,
            'time_origin_seconds': 0, 'beat_frames': [round(i*rate/2) for i in range(81)],
            'downbeat_indices': list(range(0, 81, 4))}


@pytest.mark.parametrize('case', ['observed_case02', 'observed_case05'])
def test_real_cue_separates_acoustic_onset_bar_and_original_word_span(tmp_path, case):
    data, path, frames = word_fixture(tmp_path, case)
    original = deepcopy(data)
    cue = select._first_vocal_cue(grid(), 4, 44100, SimpleNamespace(frames=frames), path,
        data, 'preserve_bounded_pickup', .5, vocal_anchor_policy=POLICY)
    onset = data['intervals'][0]['start_frame']
    word = data['transcription']['words'][0]
    assert cue['vocal_onset_frame'] == onset
    assert cue['source_frame'] != onset
    assert cue['protected_first_word_source_span_frames'] == [word['start_frame'], word['end_frame']]
    assert cue['word_span_preroll_frames'] == cue['source_frame']-word['start_frame'] > 0
    assert cue['requires_outgoing_vocals_ended_before_pickup'] is True
    assert cue['instrumental_intro_voice_absence_claimed'] is False
    assert data == original


def test_real_cue_refuses_word_span_before_observed_previous_bar(tmp_path):
    data, path, frames = word_fixture(tmp_path)
    data['transcription']['words'][0]['start_frame'] = 19*44100
    with pytest.raises(ValueError, match='before the observed preceding bar'):
        select._first_vocal_cue(grid(), 4, 44100, SimpleNamespace(frames=frames), path,
            data, 'preserve_bounded_pickup', .5, vocal_anchor_policy=POLICY)


@pytest.mark.parametrize('defect', ['too_short_final_bar', 'word_in_pickup_head_fade', 'false_declared_preroll'])
def test_real_preroll_refuses_truncation_fade_or_false_mapping(tmp_path, defect):
    data, path, frames = word_fixture(tmp_path)
    cue = select._first_vocal_cue(grid(), 4, 44100, SimpleNamespace(frames=frames), path,
        data, 'preserve_bounded_pickup', .5, vocal_anchor_policy=POLICY)
    selection = {'cue_selection': cue}
    required = cue['word_span_preroll_frames']
    width = required+128
    if defect == 'too_short_final_bar': width = required-1
    if defect == 'word_in_pickup_head_fade': width = required+127
    if defect == 'false_declared_preroll': cue['word_span_preroll_frames'] += 1
    with pytest.raises(ValueError): prep._word_span_preroll(selection, cue['source_frame'], width)


def test_real_preroll_exact_head_boundary_preserves_uncertain_word_span(tmp_path):
    data, path, frames = word_fixture(tmp_path)
    cue = select._first_vocal_cue(grid(), 4, 44100, SimpleNamespace(frames=frames), path,
        data, 'preserve_bounded_pickup', .5, vocal_anchor_policy=POLICY)
    required = cue['word_span_preroll_frames']
    assert prep._word_span_preroll({'cue_selection': cue}, cue['source_frame'], required+128) == required


def connected_preparation(tmp_path, monkeypatch):
    helper = fixture_module('existing_preparation_fixtures', 'tests/test_intro_preparation.py')
    source, separation, grid_path, record = helper.packet(tmp_path)
    info = sf.info(source)
    vocals = next(Path(row['path']) for row in record['stems'] if row['name']=='vocals')
    data = {'status': 'estimated', 'evidence_kind': 'corroborated_vocal_phrase',
        'sample_rate_hz': info.samplerate, 'frames': info.frames, 'time_origin_seconds': 0,
        'vocals_sha256': hashlib.sha256(vocals.read_bytes()).hexdigest(),
        'method': 'controlled producer boundary, not model inference',
        'intervals': [{'start_frame': 37600, 'end_frame': 46000}],
        'transcription': {'method': 'controlled original-script estimates', 'coverage_start_frame': 0,
            'coverage_end_frame': info.frames, 'words': [
                {'start_frame': 28000, 'end_frame': 38200, 'score': .9, 'text': 'one'},
                {'start_frame': 38200, 'end_frame': 40000, 'score': .9, 'text': 'two'},
                {'start_frame': 40000, 'end_frame': 44000, 'score': .9, 'text': 'three'}]}}
    evidence_path = tmp_path/'controlled-evidence.json'
    evidence_path.write_text(json.dumps(data), encoding='utf8')
    def admitted(path, source_arg, canonical, stems, info_arg, dependencies, *, vocal_anchor_policy):
        assert vocal_anchor_policy==POLICY
        assert Path(path)==evidence_path and source_arg==source
        dependencies[str(evidence_path)] = hashlib.sha256(evidence_path.read_bytes()).hexdigest()
        return deepcopy(data)
    # Only ML/origin boundary is controlled. Actual selector, donor/prefix,
    # melody fade, body streaming, file identities and publication run unchanged.
    monkeypatch.setattr(prep, '_vocal_entry_input', admitted)
    original_fade=prep.fade_melody_preroll
    observed=[]
    def check_source_contribution(original, other, rate, **options):
        shaped, details=original_fade(original,other,rate,**options)
        protected=options['protected_tail_frames']
        assert protected>=8000
        assert np.array_equal(shaped[-8000:],original[-8000:])
        observed.append(True)
        return shaped,details
    monkeypatch.setattr(prep,'fade_melody_preroll',check_source_contribution)
    result = prep.prepare_from_evidence(source, separation, grid_path, tmp_path/'prepared',
        vocal_evidence_path=evidence_path, vocal_anchor_policy=POLICY)
    assert observed==[True]
    return source, result


def test_connected_prepare_retains_first_word_preroll_and_body_pcm(tmp_path, monkeypatch):
    source, result = connected_preparation(tmp_path, monkeypatch)
    assert result['preparation_status']=='prepared_experimental'
    assert result['cue_source_frame']==36000
    proof = result['acoustic_anchor_preservation']
    assert proof['original_first_word_source_span_frames']==[28000,38200]
    assert proof['word_span_preroll_frames']==8000
    assert proof['protected_tail_frames']>=8000
    assert proof['original_first_word_output_span_frames']==[result['cue_output_frame']-8000,
                                                            result['cue_output_frame']+2200]
    assert proof['first_word_span_trimmed_or_shifted'] is False
    assert result['junction']['trimmed_preroll_frames']==0
    assert result['verification']['inserted_gap_frames']==0
    assert result['professional_qualified'] is False
    original, rate = sf.read(source, dtype='float32', always_2d=True)
    rendered, actual_rate = sf.read(result['audio']['full'], dtype='float32', always_2d=True)
    assert rate==actual_rate
    assert np.array_equal(rendered[result['cue_output_frame']:],original[result['cue_source_frame']:])
    # Source-contribution protection, not isolated output PCM: intro also
    # contains the donor and transition effect. The body is exactly source PCM.


@pytest.mark.parametrize('defect', ['false_output_word_mapping', 'lost_protected_tail', 'relabel_as_legacy'])
def test_publication_rejects_acoustic_span_receipt_drift(tmp_path, monkeypatch, defect):
    source, result = connected_preparation(tmp_path, monkeypatch)
    if defect=='false_output_word_mapping': result['acoustic_anchor_preservation']['original_first_word_output_span_frames'][0]+=1
    if defect=='lost_protected_tail': result['acoustic_anchor_preservation']['protected_tail_frames']=0
    if defect=='relabel_as_legacy': result['vocal_anchor_policy']='corroborated_word_timestamp'
    with pytest.raises(ValueError): prep.verify_intro_publication(result, Path(result['audio']['full']).parent, source)


def test_public_request_keeps_opt_in_and_original_deadline_memory(tmp_path, monkeypatch):
    from djai import jobs
    paths = [tmp_path/name for name in ('source.fixture','separation.json','grid.json','vocal.json')]
    for path in paths: path.write_text('{}')
    calls=[]
    monkeypatch.setattr(jobs,'run_worker',lambda *args,**kw: calls.append(kw) or {'captured':True})
    prep.prepare_intro(paths[0],tmp_path/'out',separation_path=paths[1],grid_path=paths[2],
        vocal_evidence_path=paths[3],vocal_anchor_policy=POLICY)
    assert calls[-1]['parameters']['vocal_anchor_policy']==POLICY
    assert calls[-1]['memory_mib']==512 and 0<calls[-1]['timeout_seconds']<=600
    prep.prepare_intro(paths[0],tmp_path/'legacy',separation_path=paths[1],grid_path=paths[2],vocal_evidence_path=paths[3])
    assert 'vocal_anchor_policy' not in calls[-1]['parameters']


def test_worker_forwards_opt_in_without_relabeling_word_reports(tmp_path, monkeypatch):
    from djai import intro_worker
    paths = [tmp_path/name for name in ('source.fixture','separation.json','grid.json','vocal.json')]
    for path in paths: path.write_text('{}')
    seen=[]
    monkeypatch.setattr(intro_worker,'prepare_from_evidence',lambda *args,**kw: seen.append(kw) or {'status':'controlled_worker_boundary'})
    (tmp_path/'worker').mkdir()
    job={'mode':'prepare','source':str(paths[0]),'destination':str(tmp_path/'worker'),
         'separation_path':str(paths[1]),'grid_path':str(paths[2]),'vocal_evidence_path':str(paths[3]),
         'vocal_anchor_policy':POLICY}
    for key,path in zip(('separation','grid','vocal_evidence'),paths[1:]):
        job[key+'_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    intro_worker.work(job)
    assert seen[0]['vocal_anchor_policy']==POLICY
    assert all(path.read_text()=='{}' for path in paths)


def test_actual_cli_forwards_opt_in_and_rejects_unknown_policy(tmp_path, monkeypatch, capsys):
    from djai.cli import main
    seen=[]
    monkeypatch.setattr(prep,'prepare_intro',lambda *args,**kw: seen.append(kw) or {'status':'complete','preparation_status':'unsupported','reason':'controlled software boundary'})
    assert main(['prepare-intro',str(tmp_path/'source.wav'),'--vocal-anchor-policy',POLICY])==2
    assert seen[-1]['vocal_anchor_policy']==POLICY
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        main(['prepare-intro',str(tmp_path/'source.wav'),'--vocal-anchor-policy','unknown'])
    assert exc.value.code==2


@pytest.mark.parametrize('policy,cue', [('unknown','first_vocal'),(POLICY,'opening')])
def test_invalid_policy_refuses_before_analysis_or_worker(tmp_path, monkeypatch, policy, cue):
    from djai import jobs
    source=tmp_path/'source.fixture';source.write_text('{}')
    monkeypatch.setattr(jobs,'run_worker',lambda *a,**kw: pytest.fail('Invalid policy launched a worker'))
    with pytest.raises(ValueError,match='vocal anchor policy'):
        prep.prepare_intro(source,tmp_path/'out',cue_policy=cue,vocal_anchor_policy=policy)


@pytest.mark.parametrize('early_event', ['none', 'short_100ms', 'changed_report_hash'])
def test_bound_original_report_retains_short_positive_before_later_phrase(tmp_path, monkeypatch, early_event):
    from djai.cache import atomic_json, file_hash
    from djai.intro_worker import voice_intervals
    from djai.intro_selection import lexical_word_projection
    from djai.lyrics_worker import inspect_decoded_segments
    helper=fixture_module('typed_vocal_report_fixture','tests/test_intro_preparation.py')
    source,root,result,voice_path,word_path=helper.typed_vocal_reports(tmp_path,monkeypatch)
    voice=json.loads(voice_path.read_text(encoding='utf8'))
    if early_event!='none': voice['author_smoothed_scores'][14:21]=[.9]*7
    atomic_json(voice_path,voice)
    result['reports']['voice']['sha256']=file_hash(voice_path)
    result['evidence_exports_sha256'][str(voice_path)]=file_hash(voice_path)
    # Three real accepted decoder rows on the same original-source clock.
    words=json.loads(word_path.read_text(encoding='utf8'))
    segments=words['windows'][0]['decoded_segments']
    segments[0]['text']='one two three'
    segments[0]['words']=[{'start':1.25,'end':1.625,'word':'one','probability':.8},
                          {'start':1.625,'end':1.875,'word':'two','probability':.8},
                          {'start':1.875,'end':2.125,'word':'three','probability':.8}]
    accepted,_=inspect_decoded_segments(segments,0,30)
    words['windows'][0]['segments']=accepted
    atomic_json(word_path,words)
    result['reports']['words']['sha256']=file_hash(word_path)
    result['evidence_exports_sha256'][str(word_path)]=file_hash(word_path)
    rate=result['sample_rate_hz']
    result['transcription']['words']=[{'start_frame':round(w['start_seconds']*rate),
        'end_frame':round(w['end_seconds']*rate),'text':w['text'],'score':w['score'],
        'language':words['windows'][0]['detected_language']['code'],'segment_text':seg['text']}
        for seg in accepted for w in seg['words']]
    result['transcription']['lexical_projection']=lexical_word_projection(result['transcription']['words'])
    # The existing producer list still filters the100ms event: unchanged default.
    end=result['transcription']['coverage_end_frame']
    assert voice_intervals(voice,rate,result['frames'],end)==result['intervals']
    saved_before={path:file_hash(path) for path in (source,voice_path,word_path)}
    if early_event=='changed_report_hash':
        voice['author_smoothed_scores'][14]=.95
        atomic_json(voice_path,voice)
        with pytest.raises(ValueError,match='changed'):
            prep._vocal_report_projection(result,root,source,include_first_positive=True)
        return
    result['earliest_positive_voice_witness']={'interval':result['intervals'][0],'forged_supplied_flag':True}
    exports,witness=prep._vocal_report_projection(result,root,source,include_first_positive=True)
    assert 'forged_supplied_flag' not in witness
    assert exports==result['evidence_exports_sha256']
    assert witness['voice_report_sha256']==file_hash(voice_path)
    assert witness['short_positive_events_retained'] is True
    vocals=tmp_path/'vocals.wav'
    legacy=select._bound_vocal_phrase(result,vocals,result['frames'],rate,.5)
    assert legacy['evidence_kind']=='corroborated_vocal_phrase'
    admitted=dict(result,earliest_positive_voice_witness=witness)
    if early_event=='short_100ms':
        assert witness['interval']=={'start_frame':1600,'end_frame':2400}
        with pytest.raises(ValueError,match='Earlier positive source voice'):
            select._bound_vocal_phrase(admitted,vocals,result['frames'],rate,.5,vocal_anchor_policy=POLICY)
    else:
        assert witness['interval']==result['intervals'][0]
        anchor=select._bound_vocal_phrase(admitted,vocals,result['frames'],rate,.5,vocal_anchor_policy=POLICY)
        assert anchor['earliest_positive_voice_witness']==witness
    assert {path:file_hash(path) for path in saved_before}==saved_before
