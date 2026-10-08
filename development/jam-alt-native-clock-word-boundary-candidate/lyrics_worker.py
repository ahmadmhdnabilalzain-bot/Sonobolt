"""Bounded-window original-script transcription with separate vocal evidence."""
import json
from pathlib import Path
import sys
import time
from dataclasses import asdict
import numpy as np
import soundfile as sf
from .audio import decode_file, native_decoded_timeline
from .cache import atomic_json, fingerprint, file_hash
from .ct2_lyric_output import collect_segments, language_metadata
from .lyric_model import load_lyric_model, installed_lyric_model


def bounded_words(words, offset, duration):
    output = []
    for word in words:
        start, end = float(word['start']), float(word['end'])
        score = float(word.get('probability', 0))
        if not all(np.isfinite(v) for v in (start,end,score)) or not (0 <= start < min(duration,end) and end <= duration+.02):
            continue
        output.append({'start_seconds': offset+start, 'end_seconds': offset+min(duration,end),
                       'text': word['word'], 'score': score, 'score_kind': 'uncalibrated_model'})
    return output


def inspect_decoded_segments(segments, offset, duration):
    """Preserve acceptance thresholds; bounded diagnostics never become accepted text."""
    import math
    from collections import Counter
    accepted=[];observed=[];rejected=[];counts=Counter();total=0;truncated_texts=0
    def numeric(value):
        try:
            result=float(value)
            return result if math.isfinite(result) else None
        except (TypeError,ValueError,OverflowError):return None
    for index,segment in enumerate(segments):
        total+=1;reasons=[];invalid=[]
        if not isinstance(segment,dict):segment={};invalid.append('segment_not_mapping')
        start=numeric(segment.get('start'));raw_end=numeric(segment.get('end'))
        logprob=numeric(segment.get('avg_logprob',-99));no_speech=numeric(segment.get('no_speech_prob',1))
        for key,value in [('start',start),('end',raw_end),('avg_logprob',logprob),('no_speech_prob',no_speech)]:
            if value is None:invalid.append(key)
        text=segment.get('text')
        if not isinstance(text,str):invalid.append('text');text=''
        end=min(duration,raw_end) if raw_end is not None else None
        if start is None or end is None or not 0<=start<end:reasons.append('invalid_timing')
        if not text.strip():reasons.append('empty_text')
        if invalid:reasons.append('invalid_metadata')
        if logprob is not None and logprob < -1:reasons.append('low_avg_logprob')
        if no_speech is not None and no_speech > .6:reasons.append('high_no_speech_prob')
        if not reasons:
            accepted.append({'start_seconds':offset+start,'end_seconds':offset+end,'text':text,
                'status':'estimated','avg_logprob':logprob,'no_speech_score':no_speech,
                'words':bounded_words(segment.get('words',[]),offset,duration)})
        else:counts.update(reasons)
        truncated=len(text)>8192
        truncated_texts+=int(truncated)
        if index<128:
            row={'decoder_index':index,'text':text[:8192],'text_truncated':truncated,'original_text_characters':len(text),
                'start_seconds':offset+start if start is not None else None,
                'end_seconds':offset+raw_end if raw_end is not None else None,
                'avg_logprob':logprob,'no_speech_prob':no_speech,'invalid_metadata_fields':invalid,
                'acceptance':'rejected' if reasons else 'accepted','reasons':reasons}
            observed.append(row)
            if reasons:rejected.append(row)
    return accepted,{'decoder_segment_count':total,'decoder_segments':observed,'rejected_segments':rejected,
        'rejection_reason_counts':dict(counts),'diagnostic_segments_truncated':total>128,
        'diagnostic_segments_omitted':max(0,total-128),'diagnostic_texts_truncated':truncated_texts,
        'diagnostic_policy':{'maximum_segments':128,'maximum_text_characters_per_segment':8192,
            'accepted_text_unchanged':True,'candidate_text_is_not_accepted_transcription':True}}


def capture_internal_skips(logger, start_seconds, end_seconds):
    """Scoped exact-message capture, including lazy generator iteration."""
    import logging
    from contextlib import contextmanager
    @contextmanager
    def capture():
        result={'events':[],'count':0,'truncated':False}
        class Handler(logging.Handler):
            def emit(self, record):
                if record.msg!='No speech threshold is met (%f > %f)':return
                if not isinstance(record.args,tuple) or len(record.args)!=2:return
                try:score,threshold=map(float,record.args)
                except (TypeError,ValueError,OverflowError):return
                result['count']+=1
                if len(result['events'])>=128:result['truncated']=True;return
                finite=bool(np.isfinite(score) and np.isfinite(threshold))
                result['events'].append({'window_start_seconds':start_seconds,'window_end_seconds':end_seconds,
                    'no_speech_prob':score if np.isfinite(score) else None,'threshold':threshold if np.isfinite(threshold) else None,
                    'invalid_numeric_metadata':not finite,'reason':'upstream_no_speech_skip'})
        handler=Handler();previous=logger.level
        logger.addHandler(handler);logger.setLevel(logging.DEBUG)
        try:yield result
        finally:logger.removeHandler(handler);logger.setLevel(previous);handler.close()
    return capture()


