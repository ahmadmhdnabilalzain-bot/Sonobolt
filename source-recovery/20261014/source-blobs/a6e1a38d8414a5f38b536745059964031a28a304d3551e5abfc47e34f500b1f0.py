"""Readonly retained-JSON schema check; does not rebind unavailable cloud media."""
import hashlib
import bisect
import json
import math
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
resolver = runpy.run_path(str(HERE/'resolve_second_chorus.py'))
base = HERE.parent/'evidence-snapshot2'/'analysis'/'rebound'
stages = {name: json.loads((base/name/'result.json').read_text(encoding='utf-8')) for name in ('separation', 'beat', 'structure', 'lyrics')}
checks = []
def retained(path):
    prefix = '/analysis/rebound/'
    if prefix not in path:
        raise ValueError('Reference outside explicit retained stage tree.')
    return base/path.split(prefix, 1)[1]
for name, stage in stages.items():
    assert stage['stage'] == name and stage['status'] == 'complete'
    ref = stage['worker_report']
    body = retained(ref['path']).read_bytes()
    assert len(body) == ref['bytes'] and hashlib.sha256(body).hexdigest() == ref['sha256']
    assert json.loads(body) == stage['report']
    checks.append(name+'_bound_report_equal')
sep, beat, sem = (stages[name]['report'] for name in ('separation', 'beat', 'structure'))
assert isinstance(sep['stems'], list) and {row['name'] for row in sep['stems']} == {'vocals','drums','bass','other'}
assert all(row['frames'] == sep['canonical_frames'] and row['sample_rate_hz'] == 44100 and row['channels'] == 2 and row['time_origin_seconds'] == 0 for row in sep['stems'])
assert sem['source_sha256'] == sep['source_sha256'] and beat['source_sha256'] == sep['canonical_sha256']
assert sem['separation_path'] == stages['separation']['worker_report']['path']
authority = sem['supervised_worker_artifact']
rawbody, journalbody = retained(authority['path']).read_bytes(), retained(authority['status_path']).read_bytes()
assert hashlib.sha256(rawbody).hexdigest() == authority['sha256'] and hashlib.sha256(journalbody).hexdigest() == authority['status_sha256']
raw, journal = json.loads(rawbody), json.loads(journalbody)
assert all(sem.get(key) == value for key,value in raw.items() if key != 'result_path')
assert set(sem)-set(raw) == {'supervised_worker_artifact','pipeline_elapsed_seconds','separation_resources'}
assert journal['result_sha256'] == authority['sha256'] and journal['cleanup_complete'] is True
checks.extend(['actual_list_stem_timeline_schema','original_and_canonical_distinct_join','structure_pipeline_raw_and_journal_join'])
lyric = stages['lyrics']['report']
vocal = next(row for row in sep['stems'] if row['name']=='vocals')
assert stages['lyrics']['lyric_input']['vocal_stem'] == vocal
assert lyric['source_sha256'] == vocal['sha256']
authority = lyric['supervised_worker_artifact']
rawbody,journalbody = retained(authority['path']).read_bytes(),retained(authority['status_path']).read_bytes()
assert hashlib.sha256(rawbody).hexdigest()==authority['sha256'] and hashlib.sha256(journalbody).hexdigest()==authority['status_sha256']
raw,journal=json.loads(rawbody),json.loads(journalbody)
assert all(lyric.get(key)==value for key,value in raw.items() if key!='result_path')
assert set(lyric)-set(raw)=={'supervised_worker_artifact','vocal_stage_resources','vocal_stage_reused'}
assert journal['result_sha256']==authority['sha256'] and journal['cleanup_complete'] is True
assert isinstance(lyric['windows'],list)
checks.extend(['actual_lyrics_windows_vocal_source_join','lyrics_pipeline_raw_and_journal_join'])
runs, ambiguity = resolver['_runs'](sem['segments'], sep['canonical_frames']/44100)
beats,bars,bpm = resolver['_grid'](beat['rhythm'], sep['canonical_frames'], 44100)
tempo = resolver['_native_tempo'](beats,bars,44100,bpm)
assert len(runs)>=2
start = bisect.bisect_left([beats[i] for i in bars], math.ceil(runs[1]['end_seconds']*44100))
candidate = {'without_optional_lyrics':True,'start_bar_index':start,'start_seconds':beats[bars[start]]/44100,'end_seconds':beats[bars[start+4]]/44100,'predicted_beat_steps':[bars[i+1]-bars[i] for i in range(start,start+4)]}
phrases = [phrase for window in lyric['windows'] for phrase in window['segments']]
crossing = [phrase for phrase in phrases if phrase['start_seconds']<runs[1]['end_seconds']<phrase['end_seconds']]
protected,protection = resolver['_protected_endpoint'](runs[1]['end_seconds'],phrases)
protected_start = bisect.bisect_left([beats[i] for i in bars],math.ceil(protected*44100))
result = {'status':'RETAINED_METADATA_SCHEMA_PASS','checks':checks,'second_raw_model_run':runs[1],'four_bar_candidate_metadata':candidate,'native_tempo_estimate':tempo,'endpoint_protection':protection,'protected_end_seconds':protected,'protected_transition_seconds':[beats[bars[protected_start]]/44100,beats[bars[protected_start+4]]/44100],'asr_corroboration':resolver['_phrase_corroboration'](phrases,runs[:2]),'predicted_beats':len(beats),'predicted_bar_anchors':len(bars),'chorus_instruction_verified':False,'media_reverified':False,'retained_lyrics_complete':True,'limitations':['Only original retained JSON references/schema checked; unavailable cloud media not rebound and no musical truth assertion.']}
print(json.dumps(result, indent=2, allow_nan=False))
