"""Independent saved-JSON cue qualification; no target imports/audio/cloud."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import statistics

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
BASE = ROOT / '.runtime/three-song-second-chorus-demo/evidence-cues1'
REMOTE = PurePosixPath('/tmp/djai-three-song-demo-20261013')
OUT = ROOT / '.runtime/three-song-second-chorus-demo/analysis_driver/review'


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def read_local(path):
    body = path.read_bytes()
    return json.loads(body), {'path': str(path.relative_to(ROOT)), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}


def bound(ref):
    relative = PurePosixPath(ref['path']).relative_to(REMOTE)
    value, local = read_local(BASE / Path(*relative.parts))
    assert local['bytes'] == ref['bytes'] and local['sha256'] == ref['sha256']
    return value


publication, pub_ref = read_local(BASE / 'cues/CUE-PUBLICATION.json')
assert publication['status'] == 'complete_experimental_cue_publication'
assert publication['resolver_sha256'] == '7510d56b8bc930b9915d849e702e258f89a466439df564125e29e29a5c5f2c72'
assert publication['production_activation'] is False
acquisition = json.loads((ROOT / '.runtime/three-song-second-chorus-demo/ACQUISITION.json').read_bytes())
source_shas = {row['id']: row['sha256'] for row in acquisition['tracks']}
expected = {'rebound': (108.9, [110.64,118.12]), 'already-there': (128.34,[129.44,136.7]), 'the-vagabond': (163.31,[163.32,170.8])}
results = []
for row in publication['tracks']:
    cue = bound(row)
    semantic = dict(cue)
    claimed = semantic.pop('result_semantic_sha256')
    assert hashlib.sha256(encoded(semantic)).hexdigest() == claimed
    assert cue['source_sha256'] == source_shas[row['track']] and cue['original_source_reference']['sha256'] == source_shas[row['track']]
    assert cue['chorus_instruction_verified'] is False and cue['original_body_ingress_frame'] == 0
    sep = bound(cue['separation_stage_reference'])
    sep_leaf = bound(cue['separation_reference'])
    sem = bound(cue['semantic_artifact_reference'])
    beat = bound(cue['rhythm_artifact_reference'])
    lyric = bound(cue['lyrics_artifact_reference'])
    for stage in (sep,sem,beat,lyric):
        assert stage['status'] == 'complete' and stage['source'] == sep['source']
        actual = bound(stage['worker_report'])
        assert actual == stage['report'] and actual['status'] == 'complete'
        if 'supervised_worker_artifact' in actual:
            authority = actual['supervised_worker_artifact']
            raw = bound({'path':authority['path'],'bytes':(BASE/Path(*PurePosixPath(authority['path']).relative_to(REMOTE).parts)).stat().st_size,'sha256':authority['sha256']})
            assert all(actual.get(key) == value for key,value in raw.items() if key != 'result_path')
            journal = bound({'path':authority['status_path'],'bytes':(BASE/Path(*PurePosixPath(authority['status_path']).relative_to(REMOTE).parts)).stat().st_size,'sha256':authority['status_sha256']})
        else:
            raw = actual
            journal_path = PurePosixPath(stage['worker_report']['path']).parent/'job-status.json'
            journal = json.loads((BASE/Path(*journal_path.relative_to(REMOTE).parts)).read_bytes())
        assert raw['supervision']['cleanup_complete'] is True and journal['cleanup_complete'] is True and journal['status'] == 'complete'
        assert journal['result_sha256'] == hashlib.sha256((BASE/Path(*PurePosixPath(raw['result_path']).relative_to(REMOTE).parts)).read_bytes()).hexdigest()
    assert sep_leaf == sep['report']
    canonical = cue['canonical_source_reference']
    assert canonical['sha256'] == sep_leaf['canonical_sha256'] and canonical['frames'] == sep_leaf['canonical_frames']
    assert (canonical['sample_rate_hz'],canonical['channels']) == (44100,2)
    assert beat['report']['source_sha256'] == canonical['sha256'] and beat['beat_input']['canonical']['sha256'] == canonical['sha256']
    assert sem['report']['source_sha256'] == cue['source_sha256'] and sem['report']['separation_path'] == cue['separation_reference']['path']
    vocals = next(stem for stem in sep_leaf['stems'] if stem['name'] == 'vocals')
    assert lyric['report']['source_sha256'] == vocals['sha256'] and lyric['lyric_input']['vocal_stem'] == vocals
    assert cue['raw_predictions']['semantic_segments'] == sem['report']['segments']
    assert cue['raw_predictions']['rhythm'] == beat['report']['rhythm']
    assert cue['raw_predictions']['lyrics'] == lyric['report']
    beats, bars = cue['beat_frames'], cue['bar_beat_indices']
    assert all(a<b for a,b in zip(beats,beats[1:])) and all(a<b for a,b in zip(bars,bars[1:]))
    assert beats == [round(t*44100) for t in beat['report']['rhythm']['beats_seconds']]
    endpoint, transition = expected[row['track']]
    assert cue['second_chorus_estimate']['protected_end_frame'] == round(endpoint*44100)
    edge = cue['transition']
    assert edge['bars'] == 4 and [edge['start_frame']/44100,edge['end_frame']/44100] == transition
    start = beats.index(edge['start_frame'])
    assert [index for index in bars if start<=index<=start+16] == list(range(start,start+17,4))
    approach_supported = start>=8 and [index for index in bars if start-8<=index<=start+16] == list(range(start-8,start+17,4))
    assert approach_supported
    windows = []
    for index in bars:
        if index+32>=len(beats) or [bar for bar in bars if index<=bar<=index+32] != list(range(index,index+33,4)):
            continue
        spans = [b-a for a,b in zip(beats[index:index+32],beats[index+1:index+33])]
        if statistics.pstdev(spans)/statistics.mean(spans) <= .10:
            windows.append(index)
    assert windows
    return_windows = [index for index in bars if index+8<len(beats) and [bar for bar in bars if index<=bar<=index+8] == list(range(index,index+9,4))]
    assert return_windows
    assert len(cue['chorus_runs']) >= 3
    if row['track'] == 'already-there':
        assert cue['cue_status'] == 'estimated_crossmodal_chorus'
        assert cue['chorus_runs'][1]['end_seconds'] == 128.34
        assert cue['raw_model_chorus_runs'][1]['start_seconds'] == 180.33
    if row['track'] == 'the-vagabond':
        assert cue['chorus_runs'][1]['end_seconds'] == 163.31
    metadata_dep_count = 0
    media_dep_count = 0
    for dependency in cue['frozen_dependencies']:
        relative = PurePosixPath(dependency['path']).relative_to(REMOTE)
        local_path = BASE/Path(*relative.parts)
        assert len(dependency['physical_owner']) == 7
        if local_path.is_file():
            body = local_path.read_bytes()
            assert len(body) == dependency['bytes'] and hashlib.sha256(body).hexdigest() == dependency['sha256']
            metadata_dep_count += 1
        else:
            assert local_path.suffix in ('.mp3','.wav')
            media_dep_count += 1
    results.append({'track':row['track'],'cue_reference':row,'semantic_digest_matches':True,
                    'native_bpm':cue['estimated_native_bpm'],'protected_endpoint_seconds':endpoint,
                    'transition_seconds':transition,'local_approach_and_exit_supported':True,
                    'stable_eight_bar_window_count':len(windows),'two_bar_return_window_count':len(return_windows),
                    'first_downbeat_seconds':beats[bars[0]]/44100,
                    'bound_retained_metadata_dependencies':metadata_dep_count,
                    'original_media_dependency_references_not_locally_rehashed':media_dep_count,
                    'independent_ordinal_corrobation':'Reference and genuine ASR sequence agree with selected second occurrence; exact waveform timing unverified'})
receipt = {'status':'QUALIFIED_SAVED_CUE_JSON_FOR_BOUNDED_EXPERIMENTAL_RENDER',
           'publication_reference':pub_ref,'rows':results,
           'checks':'All original recorded JSON references, semantic digests, worker leaves/journals, source/canonical/vocal mappings, selected endpoints and used local bar anchors passed.',
           'reviewer_target_audio_model_or_cloud_execution':0,
           'not_verified':['Live original cloud file owners or media rehash in reviewer context (root actual resolver bound those before publication)',
                           'Executed beat/pitch phase, true sung word timing and isolated-stem vocal leakage',
                           'Final actual mix, quality, universal semantic accuracy or engine/CI/merge readiness']}
destination = OUT/'ACTUAL-CUES-QUALIFIED.json'
destination.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
body = destination.read_bytes()
print(json.dumps({'path':str(destination),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),'rows':results}))
