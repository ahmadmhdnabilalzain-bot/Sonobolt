"""One original-supervised model stage; labels and human timings are absent."""
import argparse
import gc
from pathlib import Path
import numpy as np
import soundfile as sf
from common import ROOT, REPO, admitted_artifact, authorized_case, complete_binding, load, native_clock, save, sha
from policy import POLICY, acoustic_decision
from native_view import original_view, coverage_note


def svd(row, case):
    from djai.jobs import run_worker
    clock = native_clock(row['source_path']); save(case / 'SOURCE-CLOCK.json', clock)
    result = run_worker(Path(row['source_path']), case / 'source-svd', module='djai.veracity_activity_worker',
                        result_name='voice-activity.json', parameters={}, timeout_seconds=580, memory_mib=3072)
    assert result['status'] == 'complete' and result['source_sha256'] == row['source_sha256']
    assert result['source_timeline'] == clock['source_timeline']
    save(case / 'SVD-STAGE.json', result)


def separate(row, case):
    from djai.separation import separate as separation
    result = separation(Path(row['source_path']), case / 'separation', segment_seconds=2, timeout_seconds=580, memory_mib=3072)
    assert result['status'] == 'complete' and result['source_sha256'] == row['source_sha256']
    clock = admitted_artifact(case,'SOURCE-CLOCK.json','svd')['source_timeline']
    header = sf.info(result['canonical_path'])
    assert header.samplerate == clock['sample_rate_hz'] == 44100 and header.channels == clock['channels'] == 2
    assert header.frames == clock['frames'] and sha(result['canonical_path']) == result['canonical_sha256']
    for stem in result['stems']:
        assert sha(stem['path']) == stem['sha256'] and stem['frames'] == header.frames
    save(case / 'SEPARATION-STAGE.json', result)


def asr(row, case):
    from djai.audio import decode_file
    from djai.intro_worker import installed_vocal_entry_models
    from djai.ct2_lyric_output import collect_segments, language_metadata
    from djai.lyrics_worker import inspect_decoded_segments
    from djai.intro_selection import lexical_word_projection
    voice_manifest, manifest, loader, _, backend = installed_vocal_entry_models()
    assert backend == 'turbo-int8'  # No installed-small fallback or different ASR retry.
    folder = case / 'asr'; folder.mkdir(exist_ok=False)
    decoded = folder / 'original-source-16000.wav'; decode_file(Path(row['source_path']), decoded, sample_rate=16000, channels=1)
    decoded_sha = sha(decoded); clock = admitted_artifact(case,'SOURCE-CLOCK.json','svd')['source_timeline']
    rate, frames = clock['sample_rate_hz'], clock['frames']; coverage = min(120., frames/rate)
    coverage_end = min(frames, round(coverage*rate)); limit = round(coverage*16000)
    model, loaded = loader(); assert loaded == manifest
    words = []; windows = []; offset = 0
    with sf.SoundFile(decoded) as reader:
        assert reader.samplerate == 16000 and reader.channels == 1 and abs(reader.frames/16000-frames/rate) <= .02
        while offset < limit:
            audio = reader.read(min(30*16000, limit-offset), dtype='float32')
            assert len(audio) > 0 and np.isfinite(audio).all()
            segments, metadata = model.transcribe(audio, language=None, task='transcribe', word_timestamps=True,
                temperature=0, beam_size=3, condition_on_previous_text=False, vad_filter=False)
            raw, counts = collect_segments(segments, lambda *args, **kwargs: None)
            accepted, diagnostics = inspect_decoded_segments(raw, offset/16000, len(audio)/16000)
            detected, hypotheses, language_diagnostics = language_metadata(metadata)
            windows.append({'start_seconds': offset/16000, 'end_seconds': (offset+len(audio))/16000,
                'decoded_segments': raw, 'segments': accepted, 'decoder_output_counts': counts, 'diagnostics': diagnostics,
                'detected_language': detected, 'language_hypotheses': hypotheses, 'language_diagnostics': language_diagnostics})
            for segment in accepted:
                for word in segment['words']:
                    first, last = round(word['start_seconds']*rate), round(word['end_seconds']*rate)
                    if 0 <= first < last <= coverage_end and word['text'].strip():
                        words.append({'start_frame': first, 'end_frame': last, 'text': word['text'], 'score': word['score'],
                                      'language': detected['code'], 'segment_text': segment['text']})
            offset += len(audio)
    del model; gc.collect()
    assert sha(decoded) == decoded_sha and installed_vocal_entry_models()[:2] == (voice_manifest, manifest)
    save(case / 'WORD-EVIDENCE.json', {'status': 'complete', 'evidence_kind': 'actual_original_source_word_timing',
        'source_sha256': row['source_sha256'], 'source_timeline': clock, 'time_origin_seconds': 0,
        'decoded_sha256': decoded_sha, 'coverage_frames': [0, coverage_end], 'words': words,
        'lexical_projection': lexical_word_projection(words), 'windows': windows, 'model': manifest,
        'configuration': {'window_seconds': 30, 'maximum_coverage_seconds': 120, 'language': None, 'prompt': None,
            'task': 'transcribe', 'temperature': 0, 'beam_size': 3, 'condition_on_previous_text': False, 'vad_filter': False},
        'human_labels_read': False, 'professional_qualified': False})


