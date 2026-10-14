"""Independent retained-metadata audit. No engine/model/audio imports or reads."""
import base64
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
CAPTURE = ROOT/'.runtime/guitarset-eight-bar-stream-actual-214fbc00db56440da18451a32b9d3864-restored-cwd'
PREP = ROOT/'.runtime/guitarset-eight-bar-development-preparation/executable-preparation'
held = {}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def stamp(path):
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and not path.is_symlink()
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def read(path, row=None):
    before = stamp(path)
    raw = path.read_bytes()
    assert stamp(path) == before
    if path in held:
        assert held[path] == (before,raw)
    else:
        held[path] = (before,raw)
    if row:
        assert (len(raw),digest(raw)) == (row['bytes'],row['sha256'])
    return raw


def ref(path):
    raw = read(path)
    return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':digest(raw)}


def main():
    packed = read(CAPTURE/'ORIGINAL-METADATA.zip', {'bytes':47359,'sha256':'93fbf52c62460f9cea05e7fb32d634239496cf82792398caf55c6f1f5f3a60cc'})
    lines = read(CAPTURE/'SSH.stdout.txt').decode().splitlines()
    tag = f'{len(packed)} {digest(packed)}'
    first = [i for i,line in enumerate(lines) if line == 'GUITARSET_EIGHT_BAR_METADATA_BEGIN '+tag]
    last = [i for i,line in enumerate(lines) if line == 'GUITARSET_EIGHT_BAR_METADATA_END '+tag]
    assert len(first) == len(last) == 1 and first[0] < last[0]
    assert base64.b64decode(''.join(lines[first[0]+1:last[0]]),validate=True) == packed
    assert not any(line.strip() for line in lines[last[0]+1:])
    assert read(CAPTURE/'SSH.EXIT.txt').strip() == b'0'
    assert read(CAPTURE/'SSH.stderr.txt') == b''
    with zipfile.ZipFile(io.BytesIO(packed)) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == 20 and z.testzip() is None
        assert all(not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts for n in names)
        blobs = {n:z.read(n) for n in names}
    for n,raw in blobs.items():
        assert read(CAPTURE/'metadata'/n) == raw
    js = lambda n:json.loads(blobs[n])
    collection = js('COLLECTION.json')
    records = collection['original_records']
    assert len(records) == 19 and {r['archive_member'] for r in records} == set(names)-{'COLLECTION.json'}
    bypath = {}
    for r in records:
        raw = blobs[r['archive_member']]; row = r['original_reference']
        assert (len(raw),digest(raw)) == (row['bytes'],row['sha256'])
        assert len(r['original_physical']) == 8 and r['original_physical'][4] == len(raw)
        assert row['path'] not in bypath
        bypath[row['path']] = (r,raw)
    def cloud(row):
        r,raw = bypath[row['path']]
        assert r['original_reference'] == row
        return json.loads(raw)
    freeze = json.loads(read(PREP/'payload/SOURCE-FREEZE.json',collection['source_freeze_reference']))
    manifest = json.loads(read(PREP/'payload/COMMAND-MANIFEST.json',collection['source_manifest_reference']))
    protocol = json.loads(read(PREP/'payload/PROTOCOL.json'))
    assert freeze['row_count'] == 303
    for row in freeze['owned_files']:read(PREP/'payload'/row['path'],row)
    for row in freeze['external_files']:read(ROOT/row['path'],row)
    for prefix,key,count in [('src/djai','production_members',116),('tests','permanent_test_members',126),('scripts','script_members',53)]:
        assert len(freeze[key]) == count
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/prefix).rglob('*.py')) == freeze[key]
    guard = js('guard/result.json'); dispatch = js('operator/DISPATCH.json'); terminal = js('operator/TERMINAL.json')
    assert guard['status'] == 'complete' and guard['returncode'] == 0 and terminal['returncode'] == 0
    assert guard['command'] == manifest['child_argv'] and dispatch['command'] == manifest['guard_argv']
    assert guard['limits'] == manifest['limits'] == dispatch['limits'] == {'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert guard['elapsed_seconds'] < 600 and guard['peak_process_tree_rss_mib'] < 3072 and guard['minimum_sampled_available_memory_mib'] >= 256
    assert guard['stdout_sha256'] == digest(blobs['guard/stdout.txt']) and guard['stderr_sha256'] == digest(blobs['guard/stderr.txt'])
    assert guard['source_inventory_unchanged'] is True
    expected = {'/workspaces/djai-engine/'+p:digest(read(ROOT/p)) for p in freeze['production_members']}
    assert guard['source_hashes_at_launch'] == expected
    assert collection['source_postflight'] == terminal['source_postflight'] == {'rows':303,'production_members':116,'permanent_members':126,'script_members':53,'errors':[]}
    assert collection['media_or_model_bodies_collected'] is False
    report = js('ASSESSMENT-RESULT.json'); seal = js('PREDICTIONS-SEALED.json')
    out = json.loads(blobs['guard/stdout.txt'])
    assert out['result_path'] == next(r['original_reference']['path'] for r in records if r['archive_member']=='ASSESSMENT-RESULT.json')
    assert (out['bytes'],out['sha256']) == (len(blobs['ASSESSMENT-RESULT.json']),digest(blobs['ASSESSMENT-RESULT.json']))
    assert report['status'] == out['status'] == 'complete_development_assessment_only'
    assert report['model_calls'] == 2 and report['renders'] == 0 and not report['natural_acceptance'] and not report['production_activation']
    assert report['deadline_monotonic'] == report['started_monotonic']+600
    assert report['analysis_deadline_monotonic'] == report['started_monotonic']+510
    assert report['cases'] == seal['cases'] and seal['reference_timing_read_before_seal'] is False
    assert report['reference_timing_read_before_prediction_seal'] is False
    assert seal['source_members'] == [116,126,53]
    assert report['arithmetic_controls']['passed'] == 5 and len(set(report['arithmetic_controls']['case_names'])) == 5
    assert report['arithmetic_controls']['audio_or_model_calls'] == 0
    summaries=[]
    for i,(case,assessment,declared) in enumerate(zip(report['cases'],report['assessments'],protocol['cases'])):
        artifact = cloud(case['artifact_reference']); request = cloud(case['job_request_reference']); status = cloud(case['job_status_reference'])
        assert case['id'] == assessment['id'] == declared['id']
        assert artifact['status'] == status['status'] == 'complete' and status['cleanup_complete'] is True
        assert status['cleanup_state'] == 'verified_observed_identities' and status['containment_mode'] == 'observed_pid_birth'
        assert status['unobserved_descendants_excluded'] is True and 'returncode' not in status
        assert status['request_sha256'] == case['job_request_reference']['sha256']
        assert status['result_sha256'] == case['artifact_reference']['sha256']
        assert request['source_sha256'] == status['source_sha256'] == artifact['source_sha256'] == case['source_reference']['sha256']
        assert request['source'] == artifact['source'] == '/workspaces/djai-engine/'+case['source_reference']['path']
        assert request['frontend'] == artifact['frontend'] == 'native-soxr'
        assert status['limits']['timeout_seconds'] == case['grant_seconds']
        assert status['resources']['elapsed_seconds'] < case['grant_seconds'] and status['resources']['peak_process_tree_rss_mib'] < 3072
        cfg=artifact['configuration']
        assert cfg['threads']==2 and cfg['dbn'] is False and cfg['float16'] is False and cfg['device']=='cpu'
        assert cfg['input_samples']==984506 and cfg['input_sample_rate_hz']==44100
        assert cfg['checkpoint_sha256']==request['checkpoint_sha256']=='8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331'
        semantic=digest(json.dumps(artifact,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
        assert semantic == seal['original_artifact_semantic_sha256'][i]
        annotation=json.loads(read(ROOT/assessment['annotation_reference']['path'],assessment['annotation_reference']))
        rows=next(a['data'] for a in annotation['annotations'] if a['namespace']=='beat_position')
        reference=[r['time'] for r in rows]; down=[r['time'] for r in rows if r['value']['position']==1]
        scores=assessment['scores']
        for kind,times,preds in [('beat',reference,artifact['prediction']['beats_seconds']),('downbeat',down,artifact['prediction']['downbeats_seconds'])]:
            s=scores[kind+'_score']; pairs=s['matched_original_indices']
            assert s['reference_count']==len(times) and s['prediction_count']==len(preds) and s['matches']==len(pairs)
            assert len({x[0] for x in pairs})==len({x[1] for x in pairs})==len(pairs) and pairs==sorted(pairs)
            assert s['signed_errors_seconds']==[preds[b]-times[a] for a,b in pairs]
            assert all(abs(e)<=s['tolerance_seconds']==.07 for e in s['signed_errors_seconds'])
            assert s['f1']==2*len(pairs)/(len(times)+len(preds)) and s['precision']==len(pairs)/len(preds) and s['recall']==len(pairs)/len(times)
        assert len(scores['windows'])==scores['window_denominator']==4 and scores['unavailable_reference_windows']==0
        assert scores['development_windows_passing']==0
        for w in scores['windows']:
            assert w['bars']==8 and len(w['cycles'])==8 and len(w['reference_downbeat_indices'])==9
            assert w['reference_geometry_complete'] is True and not w['reference_gap_cycle_indices']
            assert all(c['complete'] and c['num_beats']==4 and c['beat_units']==4 for c in w['cycles'])
            assert w['reference_endpoint_seconds']==[reference[w['reference_start_beat_index']],reference[w['reference_end_beat_index']]]
            for key in ['beat','downbeat']:
                assert None in w['matching_predicted_'+key+'_indices']
                assert w[key+'_correspondence_complete_no_extra_between_endpoints'] is False
            assert w['intro_eligibility'] is False
        summaries.append({'id':case['id'],'source_reference':case['source_reference'],'annotation_reference':assessment['annotation_reference'],
            'native_header':case['native_header'],'worker_request_reference':case['job_request_reference'],'worker_status_reference':case['job_status_reference'],
            'artifact_reference':case['artifact_reference'],'configuration':cfg,'grant_seconds':case['grant_seconds'],'resources':status['resources'],
            'cleanup_state':status['cleanup_state'],'beat_score':scores['beat_score'],'downbeat_score':scores['downbeat_score'],
            'eight_bar_windows':scores['windows'],'window_denominator':4,'windows_passing':0,'unannotated_tail_seconds':scores['unannotated_tail_seconds']})
    prior=ROOT/'.runtime/guitarset-eight-bar-stream-actual-214fbc00db56440da18451a32b9d3864'
    initial={n:ref(prior/n) for n in ['SSH.stdout.txt','SSH.stderr.txt','SSH.EXIT.txt']}
    assert b'No such file or directory' in read(prior/'SSH.stderr.txt') and read(prior/'SSH.stdout.txt')==b''
    receipt={'schema':'guitarset-eight-bar-actual-development-assessment-qualified-v1',
        'status':'qualified_completed_development_assessment_zero_of_eight_windows',
        'scope':'Two complete same-composition GuitarSet recordings; fixed native-soxr final0 minimal postprocessor. Execution and assessment completed; natural whole-bar correspondence did not pass.',
        'original_metadata_archive':ref(CAPTURE/'ORIGINAL-METADATA.zip'),'stream_reference':ref(CAPTURE/'SSH.stdout.txt'),
        'original_cloud_records':records,'collection_reference':ref(CAPTURE/'metadata/COLLECTION.json'),
        'source_freeze_reference':ref(PREP/'payload/SOURCE-FREEZE.json'),'command_manifest_reference':ref(PREP/'payload/COMMAND-MANIFEST.json'),
        'source_review_reference':ref(ROOT/'.runtime/guitarset-eight-bar-independent/SOURCE-REVIEW.json'),
        'source_checks':{'local_rows_checked':303,'production':116,'permanent_tests':126,'scripts':53,'original_guard_launch_matches_current_canonical':True,'producer_source_postflight':collection['source_postflight']},
        'guard':guard,'arithmetic_controls':report['arithmetic_controls'],
        'outcomes':{'genuine_model_calls_completed':2,'reference_windows_complete':8,'reference_windows_unavailable':0,'windows_passing':0,'customer_renders':0},
        'per_source':summaries,'prediction_reference_barrier':{'original_seal_reference':report['prediction_seal_reference'],'both_artifact_semantic_hashes_match':True,'source_enforces_prediction_publication_before_JAMS_timing_read':True,'timing_order_is_producer_and_source_evidence_not_independent_wall_clock_measurement':True},
        'initial_predispatch_failure':{'records':initial,'scope':'Missing cwd wrapper before operator/guard/model; preserved separately, no inference attempt credited.'},
        'limits':['GuitarSet is in final0 training scope; these same-BN1-composition recordings are development evidence, not held-out generalization.',
            'No phrase, intro eligibility, vocal absence, separation quality, artistic quality, customer render, or CI acceptance measured.',
            'No JUnit was emitted; five arithmetic controls are original runner-reported assertions with source inspection, not pytest cases.',
            'Worker statuses omit returncode; complete/cleanup/request/result joins are checked without inventing that field.',
            'Cloud physical identity and final reproof are producer-reported; local retained-byte/hash consistency independently checked.',
            'Audio, checkpoint, NPY and NPZ bodies were not read locally. Exact media/runtime claims remain bounded by original producer evidence.'],
        'original_omissions':collection['original_omissions'],'natural_acceptance':False,'production_activation':False}
    for path in list(held):read(path)
    raw=json.dumps(receipt,indent=2,sort_keys=True,allow_nan=False).encode()+b'\n'
    with (HERE/'QUALIFIED.json').open('xb') as f:f.write(raw)
    print(json.dumps({'bytes':len(raw),'sha256':digest(raw),'path':str(HERE/'QUALIFIED.json')}))


if __name__=='__main__':main()
