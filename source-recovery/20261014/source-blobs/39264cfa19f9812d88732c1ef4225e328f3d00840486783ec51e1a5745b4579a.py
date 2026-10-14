"""Read-only stdlib audit of original retained branch metadata; no media reads."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT/'.runtime/natural-residual-voice-measurement-preparation/BRANCH-INPUTS.json'
ARCHIVE = ROOT/'.runtime/natural-branch-inputs-probe-actual-282922150556441899ae2d1d7733d272/ORIGINAL-METADATA.zip'
OUTPUT = Path(__file__).with_name('ORIGINAL-BRANCH-SCHEMA-REVIEW.json')

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()

def reference(path,raw):
    return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':digest(raw)}

def stamp(path):
    s=path.lstat()
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def main():
    initial={p:stamp(p) for p in (INPUT,ARCHIVE,Path(__file__))}
    input_raw=INPUT.read_bytes();archive_raw=ARCHIVE.read_bytes()
    assert (len(input_raw),digest(input_raw))==(88481,'9f448a2ddfa466d8ccf44ca24f6c0b0606440d0d4b0a69764c5abbb8ed4993f0')
    assert (len(archive_raw),digest(archive_raw))==(1152519,'b465e1dcf585128c689e9193d04d5eefb80f65e819da0c756896495734b0090b')
    inputs=json.loads(input_raw)
    expected=[inputs['beat_checkpoint_reference'],*inputs['probe_metadata_references'],
              *inputs['probe_audio_references'],*inputs['model_asset_references'],
              *(r['retained_body_reference'] for r in inputs['historical_implementation_references'])]
    assert len(expected)==171 and len({r['path'] for r in expected})==171
    with zipfile.ZipFile(ARCHIVE) as z:
        assert z.testzip() is None
        names=z.namelist();assert len(names)==17 and len(set(names))==17
        probe=json.loads(z.read('PROBE.json'))
        assert (probe['total'],probe['exact'],probe['missing'],probe['mismatches'])==(171,171,0,0)
        assert probe['numerical_execution'] is False and probe['canonical_mutations'] is False
        assert probe['original_pair_failure_preserved'] is True
        by_path={r['reference']['path']:r for r in probe['references']}
        assert len(by_path)==171 and set(by_path)=={r['path'] for r in expected}
        for ref in expected:
            row=by_path[ref['path']]
            assert row['reference']==ref and row['status']=='exact' and row['sha256']==ref['sha256']
            assert len(row['physical'])==7 and row['physical'][3]==1 and row['physical'][4]==row['bytes']
            assert all(len(parent)==4 for parent in row['parents'])
            if 'bytes' in ref:assert row['bytes']==ref['bytes']
        metadata={}
        local_records=[]
        for ref in inputs['probe_metadata_references']:
            row=by_path[ref['path']];raw=z.read(row['archive_member'])
            assert (len(raw),digest(raw))==(ref['bytes'],ref['sha256'])
            metadata[ref['path']]=json.loads(raw)
            local_records.append({'original_cloud_reference':ref,'archive_member':row['archive_member']})
        assert set(names)=={'PROBE.json',*(x['archive_member'] for x in local_records)}
    assert inputs['whole_automatic_reports_complete'] is False and inputs['original_pair_run_complete'] is False
    historical={x['original_producer_path']:x['original_producer_sha256'] for x in inputs['historical_implementation_references']}
    assert len(historical)==116
    assets={r['path']:r for r in inputs['model_asset_references']}
    summaries=[]
    for slot,row in enumerate(inputs['pair']):
        cache=metadata[row['baseline_cache_reference']['path']]
        journal=metadata[row['failed_journal_reference']['path']]
        report=cache['report'];source=report['source']
        assert slot==row['upload_slot']==journal['upload_slot']
        assert row['original_status']==journal['status']=='failed'
        assert source['sha256']==row['source_reference']['sha256']==cache['audio_hash']==journal['source_sha256']
        assert source['path']==row['source_reference']['path'] and source['duration_seconds']>=30
        assert not {'sources','dedicated_voice_activity'}&set(report['analysis'])
        branches=[]
        for name in ('stems','dedicated_voice'):
            match=[r for r in journal['branches'] if r['name']==name];assert len(match)==1
            record=match[0];declared=row['branches'][name]
            art=metadata[declared['artifact_reference']['path']]
            req=metadata[declared['job_request_reference']['path']]
            status=metadata[declared['job_status_reference']['path']]
            assert record['status']==art['status']==status['status']=='complete' and record['worker_attempts']==1
            assert record['result_path']==declared['artifact_reference']['path']
            assert record['artifact_sha256']==declared['artifact_reference']['sha256']==status['result_sha256']
            assert record['artifact_semantic_sha256']==digest(encoded(art))==declared['original_artifact_semantic_sha256']
            assert record['selection_sha256']==digest(encoded(record['selection']))==declared['original_selection_sha256']
            assert art['source_sha256']==req['source_sha256']==source['sha256'] and req['source']==source['path']
            assert art['model']==record['selection']['model']
            assert art['supervision']['implementation_hashes']==historical
            assert art['supervision']['cleanup_complete'] is True and status['cleanup_complete'] is True
            assert status['request_sha256']==declared['job_request_reference']['sha256']
            assert all(assets.get(r['path'])==r for r in record['selection']['local_assets'])
            branches.append({'branch':name,'original_status':'complete','worker_attempts':1,
                             'artifact_reference':declared['artifact_reference'],'request_status_source_model_hash_joins':True})
        summaries.append({'upload_slot':slot,'source_reference':row['source_reference'],
            'journal_status':'failed','baseline_report_only':True,'branches':branches,
            'original_branch_statuses':{r['name']:r['status'] for r in journal['branches']}})
    assert all(stamp(p)==s for p,s in initial.items())
    assert INPUT.read_bytes()==input_raw and ARCHIVE.read_bytes()==archive_raw
    assert all(stamp(p)==s for p,s in initial.items())
    result={'schema':'natural-branch-original-metadata-schema-review-v1',
        'status':'clear_original_metadata_joins_for_future_diagnostic',
        'input_reference':reference(INPUT,input_raw),'archive_reference':reference(ARCHIVE,archive_raw),
        'checker_reference':reference(Path(__file__),Path(__file__).read_bytes()),
        'archive_members':17,'original_metadata_bodies':16,'declared_reference_count':171,
        'producer_probe':{'exact':171,'missing':0,'mismatches':0,'elapsed_seconds':probe['elapsed_seconds'],
                          'snapshot_scope':probe['snapshot_scope'],
                          'aggregate_declared_leaf_bytes':sum(r['bytes'] for r in probe['references'])},
        'original_records':local_records,'pair':summaries,
        'scope':['Locally rehashed all16 archived JSON bodies and checked exact original journals, baseline reports, artifact/request/status/model/source joins.',
                 '171 physical/byte cloud observations are attributed to the root producer, not independently read cloud media or model bodies.',
                 'The producer proves each original leaf before/after its own read, not collective dispatch-time continuity.',
                 'Both original automatic journals and pair remain failed; no completed combined map or closure is fabricated.',
                 'New diagnostic600 context and collective original-source reproof are still required before inference.'],
        'target_imports':False,'numerical_execution':False,'local_media_or_model_reads':False,
        'natural_accuracy_or_entry_acceptance':False}
    raw=json.dumps(result,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()+b'\n'
    with OUTPUT.open('xb') as f:f.write(raw)
    assert OUTPUT.read_bytes()==raw
    print(json.dumps(reference(OUTPUT,raw)))

if __name__=='__main__':main()