def _backend(name):
    if name == 'base':return installed_lyric_model,load_lyric_model
    if name == 'small-int8':
        from .fast_lyric_model import installed_fast_model,load_fast_model
        return installed_fast_model,load_fast_model
    if name == 'turbo-int8':
        from .turbo_int8_model import installed_turbo_int8_model,load_turbo_int8_model
        return installed_turbo_int8_model,load_turbo_int8_model
    raise ValueError('Unknown lyric backend.')


def work(job):
    backend=job.get('backend','base')
    verify_model,load_model=_backend(backend)
    manifest=verify_model()
    if manifest is None:raise ValueError('Requested lyric checkpoint is missing.')
    model_identity=json.dumps(manifest,sort_keys=True,allow_nan=False)
    checkpoint_hash=manifest['assets']['model.bin']['sha256'] if backend=='turbo-int8' else manifest['sha256']
    languages=manifest['semantics']['language_codes'] if backend=='turbo-int8' else manifest['language_vocabulary']
    requested_language=job.get('language')
    if requested_language is not None and requested_language not in languages:raise ValueError('Requested language code is outside the model vocabulary.')
    path,destination=Path(job['source']),Path(job['destination'])
    if file_hash(path)!=job['source_sha256']:raise ValueError('Lyric source identity mismatch before decoding.')
    source_clock=native_decoded_timeline(path,expected_sha256=job['source_sha256'])
    duration=source_clock['source_duration_seconds']
    if isinstance(duration,bool) or not isinstance(duration,(int,float)) or not np.isfinite(duration) or not 0<duration<=1200:raise ValueError('Invalid lyric source duration.')
    canonical=destination/'canonical.wav'
    decode_file(path,canonical,sample_rate=16000,channels=1)
    with sf.SoundFile(canonical) as check:
        if check.samplerate!=16000 or check.channels!=1 or not 0<len(check)<=1200*16000 or abs(len(check)/16000-source_clock['source_timeline']['duration_seconds'])>.02:raise ValueError('Invalid lyric canonical timeline.')
    if file_hash(path)!=job['source_sha256']:raise ValueError('Lyric source changed during decoding.')
    canonical_hash=file_hash(canonical)
    started=time.perf_counter()
    vocal_path=Path(job['vocal_evidence_path']);vocal_hash=file_hash(vocal_path)
    vocal_result=json.loads(vocal_path.read_text(encoding='utf-8'))
    if not isinstance(vocal_result,dict):raise ValueError('Invalid vocal evidence shape.')
    if vocal_result['source_sha256']!=job['source_sha256'] or vocal_result['status']!='complete':raise ValueError('Vocal evidence belongs to another recording or is incomplete.')
    if 'duration_seconds' in vocal_result:
        vocal_duration=vocal_result['duration_seconds']
        if isinstance(vocal_duration,bool) or not isinstance(vocal_duration,(int,float)) or not np.isfinite(vocal_duration) or abs(vocal_duration-duration)>.02:raise ValueError('Vocal evidence timeline mismatch.')
    sounds=vocal_result.get('analysis')
    if not isinstance(sounds,dict):raise ValueError('Invalid vocal analysis shape.')
    intervals=sounds.get('intervals')
    if not isinstance(intervals,list) or len(intervals)>4800:raise ValueError('Invalid or excessive vocal intervals.')
    for interval in intervals:
        if not isinstance(interval,dict):raise ValueError('Invalid vocal interval shape.')
        values=[interval.get(key) for key in ('start_seconds','end_seconds','vocal_score')]
        if any(isinstance(value,bool) or not isinstance(value,(int,float)) or not np.isfinite(value) for value in values):raise ValueError('Invalid vocal interval numeric metadata.')
        begin,finish,score=values
        if not 0<=begin<finish<=duration or not 0<=score<=1:raise ValueError('Vocal interval outside source or score range.')
    model=None;runtime_compute_type=None
    rows, offset = [], 0
    with sf.SoundFile(canonical) as stream:
        while True:
            y = stream.read(30*16000, dtype='float32')
            if not len(y):
                break
            if not np.all(np.isfinite(y)):
                raise ValueError('Invalid transcription audio.')
            length = len(y)/16000
            level = float(20*np.log10(max(1e-8,np.sqrt(np.mean(y.astype(np.float64)**2)))))
            row = {'start_seconds': offset/16000, 'end_seconds': min(duration,offset/16000+length),
                   'status': 'uncertain', 'segments': [], 'language_hypotheses': [], 'vocal_evidence': []}
            row.update(inspect_decoded_segments([],offset/16000,length)[1])
            if level < -70:
                row['status'] = 'silence'
            else:
                # No linguistic content or filename is used as a prompt.
                row['vocal_evidence']=[r['vocal_score'] for r in sounds['intervals']
                    if r['end_seconds']>offset/16000 and r['start_seconds']<offset/16000+length]
                if max(row['vocal_evidence'], default=0) < .2:
                    row['status'] = 'not_attempted_low_vocal_evidence'
                else:
                    if model is None:
                        model,loaded_manifest=load_model()
                        if json.dumps(loaded_manifest,sort_keys=True,allow_nan=False)!=model_identity:raise ValueError('Lyric model identity changed during loading.')
                        runtime_compute_type=getattr(getattr(model,'model',None),'compute_type',None)
                        if not isinstance(runtime_compute_type,str) or len(runtime_compute_type)>64:runtime_compute_type=None
                    if backend in ('small-int8','turbo-int8'):
                        with capture_internal_skips(model.logger,offset/16000,offset/16000+length) as internal:
                            segments,info=model.transcribe(y,language=requested_language,task='transcribe',
                                word_timestamps=True,temperature=0,beam_size=3,condition_on_previous_text=False,vad_filter=False)
                            detected,hypotheses,language_diagnostics=language_metadata(info)
                            language=detected['code']
                            result_rows,counts=collect_segments(segments,lambda *a,**k: None)
                            result={'segments':result_rows}
                            row['language_diagnostics']=language_diagnostics
                            row['decoder_output_counts']=counts
                        row['internal_skip_events']=internal
                    else:
                        import whisper
                        mel = whisper.log_mel_spectrogram(whisper.pad_or_trim(y), n_mels=model.dims.n_mels)
                        _, probabilities = model.detect_language(mel)
                        ranked = sorted(probabilities.items(),key=lambda pair:pair[1],reverse=True)[:5]
                        language = requested_language or ranked[0][0]
                        result = model.transcribe(y, language=language, task='transcribe', fp16=False,
                                   word_timestamps=True, temperature=0, beam_size=3,
                                   condition_on_previous_text=False, verbose=None)
                    row['language_hypotheses'] = hypotheses if backend in ('small-int8','turbo-int8') else [{'code': code, 'score': float(score)} for code,score in ranked]
                    accepted, diagnostics=inspect_decoded_segments(result['segments'],offset/16000,min(length,max(0,duration-offset/16000)))
                    for segment in accepted:segment['language']=language
                    row['segments']=accepted
                    row.update(diagnostics)
                    row['status'] = 'transcribed_candidate' if row['segments'] else 'unintelligible_or_uncertain'
            rows.append(row)
            offset += len(y)
            atomic_json(destination/'worker-progress.json', {'processed_seconds': offset/16000, 'duration_seconds': duration,
                        'elapsed_seconds': time.perf_counter()-started})
    result = {'version': '1.0.0', 'status': 'complete', 'source_sha256': job['source_sha256'], 'source': str(path),
              'duration_seconds': duration, 'source_timeline': source_clock['source_timeline'], 'model': manifest, 'vocal_model': sounds['model'],
              'score_kind': 'uncalibrated_model', 'windows': rows,
              'implementation_fingerprint': fingerprint({'model': checkpoint_hash, 'model_manifest':manifest, 'backend':backend, 'tagger': sounds['model']['assets'], 'language': requested_language}),
              'configuration': {'window_seconds': 30, 'task': 'transcribe', 'language': requested_language,'backend':backend,
                                'word_timestamps': True, 'temperature': 0, 'beam_size': 3, 'vocal_gate': .2,
                                'runtime_reported_compute_type':runtime_compute_type, 'requested_compute_type':'int8' if backend!='base' else 'float32',
                                'device':'cpu','cpu_threads':2 if backend!='base' else None,'num_workers':1 if backend!='base' else None},
              'limitations': ['Transcription and word timing are estimates; singing quality is not validated.',
                             'Language is detected per 30-second window; within-window code switches can be missed.',
                             'Weak vocal evidence remains unknown and can suppress quiet/processed vocals.',
                             'Model vocabulary does not imply every language, dialect or script is accurate.',
                             'Window boundaries may split phrases. No translation or external lyric lookup is performed.']}
    result['backend_coverage_limitations'] = ['Turbo improved six newly selected development PJS songs; training overlap unknown but forced decoding produced text on four of four guitar controls; production gates remain essential and unchanged. No general singing or Arabic accuracy claim.'] if backend=='turbo-int8' else ['General ASR backend; multilingual vocabulary is not validated singing or universal language coverage.']
    if file_hash(canonical)!=canonical_hash:raise ValueError('Lyric canonical audio changed during streaming.')
    if file_hash(path)!=job['source_sha256'] or file_hash(vocal_path)!=vocal_hash:raise ValueError('Lyric source or vocal evidence changed before publication.')
    if json.dumps(verify_model(),sort_keys=True,allow_nan=False)!=model_identity:raise ValueError('Lyric model changed before publication.')
    atomic_json(destination/'lyrics.json',result)
    return result


if __name__ == '__main__':
    job = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as exc:
        atomic_json(Path(job['destination'])/'worker-error.json',{'error': str(exc),'type': type(exc).__name__})
        raise