def activity(case):
    from djai.intro_worker import voice_intervals
    from djai.voice_activity_query import query_voice_activity
    voice = admitted_artifact(case,'SVD-STAGE.json','svd'); clock = voice['source_timeline']
    rate, frames = clock['sample_rate_hz'], clock['frames']
    query_voice_activity(voice,source_sha256=voice['source_sha256'],start_seconds=0,end_seconds=voice['source_duration_seconds'])
    # Every smoothed threshold crossing survives, including transient earlier
    # activity. Persistence is tested by the decision, not used to skip entries.
    full=[];start=None
    centers=voice['frame_centers_seconds'];scores=voice['author_smoothed_scores']
    for index in range(len(centers)-1):
        first=min(frames,round(centers[index]*rate));last=min(frames,round(centers[index+1]*rate))
        if scores[index]>.51 and last>first:
            if start is None:start=first
        elif start is not None:
            if first>start:full.append({'start_frame':start,'end_frame':first})
            start=None
    if start is not None:
        last=min(frames,round(centers[-1]*rate))
        if last>start:full.append({'start_frame':start,'end_frame':last})
    coverage=min(frames,120*rate)
    prefix=[{'start_frame':row['start_frame'],'end_frame':min(row['end_frame'],coverage)} for row in full if row['start_frame']<coverage]
    return voice, clock, full, prefix


def panns(row, case):
    import torch
    import torchaudio
    from djai.tag_model import Cnn6Inference, installed_tag_model
    _, clock, full, intervals = activity(case)
    rate, frames = clock['sample_rate_hz'], clock['frames']; assert rate == 44100
    sep = admitted_artifact(case,'SEPARATION-STAGE.json','separate'); word = admitted_artifact(case,'WORD-EVIDENCE.json','asr')
    saved_clock = admitted_artifact(case,'SOURCE-CLOCK.json','svd')['source_timeline']
    assert saved_clock == clock
    original = original_view(row, sep, clock)
    vocals = next(stem for stem in sep['stems'] if stem['name'] == 'vocals')
    view_files = (('original', Path(original['path']), original['decoded_input_sha256']),
                  ('separated_vocals', Path(vocals['path']), vocals['sha256']))
    observations = []; window_specs = []
    if intervals:
        onset = intervals[0]['start_frame']; ten = 10*rate
        if frames >= ten:
            first = max(0, min(onset-5*rate, frames-ten))
            window_specs.append(('straddling_first_svd', first, first+ten))
            before = max(0, onset-ten)
            if onset-before >= .25*rate:
                window_specs.append(('before_first_svd', before, onset))
            retained = word['lexical_projection']['words']
            if retained:
                first = max(0, min(retained[0]['start_frame']-2*rate, frames-ten))
                window_specs.append(('first_retained_asr_phrase', first, first+ten))
    frozen_windows=[]
    for role,first,last in window_specs:
        for view,path,expected in view_files:
            assert sha(path)==expected
            with sf.SoundFile(path) as reader:
                assert reader.samplerate==rate and reader.channels==2 and len(reader)==frames and last<=frames
                reader.seek(first);pcm=reader.read(last-first,dtype='float32',always_2d=True)
            assert pcm.shape == (last-first, 2) and np.isfinite(pcm).all()
            frozen_windows.append({'view':view,'role':role,'start_frame':first,'end_frame':last,'decoded_input_sha256':expected,
                'original_recording_sha256':row['source_sha256'],
                'native_pcm_sha256':__import__('hashlib').sha256(np.ascontiguousarray(pcm).tobytes()).hexdigest()})
    save(case/'PANNs-WINDOW-FREEZE.json',{'status':'frozen_before_panns_predictions','windows':frozen_windows,
        'original_native_view':original,
        'svd_artifact_sha256':sha(case/'SVD-STAGE.json'),'word_artifact_sha256':sha(case/'WORD-EVIDENCE.json'),
        'human_labels_read':False,'predictions_seen':False})
    model = Cnn6Inference() if window_specs else None
    manifest = installed_tag_model(); assert manifest is not None
    labels = [item['display_name'] for item in model.labels] if model else []
    targets = [*POLICY['panns_voice_classes'], 'Music']; torch.set_num_threads(2)
    for role, first, last in window_specs:
        for view, path, expected in view_files:
            assert sha(path) == expected
            with sf.SoundFile(path) as reader:
                assert reader.samplerate == rate and reader.channels == 2 and len(reader) == frames and last <= frames
                reader.seek(first); pcm = reader.read(last-first, dtype='float32', always_2d=True)
            assert pcm.shape == (last-first, 2) and np.isfinite(pcm).all()
            frozen_window=next(item for item in frozen_windows if item['view']==view and item['role']==role)
            assert frozen_window['native_pcm_sha256']==__import__('hashlib').sha256(np.ascontiguousarray(pcm).tobytes()).hexdigest()
            mono = pcm.mean(axis=1, dtype=np.float32)
            model_input = torchaudio.functional.resample(torch.from_numpy(mono), rate, 32000).numpy()
            raw = model(model_input); assert raw.shape == (527,) and np.isfinite(raw).all()
            observations.append({'view': view, 'role': role, 'start_frame': first, 'end_frame': last,
                'decoded_input_sha256': expected, 'original_recording_sha256':row['source_sha256'],
                'native_pcm_sha256': __import__('hashlib').sha256(np.ascontiguousarray(pcm).tobytes()).hexdigest(),
                'model_input_pcm_sha256': __import__('hashlib').sha256(np.ascontiguousarray(model_input).tobytes()).hexdigest(),
                'model_input_rate_hz': 32000, 'model_input_frames': len(model_input),
                'target_class_raw_scores': {name: float(raw[labels.index(name)]) for name in targets},
                'top_classes': [{'label': labels[int(i)], 'raw_score': float(raw[i])} for i in np.argsort(raw)[::-1][:15]],
                'all_class_raw_scores': {name: float(value) for name, value in zip(labels, raw)}})
    assert installed_tag_model() == manifest
    assert original_view(row, sep, clock) == original
    save(case / 'ACOUSTIC-EVIDENCE.json', {'status': 'complete', 'evidence_kind': 'first_vocal_acoustic',
        'source_sha256': row['source_sha256'], 'source_timeline': clock, 'source_svd_intervals_full': full,
        'source_svd_intervals_decision_coverage': intervals, 'coverage_frames': [0, min(frames,120*rate)],
        'original_native_view':original, 'coverage_boundary':coverage_note(full, intervals, rate=rate, frames=frames),
        'panns_model': manifest, 'observations': observations, 'human_labels_read': False,
        'native_onset_shifted_from_gt': False, 'professional_qualified': False})


def decide(row, case):
    from djai.intro_selection import _bound_vocal_phrase
    from djai.intro_worker import voice_intervals
    voice, clock, full, prefix = activity(case)
    sep = admitted_artifact(case,'SEPARATION-STAGE.json','separate'); words = admitted_artifact(case,'WORD-EVIDENCE.json','asr')
    acoustic = admitted_artifact(case,'ACOUSTIC-EVIDENCE.json','panns')
    rate, frames = clock['sample_rate_hz'], clock['frames']
    vocals = next(stem for stem in sep['stems'] if stem['name'] == 'vocals')
    # Real words and scores only. This envelope is a legacy-selector comparison,
    # not an admitted vocal producer or a manufactured acoustic lexical phrase.
    baseline_input = {'status': 'estimated', 'evidence_kind': 'corroborated_vocal_phrase',
        'method': 'actual original-source SVD and actual unprompted original-source Turbo word outputs; benchmark selector projection only',
        'vocals_sha256': vocals['sha256'], 'sample_rate_hz': rate, 'frames': frames, 'time_origin_seconds': 0,
        'intervals': voice_intervals(voice,rate,frames,min(frames,120*rate)), 'transcription': {'method': 'actual turbo-int8 original-source decoder output',
            'coverage_start_frame': 0, 'coverage_end_frame': words['coverage_frames'][1], 'words': words['words']}}
    try:
        raw = _bound_vocal_phrase(baseline_input, Path(vocals['path']), frames, rate, .5)
        baseline = {'status': 'supported_experimental', 'onset_frame': raw['onset_frame'], 'onset_seconds': raw['onset_frame']/rate,
                    'selector_projection': raw, 'professional_qualified': False, 'production_cue_admitted': False}
    except ValueError as error:
        baseline = {'status': 'refused', 'reason': str(error), 'onset_frame': None, 'onset_seconds': None,
                    'professional_qualified': False, 'production_cue_admitted': False}
    decision = acoustic_decision(prefix, acoustic['observations'], rate=rate, frames=frames)
    boundary = coverage_note(full, prefix, rate=rate, frames=frames)
    if boundary['insufficient_in_scope_persistence_of_sustained_full_interval']:
        assert decision['status'] != 'supported_experimental'
        decision['reason'] = 'earliest_voice_interval_has_insufficient_in_scope_persistence_at120s_boundary'
    save(case / 'DECISIONS.json', {'recording_family_id': row['recording_family_id'], 'split': row['split'], 'artist_family': row['artist_family'],
        'source_sha256': row['source_sha256'], 'native_source_clock': clock, 'source_clock_retimed': False,
        'asr_first': baseline, 'acoustic_first': decision, 'complete_source_svd_intervals': full,
        'coverage_boundary':boundary,
        'short_threshold_intervals_preserved': [interval for interval in full if interval['end_frame']-interval['start_frame']<__import__('math').ceil(.15*rate)],
        'earliest_full_source_svd_onset_seconds': full[0]['start_frame']/rate if full else None,
        'word_count': len(words['words']), 'retained_word_count': len(words['lexical_projection']['words']),
        'evidence_sha256': {name: sha(case / name) for name in ('SVD-STAGE.json', 'SEPARATION-STAGE.json', 'WORD-EVIDENCE.json', 'ACOUSTIC-EVIDENCE.json')},
        'GT_read': False, 'professional_qualified': False, 'production_ready': False})


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--family', required=True); parser.add_argument('--stage', choices=('svd','separate','asr','panns','decide'), required=True)
    args = parser.parse_args(); row, case, freeze = authorized_case(args.family)
    {'svd': svd, 'separate': separate, 'asr': asr, 'panns': panns, 'decide': decide}[args.stage](row, case)
    complete_binding(row, freeze)
    outputs={'svd':['SOURCE-CLOCK.json','SVD-STAGE.json'],'separate':['SEPARATION-STAGE.json'],
        'asr':['WORD-EVIDENCE.json'],'panns':['PANNs-WINDOW-FREEZE.json','ACOUSTIC-EVIDENCE.json'],'decide':['DECISIONS.json']}[args.stage]
    print(__import__('json').dumps({'family': args.family, 'stage': args.stage, 'status': 'complete',
        'artifacts_sha256':{name:sha(case/name) for name in outputs},'GT_read':False,'professional_qualified':False}))


if __name__ == '__main__':
    main()
